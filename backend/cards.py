"""Route-local flashcards and UTF-8 delimited vocabulary imports."""

import csv
import io
import unicodedata
from functools import lru_cache

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .db import Flashcard
from .review import schedule
from .tracks import sample
from .vocab import entries


def token(text):
    return " ".join(
        unicodedata.normalize("NFKC", text).casefold().replace("’", "'").split()
    )


@lru_cache(maxsize=22)
def builtin(code):
    cards = {}
    for slot in (0, 1):
        lesson = sample(code, slot)
        for w in lesson["words"]:
            cards[token(w["ko"])] = dict(
                word=w["ko"],
                meaning=w["zh"],
                reading=w["hanja"],
                example=w["example"],
                source=lesson["topic"],
            )
    for e in entries(code):
        cards[token(e["word"])] = dict(**e, source="扩展词汇")
    return cards


def collection(s):
    base = builtin(s.info["track"])
    result = {k: dict(**v, review={}) for k, v in base.items()}
    for row in s.scalars(
        select(Flashcard).filter_by(profile=s.info["profile"]).order_by(Flashcard.id)
    ):
        content = row.content or base.get(row.token)
        if content:
            result[row.token] = dict(
                **content, review=row.review, custom=bool(row.content)
            )
    return result


class Batch(BaseModel):
    text: str = Field(min_length=1, max_length=250_000)
    save: bool = False


def parse(text, known):
    raw = text.lstrip("\ufeff").strip("\r\n")
    delim = "\t" if "\t" in raw else ","
    reader = csv.reader(io.StringIO(raw, newline=""), delimiter=delim, strict=True)
    seen = set(known)
    valid, errors = [], []
    skipped = 0
    try:
        for i, row in enumerate(reader, 1):
            if i > 1001:
                raise HTTPException(422, "每批最多导入 1000 个词。")
            values = [x.strip() for x in row]
            if not any(values):
                continue
            if i == 1 and [v.lower() for v in values[:2]] in (
                ["单词", "释义"],
                ["word", "meaning"],
                ["单词", "中文"],
            ):
                continue
            word, meaning, reading = (values + ["", "", ""])[:3]
            if len(values) not in (2, 3) or not word or not meaning:
                errors.append(f"第 {i} 行需要单词、释义，可加读音。")
            elif (
                len(word) > 100
                or len(meaning) > 300
                or len(reading) > 120
                or any(unicodedata.category(c) == "Cc" for c in "".join(values))
            ):
                errors.append(f"第 {i} 行过长或包含控制字符。")
            elif token(word) in seen:
                skipped += 1
            else:
                seen.add(token(word))
                valid.append(
                    dict(word=word, meaning=meaning, reading=reading, source="我的导入")
                )
    except csv.Error:
        raise HTTPException(422, f"第 {reader.line_num} 行附近的引号或字段格式错误。")
    if len(valid) > 1000:
        raise HTTPException(422, "每批最多导入 1000 个词。")
    return dict(rows=valid, errors=errors, skipped=skipped)


def commit(s):
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409, "词库已变更，请刷新后再试。")


def batch(s, data):
    result = parse(data.text, collection(s))
    if data.save:
        if result["errors"] or not result["rows"]:
            raise HTTPException(422, "请先处理格式错误，并确认有可导入的新词。")
        for entry in result["rows"]:
            s.add(
                Flashcard(
                    profile=s.info["profile"], token=token(entry["word"]), content=entry
                )
            )
        commit(s)
    return result


class Target(BaseModel):
    word: str = Field(min_length=1, max_length=100)


def remove(s, data):
    row = s.scalar(
        select(Flashcard).filter_by(profile=s.info["profile"], token=token(data.word))
    )
    if not row or not row.content:
        raise HTTPException(404, "只能移除当前路线中自行导入的词卡。")
    s.delete(row)
    commit(s)
    return {"removed": True}


class Rating(Target):
    rating: int = Field(ge=1, le=4)


def rate(s, data):
    key = token(data.word)
    profile = s.info["profile"]
    row = s.scalar(select(Flashcard).filter_by(profile=profile, token=key))
    if not row:
        if key not in builtin(s.info["track"]):
            raise HTTPException(404, "未找到当前路线的词卡。")
        row = Flashcard(profile=profile, token=key, review={})
        s.add(row)
    row.review = schedule(row.review, data.rating)
    commit(s)
    return row.review
