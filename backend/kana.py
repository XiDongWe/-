"""Keep okurigana outside the ruby base. The spoken text remains unchanged."""

import re
import threading
from functools import lru_cache
from pydantic import BaseModel, Field
from .models import Text

local = threading.local()
KANJI = re.compile(r"[一-鿿々]+")


def hiragana(text):
    return "".join(chr(ord(c) - 96) if "ァ" <= c <= "ヶ" else c for c in text)


def annotate(text, reading):
    match = KANJI.search(text)
    if not match or not re.fullmatch("[ぁ-ゖー]+", reading):
        return [[text, ""]]
    before = text[: match.start()]
    if not reading.startswith(hiragana(before)):
        return [[text, reading]]
    rest = reading[len(before) :]
    after = text[match.end() :]
    head = [[before, ""]] if before else []
    if not after:
        return head + [[match.group(), rest]]
    suffix = re.match(r"[^一-鿿々]+", after).group()
    if suffix == after and rest.endswith(hiragana(after)):
        return head + [[match.group(), rest[: -len(after)]], [after, ""]]
    i = rest.find(hiragana(suffix), 1)
    if i < 1:
        return [[text, reading]]
    return head + [[match.group(), rest[:i]]] + annotate(after, rest[i:])


@lru_cache(maxsize=1)
def dictionary():
    from sudachipy import dictionary

    return dictionary.Dictionary(dict="small")


@lru_cache(maxsize=4096)
def ruby(text, hint=""):
    if hint and re.fullmatch("[ぁ-ゖァ-ヿー]+", hint):
        return annotate(text, hiragana(hint))
    if not hasattr(local, "tokenizer"):
        local.tokenizer = dictionary().tokenizer()
    result = []
    for part in local.tokenizer.tokenize(text):
        result.extend(annotate(part.surface(), hiragana(part.reading_form())))
    return result if "".join(x[0] for x in result) == text else [[text, ""]]


class Request(BaseModel):
    rows: list[tuple[Text, str]] = Field(max_length=100)
