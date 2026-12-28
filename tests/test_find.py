""""Play …": what the media player gets, with ovos-skill-tv and without."""
import json

import pytest
from conftest import HERE, NOON, find
from ovos_bus_client.message import Message
from ovos_config import Configuration


def uris(found):
    return [r.uri for r in found]


# -- without the skill

def test_each_kind_as_it_is(tv):
    channel, = find(tv, "un tv")
    assert (channel.uri, channel.work.title, channel.work.media_type.value, channel.match_confidence) == \
        ("webplayer//https://player.example.org/?x=1", "UN TV", "tv", 1.0)
    assert uris(find(tv, "eu tv")) == ["https://live.example.org/a.m3u8"]
    film, = find(tv, "the movie Big Buck Bunny")
    assert (film.uri, film.work.runtime, film.work.extra["artist"], film.work.media_type.value) == ("https://example.org/bbb.mp4", 610, "Blender", "movie")
    assert find(tv, "some jazz") == find(tv, "") == [] and find(tv, "un tv", supported_playback_types={"audio"}) == []


def test_a_channel_of_films_is_the_film_on_now(tv):
    film, = find(tv, "the space channel")
    assert (film.uri, film.work.title, film.work.extra["artist"]) == ("https://example.org/b.mp4", "The Moon", "Space")     # not the one that is over


def test_a_film_shown_without_its_sound_is_not_played_with_it(tv):
    tv.providers["films"].silent = True
    assert find(tv, "big buck bunny") == find(tv, "space") == []


def test_a_device_without_a_screen_never_gets_the_sound_alone(tv, monkeypatch):
    """ovos-media plays an ordinary video's sound when it has no video player. A page (webplayer//) OCP leaves out itself."""
    tv.real.emit(Message("ovos.common_play.SEI.get.response", {"SEI": ["youtube"]}))
    assert find(tv, "eu tv") == find(tv, "big buck bunny") == []
    assert uris(find(tv, "un tv")) == ["webplayer//https://player.example.org/?x=1"]
    config = {"media": {"video_players": {"vlc": {"module": "x", "active": False}}}}
    monkeypatch.setattr(Configuration, "get", lambda self, key, default=None: config.get(key, default))
    assert find(tv, "eu tv") == []
    config["media"]["video_players"]["mpv"] = {"module": "y"}                # another video player than the screen in a browser
    assert uris(find(tv, "eu tv")) == ["https://live.example.org/a.m3u8"]


def test_each_device_that_asks_has_its_own_screen(tv):
    """An Emkay that thinks in the house plays it itself."""
    assert find(tv, "eu tv", session="kitchen") == []
    tv.real.emit(Message("ovos.common_play.SEI.get.response", {"SEI": ["webplayer"]}, {"session": {"session_id": "kitchen"}}))
    assert len(find(tv, "eu tv", session="kitchen")) == 1 and find(tv, "eu tv", session="bedroom") == []


def test_names_in_the_users_language(tv):
    channels = tv.providers["live"].channels
    tv.providers["live"].channels = lambda lang, country: [c for c in channels(lang, country) if lang != "da-DK" or c.says.append("fn tv") is None]
    assert len(find(tv, "fn tv", lang="da-dk")) == 1 and find(tv, "fn tv") == []


def test_off_terms_and_local_only(tv):
    assert find(tv, "t one") == []                                # nobody has read its terms
    tv.set("accepted", ["terms"])
    assert len(find(tv, "t one")) == 1
    tv.set("off", ["films", "live"])
    assert find(tv, "big buck bunny") == find(tv, "un tv") == []
    tv.set("off", [])
    tv.real.emit(Message("ovos.local_only.changed", {"enabled": True}))
    assert find(tv, "un tv") == []


def test_a_provider_that_fails_takes_only_itself(tv):
    tv.providers["films"].channels = tv.providers["films"].find = lambda *a: 1 / 0
    assert list(tv.lineup("en-US")) == ["live/un", "live/eu"] and len(find(tv, "un tv")) == 1


