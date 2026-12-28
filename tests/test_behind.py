import json

import pytest
from conftest import ROOT

from ovos_media_provider_tv.behind import OWNERS, PAID_BY, about, behind, not_shown
from ovos_media_provider_tv.provider import Channel, fits

LANGS = sorted(p.name for p in (ROOT / "locale").iterdir())


def channel(**more):
    return Channel("x", "X", "stream", "The sender", "It may be shown here", ["x"], "https://x.example.org/x.m3u8", behind_source="https://www.example.org/x", **more)


def test_who_is_behind_it():
    assert behind(channel(owner="state", paid_by=("state", "ads"), paid_from="FR"), "en-US") == "Owner: the state (France). Funding: the state, advertising."
    assert behind(channel(owner="Alpac Capital", paid_by=("ads", "international"), paid_from="EU"), "da-DK") == "Ejer: Alpac Capital. Finansiering: reklamer, Den Europæiske Union."
    assert behind(channel(owner="The network", paid_by=("state",), paid_from="QA"), "da-DK") == "Ejer: The network. Finansiering: staten (Qatar)."
    assert behind(channel(paid_by=("donations",)), "en-US") == "Funding: donations." and behind(channel(), "en-US") == ""
    some = behind(channel(owner="Alpac Capital", paid_by=("international", "unknown"), paid_from="EU"), "da-DK")
    assert some.startswith("Ejer: Alpac Capital. Finansiering: Den Europæiske Union. Vi mangler oplysninger om resten af pengene.")
    assert behind(channel(paid_by=("ads",)), "") == "Funding: advertising."          # a provider that hasn't been asked in a language yet
    assert about(channel(paid_by=("ads",)), "xx-XX") == "The sender · Funding: advertising. · example.org" and about(channel(), "en-US") == "The sender"


@pytest.mark.parametrize("lang", LANGS)
def test_every_language(lang):
    texts = json.loads((ROOT / "locale" / lang / "tv.json").read_text(encoding="utf-8"))
    assert set(texts["behind"]) == {"owner", "money", *PAID_BY, *OWNERS} and all(texts["behind"].values())
    banned = not_shown(lang)
    assert "RT" in banned["rt"]["say"] and "833/2014" in banned["sputnik"]["law"] and not {"rte", "rtve", "ert"} & set(banned)
    assert behind(channel(owner="state", paid_from="QA"), lang).endswith("tar).")                 # Qatar, Catar, Katar


def test_what_a_provider_must_say():
    assert not fits(channel(owner="state", paid_by=("state",), paid_from="QA"))
    assert fits(channel(paid_by=("bandits",))) and fits(channel(owner="state", paid_from="Qatar"))
    wrong = channel(paid_by=("ads",))
    wrong.behind_source = ""
    assert fits(wrong)
