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

"""Who owns a channel and who pays for it, told the same way for all of them and without judging; and the channels that may
not be shown. A provider gives the facts (Channel.owner, paid_by, paid_from, behind_source), and the words are made here."""
import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).parent
#: what a channel can be paid by; the first four are those of a country (Channel.paid_from)
PAID_BY = ("state", "public", "licence", "parliament", "international", "ads", "private", "donations", "unknown")
#: an owner that isn't a name
OWNERS = ("state", "public", "parliament")
OF_A_COUNTRY = PAID_BY[:4]


@lru_cache(maxsize=4)
def _words(lang):
    folder = HERE / "locale" / lang
    return json.loads(((folder if lang and folder.is_dir() else HERE / "locale" / "en-US") / "tv.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def _countries(lang):
    names = json.loads((HERE / "countries.json").read_text(encoding="utf-8"))
    return names.get(lang) or names["en-US"]


def behind(channel, lang):
    """"Owner: the state (France). Funding: the state, advertising." Nothing known: "", never a guess."""
    words, country = _words(lang)["behind"], _countries(lang).get(channel.paid_from, channel.paid_from)
    named = []                                   # the country stands there once

    def word(kind):
        if kind == "international" and country:
            return country                       # the UN, the EU
        if kind not in OF_A_COUNTRY or not country or named:
            return words[kind]
        named.append(country)
        return f"{words[kind]} ({country})"

    owner = channel.owner and (word(channel.owner) if channel.owner in OWNERS else channel.owner)
    money = ", ".join(word(kind) for kind in channel.paid_by if kind != "unknown")
    told = [f"{words[name]}: {what}." for name, what in (("owner", owner), ("money", money)) if what]
    return " ".join(told + ([words["unknown"]] if "unknown" in channel.paid_by else []))       # said, not guessed at


def about(channel, lang):
    """The same for a list to read: who sends it, who is behind it, and where that is from."""
    told, where = behind(channel, lang), urlsplit(channel.behind_source).hostname or ""
    return " · ".join(x for x in (channel.sender, told, told and where.removeprefix("www.")) if x)


def not_shown(lang):
    """{what one can say: {"title", "say", "law", "link"}} of the channels that may not be shown, and why."""
    return {name: {"title": x["title"], **_words(lang)["not_shown"][x["id"]], "link": x["law"]}
            for x in json.loads((HERE / "not_shown.json").read_text(encoding="utf-8")) for name in x["names"]}
