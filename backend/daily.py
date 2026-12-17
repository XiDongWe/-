"""Persistent, per-route daily study queues. Never rewrite a saved lesson."""

from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from .db import Daily, Lesson
from .offline_bank import extra
from .graded import syllabus
from .tracks import TRACKS, label, sample
from .cards import collection, builtin, token
from . import review
from .review import schedule

KINDS = ("words", "grammar", "sentences")


class Targets(BaseModel):
    words: int = Field(ge=1, le=40)
    grammar: int = Field(ge=1, le=10)
    sentences: int = Field(ge=1, le=30)


class Rating(BaseModel):
    day: str
    kind: Literal["words", "grammar", "sentences"]
    uid: str = Field(max_length=64)
    due_only: bool = False
    rating: int = Field(ge=1, le=4)


def identity(kind, text):
    return sha256((kind + "|" + token(text).rstrip("。！？!?.")).encode()).hexdigest()


def content(course, source):
    for w in course["words"]:
        yield (
            "words",
            dict(
                text=w["ko"],
                meaning=w["zh"],
                reading=w["hanja"],
                example=w["example"],
                source=source,
            ),
        )
    for g in course["grammar"]:
        yield (
            "grammar",
            dict(
                text=g["name"],
                meaning=g["meaning"],
                rule=g["rule"],
                example=g["examples"][0],
                source=source,
            ),
        )
    for x in (
        course["reading"]["lines"]
        + [w["example"] for w in course["words"]]
        + [e for g in course["grammar"] for e in g["examples"]]
    ):
        yield "sentences", dict(text=x["ko"], meaning=x["zh"], source=source)


@lru_cache(maxsize=22)
def stock(code):
    result = []
    for i in (0, 1):
        c = sample(code, i)
        result.extend(content(c, label(code) + " · " + c["topic"]))
    for w in builtin(code).values():
        if w["source"] == "扩展词汇":
            result.append(
                (
                    "words",
                    dict(
                        text=w["word"],
                        meaning=w["meaning"],
                        reading=w["reading"],
                        source=label(code),
                    ),
                )
            )
    return result


def pool(s, day):
    code = s.info["track"]
    courses = s.scalars(
        select(Lesson).filter_by(profile=s.info["profile"]).order_by(Lesson.day.desc())
    ).all()
    for row in courses:
        if row.day == day:
            yield from content(row.body, row.body["topic"])
    yield from stock(code)
    for w in collection(s).values():
        if w.get("custom"):
            yield (
                "words",
                dict(
                    text=w["word"],
                    meaning=w["meaning"],
                    reading=w["reading"],
                    source=w["source"],
                ),
            )
    for row in courses:
        if row.day != day:
            yield from content(row.body, row.body["topic"])
    yield from extra(code)
    # Same language only. Neighbouring levels supply extra material when needed.
    codes = [c for c in TRACKS if c[:2] == code[:2]]
    for other in sorted(
        codes,
        key=lambda c: (
            TRACKS[c][1] != TRACKS[code][1],
            abs(codes.index(c) - codes.index(code)),
        ),
    ):
        if other != code:
            yield from stock(other)


def commit(s):
    try:
        s.commit()
    except (IntegrityError, StaleDataError):
        s.rollback()
        raise HTTPException(409, "清单刚刚发生变化，请重新打开。")


def entries(data, kind):
    yield from data[kind]
    yield from data.get("reviewed", {}).get(kind, [])


def due(s, day):
    # A later rating supersedes earlier snapshots without editing past days.
    latest = {k: {} for k in KINDS}
    for row in s.scalars(
        select(Daily)
        .filter(Daily.profile == s.info["profile"], Daily.day <= day)
        .order_by(Daily.day)
    ):
        for k in KINDS:
            for x in entries(row.data, k):
                if x.get("done") and x.get("review"):
                    latest[k][x["uid"]] = x
    cutoff = review.now().isoformat()
    return {
        k: sorted(
            [
                dict(x, repeat=True, done=False)
                for x in items.values()
                if x["review"]["due"] <= cutoff
            ],
            key=lambda x: x["review"]["due"],
        )
        for k, items in latest.items()
    }


