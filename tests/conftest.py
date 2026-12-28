"""Shared fixtures: providers that ask nobody, and a bus."""
import json
import os
import tempfile
from pathlib import Path

# keep the tests' configuration and data out of the user's folders
_TMP = tempfile.mkdtemp(prefix="tv-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / "ovos_media_provider_tv"
#: Emkay's languages (emkay-voice/design's languages.json) have every text
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL", "pt-BR", "pt-PT", "sv-SE"]
#: 27 December 2026, 12:00 UTC
NOON = 1798372800
#: what ovos-skill-tv says when it is here
HERE = {"screenless": False, "rooms": [], "house": {}, "library": [], "borrowed": [], "films": []}


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Entry:
    def __init__(self, provider):
        self.provider = provider

    def load(self):
        return self.provider


def make_providers():
    from ovos_media_provider_tv.provider import FILMS, PLAYER, STREAM, Channel, Programme, TVProvider

    class Films(TVProvider):
        name = title = "films"
        silent = False

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.bus.on("ovos.tv.films.ask", lambda m: self.bus.emit(m.response({"here": True})))

        def channels(self, lang, country):
            return [Channel("space", "Space", FILMS, "An archive", "free films", ["space", "the space channel"]),
                    Channel("bad", "Bad", FILMS, "", "")]

        def programmes(self, channel, start, end, lang):
            return [Programme(NOON - 590, "Nearly over", NOON + 10, id="a", url="https://example.org/a.mp4"),
                    Programme(NOON + 10, "The Moon", NOON + 610, id="b", url="https://example.org/b.mp4", mute=self.silent)]

        def find(self, words, lang):
            return [Programme(0, "Big Buck Bunny", 610, id="bbb", url="https://example.org/bbb.mp4", by="Blender", mute=self.silent)] \
                if words == "big buck bunny" else []

    class Live(TVProvider):
        name = title = "live"

        def channels(self, lang, country):
            return [Channel("un", "UN TV", PLAYER, "The UN", "its own player", ["un tv"], "https://player.example.org/?x=1"),
                    Channel("eu", "EU TV", STREAM, "The EU", "free with source", ["eu tv"], "https://live.example.org/a.m3u8")]

    class Terms(TVProvider):
        name, title, terms = "terms", "With terms", {"en-US": "Read this", "da-DK": "Læs det her"}

        def channels(self, lang, country):
            return [Channel("t1", "T One", STREAM, "Terms", "the user accepts it", [], "https://live.example.org/t.m3u8")]

    return {"films": Entry(Films), "live": Entry(Live), "terms": Entry(Terms)}


@pytest.fixture
def tv(monkeypatch, tmp_path):
    """The Channels of this process, a device with a screen, a bus with the page of the control panel on it, and what was sent."""
    import ovos_media_provider_tv as package
    from ovos_media_provider_tv import channels
    from ovos_utils.fakebus import FakeBus
    entries = make_providers()
    monkeypatch.setattr(channels, "installed_providers", lambda: dict(entries))
    monkeypatch.setattr(channels, "get_xdg_config_save_path", lambda: str(tmp_path))
    monkeypatch.setattr(channels.Channels, "country", staticmethod(lambda lang: "DK"))
    monkeypatch.setattr(channels, "_here", None)
    tv = channels.here()
    tv.now = lambda: NOON
    tv.sent, tv.entries, tv.marks, tv.real = [], entries, ["webplayer"], FakeBus()
    tv.real.on("message", lambda m: tv.sent.append(_message(m)))
    tv.real.on("ovos.common_play.SEI.get", lambda m: tv.real.emit(m.response({"SEI": tv.marks})))
    package.attach(tv.real)
    return tv


def _message(m):
    from ovos_bus_client.message import Message
    return Message.deserialize(m) if isinstance(m, str) else m


def ask(tv, what, /, **data):
    """The control panel asks; the answer's data, or None."""
    from ovos_bus_client.message import Message
    tv.sent.clear()
    tv.real.emit(Message(f"ovos.tv.{what}", data))
    return next((m.data for m in tv.sent if m.msg_type == f"ovos.tv.{what}.response"), None)


def find(tv, phrase, session="default", lang="en-US", **more):
    """What OCP gets."""
    import ovos_media_provider_tv as package
    from mediavocab import Signals
    return package.TVMediaProvider().search(Signals.as_query(title=phrase), lang, session_id=session, **more)
