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

"""The page in the control panel (controlpanel.json), and what else is heard on the bus."""
import re

from ovos_bus_client.message import Message
from ovos_config import Configuration
from ovos_spec_tools import standardize_lang
from ovos_utils.log import LOG
from ovos_utils.ocp import MediaEntry, MediaType, PlaybackType

from . import own
from .behind import about
from .channels import LENT, texts

NAME = "tv"
BUS = "ovos.tv."


def entry(uri, title, by):
    """What the media player gets of a channel chosen by a button or an intent."""
    return MediaEntry(uri=uri, title=title, artist=by, match_confidence=100, skill_id=NAME, media_type=MediaType.TV, playback=PlaybackType.VIDEO).as_dict


def play_message(message, media, playlist=()):
    """`message`: what asked for it."""
    return message.forward("ovos.common_play.play", {"media": media, "disambiguation": [media], "playlist": list(playlist) or [media], "announce_end": False})


def fetch(address):
    import requests
    answer = requests.get(address, timeout=60)
    answer.raise_for_status()
    return answer.content


class Panel:
    def __init__(self, channels):
        self.channels, self.bus, self.fetch = channels, channels.bus, fetch
        self._on = False                         # the media player has something of ours
        for name, handler in (("channels", self.list), ("show", self.show), ("hide", self.hide), ("providers", self.providers),
                              ("provider.turn", self.turn), ("own.list", self.own), ("own.add", self.own_add), ("own.remove", self.own_remove),
                              ("changed", lambda m: channels.reread()), ("told", self.told)):
            self.bus.on(BUS + name, handler)
        for name in ("ovos.local_only.changed", "ovos.local_only.status.response"):
            self.bus.on(name, self.local_only)
        for name in ("mycroft.skills.install.complete", "ovos.skills.install.complete", "ovos.pip.install.complete", "ovos.pip.uninstall.complete"):
            self.bus.on(name, self.installed)
        self.bus.on("ovos.common_play.SEI.get.response", self.player)
        self.bus.on("ovos.common_play.play", self.played)
        for message in ("ovos.local_only.status", "ovos.common_play.SEI.get", BUS + "told.get"):
            self.bus.emit(Message(message))

    @property
    def lang(self):
        return standardize_lang(Configuration().get("lang") or "en-US")

    def _reply(self, message, **data):
        self.bus.emit(message.response(data))

    # -- what others tell -------------------------------------------------------------------

    def local_only(self, message):
        """Emkay's "local only": nothing may leave the device."""
        self.channels.local_only = bool((message.data or {}).get("enabled"))

    def told(self, message):
        """ovos-skill-tv is here, in another process, and knows the house's screens. Nothing: it has stopped."""
        self.channels.told = dict(message.data or {})

    def player(self, message):
        session = ((message.context or {}).get("session") or {}).get("session_id") or "default"
        self.channels.players[session] = (message.data or {}).get("SEI") or []

    def played(self, message):
        self._on = ((message.data or {}).get("media") or {}).get("skill_id") == NAME

    def installed(self, message):
        if self.channels.load_providers():
            self.channels.changed()

    # -- the channels: ovos-skill-tv answers these when it is here, since it knows what is on, and other screens ----------------

    def list(self, message):
        if not self.channels.told:
            self._reply(message, items=[{"id": id_, "name": c.name, "now": "", "about": about(c, self.lang)} for id_, c in self.channels.lineup(self.lang).items()])

    def show(self, message):
        if self.channels.told:
            return
        id_ = (message.data or {}).get("id")
        c = self.channels.lineup(self.lang).get(id_)
        plain = c and not self.channels.local_only and self.channels.plain(id_, c, self.lang)
        if not plain:
            self._reply(message, error="tv.not_now")
        elif not self.channels.shows(plain[0]):
            self._reply(message, error="tv.no_screen")
        else:
            self.bus.emit(play_message(Message(""), entry(*plain)))
            self._reply(message, shown=id_)

    def hide(self, message):
        if self.channels.told:
            return
        on, self._on = self._on, False
        if on:
            self.bus.emit(Message("ovos.common_play.stop"))
        self._reply(message, hidden=on)

    # -- the providers ---------------------------------------------------------------------------

    def providers(self, message):
        items, says = [], texts(self.lang)
        for name, p in self.channels.providers.items():
            terms, on = p.terms.get(self.lang) or p.terms.get("en-US") or "", self.channels.is_on(name)
            if terms and self.channels.told.get("screenless"):       # what is accepted here is lent
                terms += " " + says["lends"]
            items.append({"id": name, "name": getattr(p, "title", "") or name, "about": terms, "on": on, "ask": bool(terms) and not on, "can": not terms and not on})
        if self.channels.told.get("borrowed"):
            on = LENT not in self.channels.get("off")
            items.append({"id": LENT, "name": says["lent_name"], "about": says["lent_about"], "on": on, "ask": False, "can": not on})
        self._reply(message, items=items)

    def turn(self, message):
        name = (message.data or {}).get("id")
        if name not in (LENT, *self.channels.providers):
            self._reply(message, error="unknown provider")
            return
        terms = name != LENT and self.channels.providers[name].terms
        where = "accepted" if terms else "off"
        on = name in self.channels.get("off") if name == LENT else not self.channels.is_on(name)
        have = [n for n in self.channels.get(where) if n != name]
        self.channels.set(where, have + [name] if on == (where == "accepted") else have)
        self.channels.changed()
        self._reply(message, on=on)

    # -- the user's own ------------------------------------------------------------------------------

    def own(self, message):
        self._reply(message, items=[{k: o[k] for k in ("id", "name", "url")} for o in self.channels.get("own")])

    def own_add(self, message):
        """One stream or a list of them. The user says themselves that they may watch them this way."""
        self._reply(message, **self._add(message.data or {}))

    def _add(self, data):
        address, name = (data.get("link") or "").strip(), " ".join((data.get("name") or "").split())[:80]
        if not re.match(r"^https://[^\s\"'<>]+$", address):
            return {"error": "tv.own_bad"}
        if data.get("sure") is not True:
            return {"error": "tv.own_must"}
        found = [{"name": name, "url": address}] if own.good(address) and name else []
        if not found:                             # no name, or not a stream by its address: a list?
            if self.channels.local_only:
                return {"error": "tv.own_failed"}
            try:
                text = self.fetch(address).decode("utf-8", "replace")
            except Exception as e:  # noqa: BLE001
                LOG.warning(f"tv: no answer from the list: {type(e).__name__}")     # its address may hold a password
                return {"error": "tv.own_failed"}
            if not own.is_list(text):
                return {"error": "tv.own_name" if own.good(address) else "tv.own_bad"}
            found, _ = own.read_list(text)
            if not found:
                return {"error": "tv.own_none"}
        have = list(self.channels.get("own"))
        for f in found:
            if f["url"] not in [h["url"] for h in have]:
                have.append({"id": own.slug(f["name"], {h["id"] for h in have}), **f})
        added = len(have) - len(self.channels.get("own"))
        self.channels.set("own", have)
        self.channels.changed()
        return {"added": added}

    def own_remove(self, message):
        gone, before = (message.data or {}).get("id"), self.channels.get("own")
        left = [o for o in before if o["id"] != gone]
        self.channels.set("own", left)
        self.channels.changed()
        self._reply(message, removed=len(left) < len(before))
