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

"""What a provider of channels is. A provider is a small package of its own: a class with this contract and the entry
point "ovos.tv.provider". ovos-media-provider-tv finds it, and has no channels of its own.

    [project.entry-points."ovos.tv.provider"]
    archive = "ovos_tv_provider_archive:ArchiveProvider"

A channel must say who sends it and why it may be shown (`sender`, `why`); one that doesn't is left out.
Nothing here knows about OpenVoiceOS or the screen. Times are seconds since 1970.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .behind import PAID_BY

#: how a channel is shown
FILMS = "films"       # its programmes are films, played one after the other by the clock (Programme.url)
STREAM = "stream"     # a live stream (HLS, .m3u8), in the television's own player
PLAYER = "player"     # the station's own player, a web page: the television shows it as it is
KINDS = (FILMS, STREAM, PLAYER)
ENTRY_POINT = "ovos.tv.provider"


@dataclass
class Channel:
    id: str                       # its own within the provider: "cartoons"
    name: str                     # as it is shown, in the user's language
    kind: str
    sender: str                   # who sends it, shown with the picture: "© European Union"
    why: str                      # why it may be shown here, in English
    says: List[str] = field(default_factory=list)    # what one can call it, small letters: ["un tv", "the un channel"]
    url: str = ""                 # the stream or the player
    site: str = ""                # the station's own page
    any_language: bool = True     # sound in several languages, or none: the television picks the user's
    listing: Tuple[str, str] = ()  # where its programmes are when the provider hasn't got them: (the country whose TV guide
    #                                has them, its name there), as ("FR", "France 24 English")
    logo: str = ""                # the address of its logo, https; best on a dark ground. Else the TV guide's, else its first letter
    queue: Tuple[Tuple[str, int], ...] = ()    # a "player" with one page for each video: (its address, how many seconds it lasts),
    #                                shown one after the other and round again; "{at}" in it: where to go on after a break
    # who is behind it (behind.py makes the words). Not known: nothing, never a guess
    owner: str = ""               # "state", "public" (a public corporation) or "parliament", of the country in paid_from; else its name
    paid_by: Tuple[str, ...] = ()  # what pays for it, the most first: "state", "public", "licence" (a licence fee or a levy on media),
    #                                "parliament", "international" (the UN, the EU), "ads", "private", "donations"; "unknown" last: we lack
    #                                information about the rest, and it is said
    paid_from: str = ""           # which country, "QA", or "UN" or "EU"
    behind_source: str = ""       # where one can read it, https
    sometimes: bool = False       # it sends now and then, as a parliament does: no picture is no mistake, it isn't on right now


@dataclass
class Programme:
    start: int
    title: str
    end: Optional[int] = None     # not known: None
    about: str = ""               # one or two sentences, said before it starts
    # a film (kind "films") also has:
    url: str = ""
    id: str = ""                  # the same for the same film every time
    by: str = ""
    year: str = ""
    licence: str = ""
    subtitles: str = ""           # a WebVTT file in English a page may read
    mute: bool = False            # shown without its sound


class TVProvider:
    """Subclass this. `settings` is a dict that is kept between starts; call `save()` after changing it and
    `changed()` when the channels are others than before. `bus` is OVOS' messagebus, for a control panel page of the
    provider's own; it may be connected later (see bus.py)."""

    name = ""
    #: when the source keeps rights or sets conditions: {"en-US": "…", "da-DK": "…"}, what the user must read first. The
    #: provider is then off until they have turned it on themselves. {}: nothing to accept
    terms: Dict[str, str] = {}

    def __init__(self, bus=None, settings=None, save=lambda: None, changed=lambda: None):
        self.bus, self.settings, self.save, self.changed = bus, settings if settings is not None else {}, save, changed

    def channels(self, lang: str, country: str) -> List[Channel]:
        """The channels one can see here ("da-DK", "DK"), in order."""
        raise NotImplementedError

    def programmes(self, channel: str, start: float, end: float, lang: str) -> List[Programme]:
        """What the channel shows from `start` to `end`, in order, the one on at `start` first. Not known: []."""
        return []

    def find(self, words: str, lang: str) -> List[Programme]:
        """Films one can ask for by name and see at once, best first (kind "films"): "play Big Buck Bunny"."""
        return []

    def shutdown(self):
        pass


def fits(channel) -> str:
    """"" for a channel that can be shown, else what is wrong with it."""
    if channel.kind not in KINDS:
        return f"kind {channel.kind!r} is not one of {', '.join(KINDS)}"
    if not (channel.id and channel.name):
        return "it has no id or name"
    if not channel.sender.strip() or len(channel.why.strip()) < 10:
        return "it doesn't say who sends it and why it may be shown (sender, why)"
    if channel.kind != FILMS and not channel.url.startswith("https://"):
        return "its address must start with https://"
    if channel.queue and (channel.kind != PLAYER or not all(a.startswith("https://") and s > 0 for a, s in channel.queue)):
        return "only a player has a queue, of addresses that start with https:// and seconds"
    if not set(channel.paid_by) <= set(PAID_BY) or channel.paid_from and not re.fullmatch("[A-Z]{2}", channel.paid_from):
        return f"it is paid by {', '.join(PAID_BY)}, and paid_from is a country like QA"
    if (channel.owner or channel.paid_by) and not channel.behind_source.startswith("https://"):
        return "who is behind it needs a behind_source to read it at"
    return ""