def test_the_file(tv):
    tv.set("own", [{"id": "a", "name": "A", "url": "https://example.org/a.m3u8"}])
    kept = json.loads(tv.file.read_text())
    assert list(tv.lineup("en-US"))[-1] == "own/a"
    # another process has changed it: the providers' own settings are others too
    settings = tv.providers["live"].settings
    tv.file.write_text(json.dumps({**kept, "own": [], "providers": {"live": {"x": 1}}}))
    tv.real.emit(Message("ovos.tv.changed"))
    assert "own/a" not in tv.lineup("en-US") and settings == {"x": 1}
    settings["x"] = 2
    tv.providers["live"].save()
    assert json.loads(tv.file.read_text())["providers"] == {"live": {"x": 2}}


# -- with it

def test_with_the_skill_the_address_is_ours(tv):
    tv.told = HERE
    assert uris(find(tv, "un tv")) == ["webplayer//tv/live/un"]
    assert uris(find(tv, "the movie Big Buck Bunny")) == ["webplayer//tv/films#bbb#Big%20Buck%20Bunny"]
    tv.providers["films"].silent = True                           # it can show it without its sound
    assert len(find(tv, "big buck bunny")) == 1


def test_the_skill_in_another_process(tv):
    tv.real.emit(Message("ovos.tv.told", {**HERE, "rooms": ["Living room"]}))
    assert uris(find(tv, "un tv in the living room")) == ["webplayer//tv/live/un@living%20room"]
    tv.real.emit(Message("ovos.tv.told", {}))                     # it has stopped
    assert uris(find(tv, "un tv")) == ["webplayer//https://player.example.org/?x=1"]


@pytest.mark.parametrize("said, room", [("big buck bunny in the living room", "living%20room"), ("eu tv living rooms", "living%20rooms")])
def test_rooms(tv, said, room):
    tv.told = {**HERE, "rooms": ["Living room", "Bedroom"]}
    assert uris(find(tv, said))[0].endswith(f"@{room}")


def test_a_house_without_a_screen(tv):
    """OCP keeps only sound for one who has no player: each is there twice, with a real address."""
    tv.told = {**HERE, "screenless": True}
    first, second = find(tv, "eu tv")
    assert first.uri == second.uri == "https://live.example.org/a.m3u8#tv=live/eu"
    assert [r.work.media_type.value for r in (first, second)] == ["radio", "tv"] and first.match_confidence > second.match_confidence


def test_what_the_houses_screens_have(tv):
    tv.told = {**HERE, "house": {f"house/c{i}": {"name": f"Channel {i:02}x", "sender": "Kodi"} for i in range(30)},
               "library": [{"id": "movie:1", "title": "Matador", "year": 1978}]}
    assert len([i for i in tv.lineup("en-US") if i.startswith("house/")]) == 25
    assert "webplayer//tv/house/c29" in uris(find(tv, "channel 29x")) and uris(find(tv, "matador")) == ["webplayer//tv/house#movie%3A1#Matador"]


def test_what_the_house_lends(tv):
    lent = {"kind": "stream", "sender": "The town", "why": "its own channel", "says": [], "url": "https://live.example.org/town.m3u8"}
    films = {"kind": "films", "sender": "An archive", "why": "free films", "says": []}
    tv.told = {**HERE, "borrowed": [{**lent, "id": "town/town", "name": "Town TV"}, {**lent, "id": "x/eu", "name": "EU TV"},
                                    {**films, "id": "old/a", "name": "Old", "until": NOON + 60}, {**films, "id": "old/b", "name": "Older", "until": NOON - 60}],
               "films": [{"provider": "old", "id": "f", "title": "Balloon Land", "by": "", "url": "https://example.org/f.mp4", "seconds": 60}]}
    assert [i for i in tv.lineup("en-US") if i.partition("/")[0] not in ("films", "live")] == ["town/town", "old/a"]
    assert uris(find(tv, "town tv")) == ["webplayer//tv/town/town"] and uris(find(tv, "balloon land")) == ["webplayer//tv/old#f#Balloon%20Land"]
    tv.set("off", ["@house"])
    assert find(tv, "town tv") == find(tv, "balloon land") == []
