# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The channels: those of the providers that are on (`ovos.tv.provider`, see provider.py), and the user's own. And what the
user has chosen, in one file. There is one Channels in a process, here(): OCP finds channels and films in it, and
ovos-skill-tv shows them and makes its guide from it. In another process there is another, that reads the same file.

Without the skill a channel is played as it is: a station's own player as a web page on the screen, a stream or a film as a
video. With it, the address is one of ours, and the skill shows what is there: title cards, subtitles, the next film, and
other rooms. What only the skill knows, it tells here (`told`)."""
import json
import os
import re
import threading
import time
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import quote, unquote

from ovos_broadcast_guide import country, norm, said_as
from ovos_bus_client.message import Message
from ovos_config import Configuration
from ovos_config.locations import get_xdg_config_save_path
from ovos_utils.log import LOG

from .bus import Bus
from .provider import ENTRY_POINT, PLAYER, STREAM, Channel, fits

LOCALE = Path(__file__).parent / "locale"
DEFAULTS = {
    "off": [],              # providers the user has turned off, and LENT
    "accepted": [],         # providers with terms, that the user has read and turned on
    "providers": {},        # each provider's own settings
    "own": [],              # the user's own channels: {"id", "name", "url"}
}
OWN = "own"
#: channels a screen in the house has itself (a Kodi with a tuner): only it can show them. As a kind too
HOUSE = "house"
#: so many of them are in the lineup; the rest are found by "play …" (whoever learns the names has to learn each)
HOUSE_MOST = 25
#: "off" in the settings: this device doesn't show the channels the house lends
LENT = "@house"
#: our addresses, for the screen: "webplayer//tv/archive/space", "webplayer//tv/archive#film#title", and "@room" after them.
#: The screen takes the first part off, and asks ovos-skill-tv for the page. "webplayer//https://…" is shown as it is
SCHEME, OURS = "webplayer", "tv/"
#: without a screen here ours stands behind a real one: "https://….mp4#tv=archive/space". What only a screen in the house has,
#: has none
MARK, NOWHERE = "#tv=", "https://tv.invalid/"
#: a film that is over sooner than this isn't begun (seconds)
LEAST = 30


def installed_providers():
    from importlib.metadata import entry_points
    return {e.name: e for e in entry_points(group=ENTRY_POINT)}


def texts(lang):
    """In that language, or in English."""
    folder = LOCALE / lang
    return json.loads(((folder if folder.is_dir() else LOCALE / "en-US") / "tv.json").read_text(encoding="utf-8"))


def film_tail(provider, id_, title):
    return f"{provider}#{quote(id_, safe='')}#{quote(title, safe='')}"


def read_tail(tail):
    """What an address of ours says: (channel, None, room) or (None, (provider, film, title), room). room: None when none was said."""
    tail, at, room = tail.partition("@")
    room = unquote(room) if at else None
    name, film, rest = tail.partition("#")
    id_, _, title = rest.partition("#")
    return (None, (name, unquote(id_), unquote(title)), room) if film else (tail, None, room)


class Channels:
    def __init__(self):
        self.file = Path(get_xdg_config_save_path()) / "media_providers" / "tv.json"
        self.lock = threading.RLock()
        self.bus = Bus()
        self.now = time.time
        self.settings, self.read_at = {}, None
        self.providers = {}                      # name -> provider
        self.local_only = False                  # nothing may leave the device
        self.players = {}                        # {session: the marks of addresses its media player knows}, as it has said
        #: {} without ovos-skill-tv. Else: "screenless" (nothing to show a picture on here), "rooms" (those with a screen),
        #: "house" ({"house/dr1": {"name", "sender", …}}: channels of the house's screens), "library" (films there: [{"id", "title",
        #: "year"}]), "borrowed" (channels the house lends, as Channel's fields, with their whole id; "until": when its films
        #: run out) and "films" (films it lends: [{"provider", "id", "title", "by", "url", "seconds"}])
        self.told = {}
        self.reread()
        self.load_providers()

    # -- what the user has chosen ------------------------------------------------------------

    def reread(self):
        """The file may have been changed by the user, or by another process."""
        try:
            at = os.stat(self.file).st_mtime_ns
            if at != self.read_at:
                self.settings, self.read_at = json.loads(self.file.read_text(encoding="utf-8")), at
                for name, provider in self.providers.items():
                    provider.settings.clear()
                    provider.settings.update(self.get("providers").get(name) or {})
        except FileNotFoundError:
            self.settings, self.read_at = {}, None
        except (OSError, ValueError) as e:
            LOG.error(f"tv: {self.file} can't be read: {e}")

    def get(self, name):
        return self.settings.get(name, DEFAULTS[name])

    def set(self, name, value):
        with self.lock:
            self.reread()
            self.settings = {**self.settings, name: value}
            self.file.parent.mkdir(parents=True, exist_ok=True)
            part = self.file.with_suffix(".part")
            part.write_text(json.dumps(self.settings, ensure_ascii=False, indent=1), encoding="utf-8")
            part.replace(self.file)
            self.read_at = os.stat(self.file).st_mtime_ns

    # -- the providers --------------------------------------------------------------------------

    def load_providers(self):
        """The providers installed now; those here already stay as they are. True when there are others than before."""
        have, before = installed_providers(), set(self.providers)
        for name in [n for n in self.providers if n not in have]:
            self.providers.pop(name).shutdown()
        for name, entry in have.items():
            if name in self.providers:
                continue
            try:
                kept = dict(self.get("providers").get(name) or {})
                self.providers[name] = entry.load()(bus=self.bus, settings=kept, changed=self.changed,
                                                    save=lambda n=name, k=kept: self.set("providers", {**self.get("providers"), n: dict(k)}))
            except Exception as e:  # noqa: BLE001 - one bad provider must not take the television with it
                LOG.error(f"tv: provider {name} can't be loaded: {e}")
        return set(self.providers) != before

    def is_on(self, name):
        """A provider with terms is off until the user has read them and turned it on."""
        return name in self.get("accepted") if self.providers[name].terms else name not in self.get("off")

    def changed(self):
        """There are other channels than before: ovos-skill-tv learns their names."""
        self.bus.emit(Message("ovos.tv.changed"))

    # -- the channels -------------------------------------------------------------------------------

    @staticmethod
    def country(lang):
        """Where the device is, as "DK"."""
        return country(Configuration().get("location"), lang)

    def lineup(self, lang):
        """{"provider/channel": Channel}, in order: the providers', the user's own, those of the house's screens, and last what
        the house lends."""
        out = {}
        for name, provider in self.providers.items():
            if not self.is_on(name):
                continue
            try:
                for channel in provider.channels(lang, self.country(lang)):
                    wrong = fits(channel)
                    if wrong:
                        LOG.warning(f"tv: channel {channel.id!r} of {name} is left out: {wrong}")
                    else:
                        out[f"{name}/{channel.id}"] = channel
            except Exception as e:  # noqa: BLE001
                LOG.error(f"tv: provider {name} has no channels now: {e}")
        for o in self.get("own"):
            out[f"{OWN}/{o['id']}"] = Channel(o["id"], o["name"], STREAM, texts(lang)["own"], "added by the user, who judges it",
                                              [norm(o["name"])], o["url"])
        for id_, c in list(self.told.get("house", {}).items())[:HOUSE_MOST]:
            out[id_] = Channel(id_.partition("/")[2], c["name"], HOUSE, c["sender"], "the user's own television", said_as(c["name"]))
        return {**out, **self._borrowed(out)}

    def _borrowed(self, have):
        """The channels the house lends that aren't here already, by id or by name."""
        out, off, names = {}, self.get("off"), {norm(c.name) for c in have.values()}
        for c in self.told.get("borrowed", ()) if LENT not in off else ():
            if c["id"] in have or norm(c["name"]) in names or c["id"].partition("/")[0] in off or c.get("until", self.now()) < self.now():
                continue
            channel = Channel(**{k: v for k, v in c.items() if k in Channel.__dataclass_fields__})
            channel.id = c["id"].partition("/")[2]
            channel.queue, channel.paid_by = tuple((a, s) for a, s in channel.queue), tuple(channel.paid_by)
            if not fits(channel):
                out[c["id"]] = channel
        return out

    @staticmethod
    def names(lineup):
        """{what one can say: channel}"""
        out = {}
        for channel, c in lineup.items():
            for name in [*c.says, norm(c.name)]:
                out.setdefault(name.lower(), channel)
        return out

    # -- the address for the media player -----------------------------------------------------------------

    def uri(self, tail, url="", room=None):
        """One of ours, that ovos-skill-tv knows what to do with. `tail`: "archive/space", or film_tail()."""
        tail += "" if room is None else f"@{quote(room, safe='')}"
        return f"{url or NOWHERE}{MARK}{tail}" if self.told.get("screenless") else f"{SCHEME}//{OURS}{tail}"

    def plain(self, id_, c, lang):
        """(address, title, what stands under it) of a channel as it is, without the skill; None when there is nothing to show.
        Of films it is the one on now, from its beginning, and that alone."""
        if c.kind == PLAYER:
            return f"{SCHEME}//{c.url}", c.name, c.sender
        if c.kind == STREAM:
            return c.url, c.name, c.sender
        name, _, channel = id_.partition("/")
        try:
            films = self.providers[name].programmes(channel, self.now(), self.now() + 4 * 3600, lang)
        except Exception as e:  # noqa: BLE001
            LOG.warning(f"tv: no programme from {name}: {e}")
            films = []
        film = next((f for f in films if not f.mute and f.end - self.now() > LEAST), None)
        return film and (film.url, film.title, c.name)

    def shows(self, uri, session="default"):
        """Whether that device can show it. OCP asks its media player which marks ("webplayer") it knows, and the screen has
        one. A media player without any video player plays a video's sound alone, so an ordinary address is asked about too."""
        screen = any(str(mark).startswith(SCHEME) for mark in self.players.get(session, ()))
        if screen or uri.startswith(f"{SCHEME}//") or session != "default":
            return screen
        players = (Configuration().get("media") or {}).get("video_players") or {}
        return any(p.get("active", True) for p in players.values())

    # -- "play …" ----------------------------------------------------------------------------------------

    def find(self, phrase, lang, session="default"):
        """Channels and films by their name, never "some music": [{"uri", "name", "sender", "sure", "film", "seconds"}]."""
        said = norm(phrase)
        if not said or self.local_only:
            return []
        if self.told:
            return list(self._for_skill(said, lang))
        out = []
        for id_, c, sure in self._called(said, lang, self.lineup(lang)):
            plain = self.plain(id_, c, lang)
            if plain:
                out.append({"uri": plain[0], "name": plain[1], "sender": plain[2], "sure": sure, "film": False, "seconds": 0})
        out += [self._film(sure, film.url, film) for _, film, sure in self._films(said, lang) if not film.mute]
        # OCP itself leaves out what is marked for a screen when there is none
        return [f for f in out if f["uri"].startswith(f"{SCHEME}//") or self.shows(f["uri"], session)]

    @staticmethod
    def _film(sure, uri, film):
        return {"uri": uri, "name": film.title, "sender": film.by or film.licence, "sure": sure, "film": True, "seconds": (film.end or film.start) - film.start}

    def _bare(self, said, lang):
        """"the cartoon channel" is a name, "the cartoon jack frost" is a film."""
        for extra in sorted(texts(lang)["film_words"], key=len, reverse=True):
            said = re.sub(rf"^{re.escape(extra)} (?=.)|(?<=.) {re.escape(extra)}$", "", said)
        return said

    def _called(self, said, lang, lineup):
        """[(id, Channel, how sure)] of the channels of that name."""
        best = {}
        for name, id_ in self.names(lineup).items():
            sure = max(SequenceMatcher(None, x, name).ratio() if len(name) > 3 else float(x == name) for x in {said, self._bare(said, lang)})
            if sure >= 0.85 and sure > best.get(id_, 0):
                best[id_] = sure
        return [(id_, lineup[id_], round(sure * 100)) for id_, sure in best.items()]

    def _films(self, said, lang):
        """[(provider, film, how sure)] of the providers' films of that name."""
        said, out = self._bare(said, lang), []
        for name, provider in self.providers.items():
            try:
                out += [(name, film, 100 if norm(film.title) == said else 88) for film in (provider.find(said, lang)[:5] if self.is_on(name) else ())]
            except Exception as e:  # noqa: BLE001
                LOG.warning(f"tv: no films from {name}: {e}")
        return out

    def _for_skill(self, said, lang):
        """The same with addresses of ours, and what the house has. "… in the living room": for a screen there."""
        said, room = self._cut_room(said, lang)
        room, bare = room or None, self._bare(said, lang)
        lineup, house = self.lineup(lang), self.told.get("house", {})
        for id_, c, sure in self._called(said, lang, lineup):
            yield {"uri": self.uri(id_, c.url or c.site, room), "name": c.name, "sender": c.sender, "sure": sure, "film": False, "seconds": 0}
        for sure, id_, c in alike(said, ((i, c) for i, c in house.items() if i not in lineup), "name"):
            yield {"uri": self.uri(id_, "", room), "name": c["name"], "sender": c["sender"], "sure": sure, "film": False, "seconds": 0}
        for sure, id_, x in alike(bare, ((x["id"], x) for x in self.told.get("library", ())), "title"):
            yield {"uri": self.uri(film_tail(HOUSE, id_, x["title"]), "", room), "name": x["title"], "sender": str(x.get("year") or ""), "sure": sure,
                   "film": True, "seconds": 0}
        for name, film, sure in self._films(said, lang):
            yield self._film(sure, self.uri(film_tail(name, film.id, film.title), film.url, room), film)
        lent = [f for f in self.told.get("films", ()) if len(bare) > 3 and bare in norm(f["title"])] if LENT not in self.get("off") else []
        for f in sorted(lent, key=lambda f: norm(f["title"]) != bare)[:5]:
            yield {"uri": self.uri(film_tail(f["provider"], f["id"], f["title"]), f["url"], room), "name": f["title"], "sender": f["by"],
                   "sure": 100 if norm(f["title"]) == bare else 88, "film": True, "seconds": f["seconds"]}

    def _cut_room(self, said, lang):
        """("big buck bunny i stuen") -> ("big buck bunny", "stuen"), when the house has a screen in that room."""
        spoken = said.split()
        for i in range(len(spoken) - 1, 0, -1):
            room = " ".join(spoken[i:])
            if any(room == norm(r) or room.startswith(norm(r)) and len(room) - len(norm(r)) <= 4 for r in self.told.get("rooms", ())):
                before = " ".join(spoken[:i])
                for word in texts(lang)["in"]:
                    before = re.sub(rf"(?<=.) {re.escape(word)}$", "", before)
                return before, room
        return said, ""


def alike(said, things, key):
    """The up to five of [(id, thing)] whose name is what was said: [(how sure, id, thing)]."""
    found = []
    for id_, x in things:
        name = norm(x[key])
        sure = 1.0 if said in said_as(name) else SequenceMatcher(None, said, name).ratio() if len(name) > 5 else 0
        if said and sure >= 0.88:
            found.append((round(sure * 100), id_, x))
    return sorted(found, key=lambda f: -f[0])[:5]


_here, _lock = None, threading.Lock()


def here():
    """The Channels of this process."""
    global _here
    with _lock:
        if _here is None:
            _here = Channels()
        return _here
