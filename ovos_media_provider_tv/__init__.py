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

"""Television channels and films for OpenVoiceOS' media player: "play France 24", "play Big Buck Bunny".

OCP loads this MediaProvider (opm.media.provider) and asks it. The channels come from small packages, one for each source,
and from the user; see channels.py. This file is the only place that speaks mediavocab: a channel is a Work (TV), and its
address a Release that goes on and on (StreamMode.CONTINUOUS); a film is a MOVIE, ON_DEMAND.
"""
import sys
import threading
from typing import ClassVar

from mediavocab import MediaType, Release, StreamMode, Work
from ovos_plugin_manager.templates.media_provider import MediaProvider
from ovos_spec_tools import standardize_lang
from ovos_utils.log import LOG
from ovos_utils.ocp import MediaType as OCPMediaType

from .channels import here
from .panel import NAME, Panel

#: seconds before OVOS' messagebus is given up
NO_BUS = 30


def attach(bus):
    """The bus to use in this process. A host that has one at hand gives it (Emkay in a browser, which has none to connect
    to); else we make a client of our own. Whoever comes first is the one."""
    if here().bus.plug(bus):
        Panel(here())


def _connect():
    """OCP keeps no bus for its providers."""
    from ovos_bus_client import MessageBusClient
    bus = MessageBusClient()
    bus.run_in_thread()
    if bus.connected_event.wait(NO_BUS):
        attach(bus)
    else:
        LOG.warning("tv: no messagebus, so no page in the control panel")


def _release(found, kind=None, less=0.0):
    """What was found, in mediavocab. `extra`: the name that OCP shows under the title."""
    kind = kind or (MediaType.MOVIE if found["film"] else MediaType.TV)
    work = Work(title=found["name"], media_type=kind, extra={"artist": found["sender"]}, runtime=found["seconds"] or None)
    return Release(work=work, uri=found["uri"], platform=NAME, match_confidence=found["sure"] / 100 - less,
                   stream_mode=StreamMode.ON_DEMAND if found["film"] else StreamMode.CONTINUOUS)


class TVMediaProvider(MediaProvider):
    """A channel or a film by its name. Anything else, "some music", is for others."""
    name: ClassVar[str] = NAME
    #: OCP's own VIDEO has no counterpart in mediavocab, and is taken as it is
    SERVED_MEDIA: ClassVar[set] = {MediaType.TV, MediaType.MOVIE, MediaType.SHORT_FILM, MediaType.EPISODIC_SERIES, OCPMediaType.VIDEO}

    def __init__(self, config=None):
        super().__init__(config)
        self.channels = here()
        if not self.channels.bus.plugged and sys.platform != "emscripten":
            threading.Thread(target=_connect, daemon=True).start()

    def search(self, signals, lang="en-us", *, supported_playback_types=None, blocked_genres=None, region=None, session_id=None):
        ours = signals.medium in (None, MediaType.GENERIC, *self.SERVED_MEDIA) and signals.title
        found = self.channels.find(signals.title, standardize_lang(lang), session_id or "default") if ours else []
        if self.channels.told.get("screenless"):
            # the picture goes to a screen in the house, but OCP keeps only sound for one who has no player, and one who has
            # shouldn't begin on the picture. It makes a picture of TV and sound of RADIO
            return [r for f in found for r in (_release(f, MediaType.RADIO), _release(f, less=0.01))]
        return [_release(f) for f in found] if not supported_playback_types or "video" in supported_playback_types else []
