"""Every language has every line, with the same {placeholders}."""
import json
import re
from pathlib import Path

import pytest

DIR = Path(__file__).parent.parent / "game" / "static" / "i18n"
EN = json.loads((DIR / "en.json").read_text())


@pytest.mark.parametrize("lang", ["hi", "pt-BR", "id"])
def test_language_is_complete(lang):
    tr = json.loads((DIR / f"{lang}.json").read_text())
    assert set(tr) == set(EN)
    for k, text in EN.items():
        assert set(re.findall(r"\{\w+\}", text)) == set(re.findall(r"\{\w+\}", tr[k])), k
        assert tr[k].strip()


def test_every_tagged_text_has_an_english_line():
    html = (DIR.parent.parent / "templates" / "index.html").read_text()
    assert set(re.findall(r'data-i18n="([^"]+)"', html)) <= set(EN)