def generate(s, day, settings, refresh=False, *, coach=None, reset=False):
    profile = s.info["profile"]
    row = s.scalar(select(Daily).filter_by(profile=profile, day=day))
    targets = {k: getattr(settings, k) for k in KINDS}
    if row and not reset and coach is None:
        saved = row.data.get("coach")
        if (
            saved
            and saved["base"] == targets
            and saved["mode"] == getattr(settings, "planning", None)
            and saved["budget"] == settings.minutes
        ):
            coach = saved
    # Coach limits the suggested session, never the full daily list.
    if (
        row
        and not refresh
        and row.data.get("syllabus") == 1
        and row.data["targets"] == targets
        and row.data.get("coach") == coach
    ):
        commit(s)
        return row
    seen = {}
    for old in s.scalars(
        select(Daily)
        .filter(Daily.profile == profile, Daily.day < day)
        .order_by(Daily.day)
    ):
        for k in KINDS:
            for item in entries(old.data, k):
                seen[item["uid"]] = (old.day, item.get("review", {}))
    banks = defaultdict(dict)
    for k, item in syllabus(s.info["track"]):
        uid = identity(k, item["text"])
        banks[k].setdefault(uid, dict(**item, uid=uid))
    # Theme lessons can prioritize a matching syllabus item, never introduce
    # ungraded entries into the daily queue.
    lesson = s.scalar(select(Lesson).filter_by(profile=profile, day=day))
    if lesson:
        front = defaultdict(dict)
        for k, item in content(lesson.body, lesson.body["topic"]):
            uid = identity(k, item["text"])
            if uid in banks[k]:
                front[k][uid] = banks[k][uid]
        for k in KINDS:
            banks[k] = {**front[k], **banks[k]}
    data = {"targets": targets, "syllabus": 1}
    if coach:
        data["coach"] = coach
    if row and "reviewed" in row.data:
        data["reviewed"] = row.data["reviewed"]
    for k in KINDS:
        prior = row.data[k] if row else []
        keep = [x for x in prior if x.get("done")]
        if not refresh and row and row.data.get("syllabus") == 1:
            keep.extend(x for x in prior if not x.get("done") and x["uid"] in banks[k])
        kept = {x["uid"] for x in keep}
        kept.update(x["uid"] for x in data.get("reviewed", {}).get(k, []))
        candidates = [
            x
            for uid, x in banks[k].items()
            if uid not in kept and not seen.get(uid, ("", {}))[1]
        ]
        candidates.sort(key=lambda x: seen.get(x["uid"], ("", {}))[0])
        data[k] = (keep + candidates)[
            : max(targets[k], sum(bool(x.get("done")) for x in keep))
        ]
    if row:
        row.data = data
    else:
        row = Daily(profile=profile, day=day, data=data)
        s.add(row)
    try:
        commit(s)
    except HTTPException:
        # Two tabs can open the same route at the start of a new day.
        if refresh or coach or reset:
            raise
        row = s.scalar(select(Daily).filter_by(profile=profile, day=day))
        if not row:
            raise
    return row


def rate(s, day, r):
    if r.day != day:
        raise HTTPException(409, "日期已变更，请重新打开今日清单。")
    row = s.scalar(select(Daily).filter_by(profile=s.info["profile"], day=day))
    if not row:
        raise HTTPException(404, "没有今日清单。")
    if r.due_only:
        prior = next((x for x in due(s, day)[r.kind] if x["uid"] == r.uid), None)
        if not prior:
            raise HTTPException(409, "这条内容已复习，请刷新清单。")
        if not any(x["uid"] == r.uid for x in row.data[r.kind]):
            reviewed = dict(row.data.get("reviewed", {}))
            items = [x for x in reviewed.get(r.kind, []) if x["uid"] != r.uid]
            item = dict(prior, done=True, review=schedule(prior["review"], r.rating))
            reviewed[r.kind] = [*items, item]
            row.data = {**row.data, "reviewed": reviewed}
            commit(s)
            return item
    items = list(row.data[r.kind])
    for i, x in enumerate(items):
        if x["uid"] != r.uid:
            continue
        items[i] = {
            **x,
            "done": True,
            "review": schedule(x.get("review", {}), r.rating),
        }
        row.data = {**row.data, r.kind: items}
        commit(s)
        return items[i]
    raise HTTPException(409, "清单已调整，请刷新后再试。")
