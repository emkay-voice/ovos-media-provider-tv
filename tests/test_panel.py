"""The page in the control panel, and the bus that comes late."""
from conftest import HERE, ask
from ovos_bus_client.message import Message
from ovos_media_provider_tv import attach
from ovos_media_provider_tv.provider import Channel, fits
from ovos_utils.fakebus import FakeBus


def played(tv):
    return [m.data["media"] for m in tv.sent if m.msg_type == "ovos.common_play.play"]


def test_the_channels(tv):
    assert [(i["id"], i["now"], i["sender"]) for i in ask(tv, "channels")["items"]] == \
        [("films/space", "", "An archive"), ("live/un", "", "The UN"), ("live/eu", "", "The EU")]


def test_watch_and_turn_off(tv):
    assert ask(tv, "show", id="live/un") == {"shown": "live/un"}
    media, = played(tv)
    assert (media["uri"], media["title"], media["artist"]) == ("webplayer//https://player.example.org/?x=1", "UN TV", "The UN")
    assert ask(tv, "hide") == {"hidden": True} and "ovos.common_play.stop" in [m.msg_type for m in tv.sent]
    assert ask(tv, "hide") == {"hidden": False}
    tv.real.emit(Message("ovos.common_play.play", {"media": {"uri": "https://example.org/a.mp3", "skill_id": "radio"}}))
    assert ask(tv, "hide") == {"hidden": False} and "ovos.common_play.stop" not in [m.msg_type for m in tv.sent]
    assert ask(tv, "show", id="live/gone") == {"error": "tv.not_now"}


def test_no_screen(tv):
    tv.real.emit(Message("ovos.common_play.SEI.get.response", {"SEI": []}))
    for id_ in ("live/un", "live/eu", "films/space"):
        assert ask(tv, "show", id=id_) == {"error": "tv.no_screen"} and not played(tv)


def test_the_skill_answers_when_it_is_here(tv):
    tv.told = HERE
    assert ask(tv, "channels") is ask(tv, "show", id="live/un") is ask(tv, "hide") is None and not played(tv)


def test_providers(tv):
    changed = []
    tv.real.on("ovos.tv.changed", changed.append)
    items = {i["id"]: i for i in ask(tv, "providers")["items"]}
    assert items["live"]["on"] and not items["live"]["about"] and items["terms"]["about"] == "Read this"
    assert items["terms"]["ask"] and not items["terms"]["on"] and not items["terms"]["can"]
    assert ask(tv, "provider.turn", id="terms") == {"on": True} and "terms/t1" in tv.lineup("en-US")
    assert ask(tv, "provider.turn", id="terms") == {"on": False} and "terms/t1" not in tv.lineup("en-US")
    assert ask(tv, "provider.turn", id="live") == {"on": False} and "live/un" not in tv.lineup("en-US")
    assert "error" in ask(tv, "provider.turn", id="nobody") and len(changed) == 3
    assert tv.get("off") == ["live"] and tv.get("accepted") == []


def test_what_is_lent(tv):
    tv.told = {**HERE, "screenless": True}
    assert "lends to your Emkays" in next(i["about"] for i in ask(tv, "providers")["items"] if i["id"] == "terms")
    tv.told = {**HERE, "borrowed": [{"id": "town/town", "name": "Town TV"}]}
    assert ask(tv, "providers")["items"][-1]["id"] == "@house" and ask(tv, "providers")["items"][-1]["on"]
    assert ask(tv, "provider.turn", id="@house") == {"on": False} and ask(tv, "providers")["items"][-1]["can"]
    assert ask(tv, "provider.turn", id="@house") == {"on": True}


def test_one_stream_of_ones_own(tv):
    link = "https://example.org/a.m3u8"
    assert ask(tv, "own.add", link=link, name="My Town", sure=False) == {"error": "tv.own_must"}
    assert ask(tv, "own.add", link="http://x.y/a.m3u8", sure=True) == {"error": "tv.own_bad"}
    assert ask(tv, "own.add", link=link, name="My Town", sure=True) == {"added": 1}
    assert ask(tv, "own.list")["items"] == [{"id": "my-town", "name": "My Town", "url": link}] and "own/my-town" in tv.lineup("en-US")
    assert ask(tv, "own.remove", id="my-town") == {"removed": True} and "own/my-town" not in tv.lineup("en-US")


def test_a_list(tv, monkeypatch):
    from ovos_media_provider_tv.panel import Panel
    panel = Panel(tv)
    panel.fetch = lambda a: (b"#EXTM3U\n#EXTINF:-1 tvg-name=\"A\",A One\nhttps://example.org/1.m3u8\n"
                             b"#EXTINF:-1,Old\nrtmp://example.org/2\n#EXTINF:-1,B Two\nhttps://example.org/2.m3u8\n")
    link = {"link": "https://example.org/list.m3u", "sure": True}
    assert panel._add(link) == {"added": 2} and [o["name"] for o in tv.get("own")] == ["A One", "B Two"] and panel._add(link) == {"added": 0}
    panel.fetch = lambda a: 1 / 0
    assert panel._add({**link, "link": "https://example.org/other"}) == {"error": "tv.own_failed"}


def test_a_provider_installed_later(tv):
    changed = []
    tv.real.on("ovos.tv.changed", changed.append)
    live = tv.entries.pop("live")
    tv.real.emit(Message("ovos.pip.uninstall.complete"))
    assert "live/un" not in tv.lineup("en-US")
    tv.entries["live"] = live
    tv.real.emit(Message("ovos.pip.install.complete"))
    tv.real.emit(Message("ovos.pip.install.complete"))
    assert "live/un" in tv.lineup("en-US") and len(changed) == 2


def test_the_bus_comes_after_the_providers(tv):
    """OCP has none for us when it loads us. The first is the one, or there would be two answers."""
    assert ask(tv, "films.ask") == {"here": True}                 # a provider's own page
    other = FakeBus()
    heard = []
    other.on("message", heard.append)
    attach(other)
    other.emit(Message("ovos.tv.channels"))
    assert len(heard) == 1
    del tv.entries["films"]
    tv.providers["films"].shutdown = lambda: heard.append("shut")
    tv.real.emit(Message("ovos.pip.uninstall.complete"))
    assert heard[-1] == "shut"


def test_a_queue_is_only_for_players():
    ok = dict(id="a", name="A", sender="Somebody", why="It is their own player", url="https://v.example.org")
    assert not fits(Channel(kind="player", queue=(("https://v.example.org/a", 5),), **ok))
    assert fits(Channel(kind="stream", queue=(("https://v.example.org/a", 5),), **ok)) and fits(Channel(kind="player", queue=(("http://x", 5),), **ok))
