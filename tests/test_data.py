"""Every language has every text, and the page fits the control panel."""
import re

import pytest
from conftest import LANGS, ROOT, load


@pytest.mark.parametrize("lang", LANGS)
def test_texts(lang):
    here, english = ROOT / "locale" / lang, ROOT / "locale" / "en-US"
    assert sorted(f.name for f in here.iterdir()) == ["controlpanel.json", "tv.json"]
    for name in ("controlpanel.json", "tv.json"):
        mine = load(here / name)
        assert set(mine) == set(load(english / name)) and all(v for k, v in mine.items() if k != "in"), name      # Basque has no such word


def test_the_panel():
    page, texts = load(ROOT / "controlpanel.json"), load(ROOT / "locale/en-US/controlpanel.json")
    code, bus = (ROOT / "panel.py").read_text(encoding="utf-8"), (ROOT.parent / "docs/bus.yaml").read_text(encoding="utf-8")
    assert set(re.findall(r"'(tv\.\w+)'", str(page))) | set(re.findall(r"\"(tv\.\w+)\"", code)) == set(texts) and page["bus"] == "ovos.tv."
    for message in re.findall(r"'(?:send|query)': 'ovos\.tv\.([\w.]+)'", str(page)):
        assert f'("{message}"' in code and f"ovos.tv.{message}:" in bus, message


def test_the_panel_takes_the_page():
    """A list's meta is a label: a bare "{field}" makes the control panel leave the whole page out."""
    for block in load(ROOT / "controlpanel.json")["blocks"]:
        if "meta" in block:
            assert not str(block["meta"]).startswith("{") or isinstance(block["meta"], dict), block["meta"]
