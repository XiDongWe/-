import os
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from .db import Session, Profile, Lesson, Activity, ROOT, migrate, today
from .models import Settings, Update, Generate, Action, ListeningAnswer
from .generator import generate
from .tracks import TRACKS, LANGS, sample, label
from .protection import seal, unseal
from .db import Preference, Explanation
from .review import now, schedule, clean
from .links import select_links
from .speech import router
from .pairing import router as pairing_router
from . import cards, daily, kana, meter, planner
import httpx


@asynccontextmanager
async def lifespan(app):
    migrate()
    yield


app = FastAPI(title="Haru · 多语言学习", lifespan=lifespan)
app.include_router(router)
app.include_router(pairing_router)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        if request.method != "GET" and request.headers.get("x-study") != "1":
            return JSONResponse({"detail": "无效的请求来源"}, 403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "禁止跨站访问"}, 403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "参数无效，请检查填写格式和范围。"}, 422)


def session(request: Request):
    code = request.headers.get("X-Track", "ko")
    if code not in TRACKS:
        raise HTTPException(422, "未知学习路线")
    with Session() as s:
        s.info["track"] = code
        s.info["profile"] = s.scalar(
            select(Profile.id).filter_by(user_id=1, language_id=code)
        )
        yield s


@app.get("/api/cards")
def deck(s=Depends(session)):
    return list(cards.collection(s).values())


@app.post("/api/cards/import")
def import_words(data: cards.Batch, s=Depends(session)):
    return cards.batch(s, data)


@app.post("/api/cards/remove")
def remove_word(data: cards.Target, s=Depends(session)):
    return cards.remove(s, data)


@app.post("/api/cards/rate")
def rate_word(data: cards.Rating, s=Depends(session)):
    return cards.rate(s, data)


@app.get("/api/tracks")
def tracks(s=Depends(session)):
    return dict(
        active=s.get(Preference, 1).track,
        options=[
            dict(code=k, lang=a, language=LANGS[a], track=b, level=c, title=label(k))
            for k, (a, b, c) in TRACKS.items()
        ],
    )


@app.put("/api/tracks/{code}")
def choose(code: str, s=Depends(session)):
    if code not in TRACKS:
        raise HTTPException(422, "未知学习路线")
    s.get(Preference, 1).track = code
    s.commit()
    return {"active": code}


def plan(s):
    base, key = config(s.get(Profile, 1))
    code = s.info["track"]
    if code != "ko":
        profile = s.get(Profile, s.info["profile"])
        local = profile.config or dict(
            goal=label(code) + " · 听读、拼写与表达", level=TRACKS[code][2]
        )
        base = Settings.model_validate(
            {
                **local,
                "url": base.url,
                "model": base.model,
                "call_limit": base.call_limit,
                "level": TRACKS[code][2],
            }
        )
    return base, key


def config(p):
    settings = Settings.model_validate(
        p.config
        or {
            "url": os.getenv("AI_BASE_URL", "https://api.openai.com/v1"),
            "model": os.getenv("AI_MODEL", "gpt-4o-mini"),
        }
    )
    return settings, unseal(p.secret) if p.config else os.getenv("AI_API_KEY", "")


@app.get("/api/settings")
def settings(s=Depends(session)):
    c, key = plan(s)
    return dict(**c.model_dump(), configured=bool(key), usage=meter.usage(s, today()))


@app.put("/api/settings")
def save(data: Update, s=Depends(session)):
    p = s.get(Profile, 1)
    old, key = config(p)
    p.secret = seal(
        "" if data.clear else data.key.strip() or (key if old.url == data.url else "")
    )
    target = s.get(Profile, s.info["profile"])
    target.config = data.model_dump(exclude={"clear", "key", "url", "model"})
    p.config = {
        **p.config,
        "url": data.url,
        "model": data.model,
        "call_limit": data.call_limit,
    }
    s.commit()
    return settings(s)


@app.post("/api/kana")
def ruby_text(data: kana.Request):
    return [kana.ruby(t, h) for t, h in data.rows]


@app.post("/api/explain")
def explain(data: meter.Question, s=Depends(session)):
    uid = daily.identity(data.kind, data.text)
    if data.context:
        from hashlib import sha256

        uid = sha256(
            ("context-v1|" + data.text + "\0" + data.context).encode()
        ).hexdigest()
    pk = (s.info["profile"], uid)
    cached = s.get(Explanation, pk)
    if cached:
        return dict(answer=cached.answer, cached=True)
    c, key = plan(s)
    if not key:
        raise HTTPException(409, "请先在设置中配置 AI 服务。")
    record = meter.reserve(s, today(), c.call_limit, "explain")
    answer = meter.ask(s, record, c, key, data, label(s.info["track"]))
    s.add(Explanation(profile=pk[0], uid=uid, answer=answer))
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        return dict(answer=s.get(Explanation, pk).answer, cached=True)
    return dict(answer=answer, cached=False)


@app.post("/api/daily")
def daily_list(s=Depends(session)):
    cfg, _ = plan(s)
    row = daily.generate(s, today(), cfg)
    return dict(day=row.day, **row.data)


@app.post("/api/daily/plan")
def coach(check: planner.CheckIn, s=Depends(session)):
    day = today()
    cfg, key = plan(s)
    row = daily.generate(s, day, cfg)
    old = row.data.get("coach")
    if cfg.planning == "fixed" or (
        old
        and not check.minutes
        and not (old.get("status") == "未配置 AI" and key and cfg.planning == "ai")
    ):
        return dict(day=day, **row.data)
    stats = planner.snapshot(s, day)
    advice = planner.suggest(cfg, stats, check)
    status = ""
    source = "local"
    if cfg.planning == "ai":
        if not key:
            status = "未配置 AI"
        else:
            try:
                advice = planner.ask(
                    s, cfg, key, day, stats, check, label(s.info["track"])
                )
                source = "ai"
            except HTTPException as exc:
                if exc.status_code == 409:
                    status = "今日已请求规划"
                elif exc.status_code == 429:
                    status = "今日请求已达上限"
                else:
                    raise
            except (
                httpx.HTTPError,
                httpx.InvalidURL,
                ValueError,
                TypeError,
                KeyError,
                IndexError,
            ):
                status = "AI 暂不可用"
    s.expire_all()
    if day != today() or plan(s) != (cfg, key):
        raise HTTPException(409, "日期或设置已更改，请重新打开。")
    latest = row.data.get("coach")
    if latest != old and (source != "ai" or (latest or {}).get("source") != "local"):
        return dict(day=day, **row.data)
    decision = planner.fit(cfg, check, stats, advice, source, status)
    row = daily.generate(s, day, cfg, coach=decision)
    return dict(day=day, **row.data)


@app.put("/api/daily/targets")
def change_targets(data: daily.Targets, s=Depends(session)):
    user = s.get(Profile, s.info["profile"])
    settings, key = plan(s)
    if s.info["track"] == "ko" and not user.config:
        user.secret = seal(key)
    user.config = {**settings.model_dump(), **data.model_dump()}
    row = daily.generate(
        s, today(), data, coach=planner.manual(settings, data.model_dump())
    )
    return dict(day=row.day, **row.data)


@app.get("/api/lexicon")
def dictionary_lookup(q: str = "", s=Depends(session)):
    from .lexicon import lookup

    if len(q) > 100:
        raise HTTPException(422, "查询词过长")
    return lookup(TRACKS[s.info["track"]][0], q)


@app.get("/api/bank/{kind}")
def browse(kind: Literal["words", "grammar", "sentences"], s=Depends(session)):
    result = {}
    for row in reversed(lessons(s)):
        if not row.source.startswith("AI") and "AI 更新" not in row.source:
            continue
        for category, item in daily.content(
            row.body, "AI 课程 · " + row.day + " · " + row.body["topic"]
        ):
            if category == kind:
                uid = daily.identity(kind, item["text"])
                result.setdefault(uid, dict(**item, uid=uid, generated=True))
    for category, item in daily.pool(s, today()):
        if category == kind:
            uid = daily.identity(kind, item["text"])
            result.setdefault(uid, dict(**item, uid=uid))
    return list(result.values())


@app.get("/api/daily/progress/{kind}")
def daily_progress(kind: Literal["words", "grammar", "sentences"], s=Depends(session)):
    """Count distinct rated entries in the current syllabus, including reviews."""
    ids = {
        daily.identity(k, x["text"])
        for k, x in daily.syllabus(s.info["track"])
        if k == kind
    }
    learned = {
        x["uid"]
        for row in s.scalars(select(daily.Daily).filter_by(profile=s.info["profile"]))
        for x in daily.entries(row.data, kind)
        if x.get("done") and x["uid"] in ids
    }
    # Supply same-level alternatives even for a one-item study plan.
    alternatives = [
        item["meaning"] for k, item in daily.syllabus(s.info["track"]) if k == kind
    ][:12]
    return {"total": len(ids), "learned": len(learned), "alternatives": alternatives}


@app.get("/api/daily/due")
def daily_due(s=Depends(session)):
    return daily.due(s, today())


@app.get("/api/daily/history")
def daily_history(s=Depends(session)):
    return [
        dict(day=r.day, **r.data)
        for r in s.scalars(
            select(daily.Daily)
            .filter_by(profile=s.info["profile"])
            .order_by(daily.Daily.day.desc())
        )
    ]


@app.post("/api/daily/rate")
def daily_rate(data: daily.Rating, s=Depends(session)):
    return daily.rate(s, today(), data)


def find(s, day):
    return s.scalar(select(Lesson).filter_by(profile=s.info["profile"], day=day))


def events(s, l):
    return s.scalars(
        select(Activity).filter_by(lesson=l.id).order_by(Activity.id)
    ).all()


def progress(s, l):
    state = {
        k: {}
        for k in (
            "words",
            "grammar",
            "reading",
            "favorite",
            "mistake",
            "listening",
            "dictation",
            "sentence",
        )
    }
    for e in events(s, l):
        if e.kind == "revision":
            key = e.value["module"]
            state[key] = {}
            if key == "words":
                state["favorite"] = {}
                state["mistake"] = {}
        elif e.kind in ("listening", "dictation", "sentence"):
            state[e.kind][e.id] = e.value
        else:
            state[e.kind][e.item] = e.value
    return state


def view(s, l):
    if not l:
        raise HTTPException(404, "该日没有课程")
    return dict(
        id=l.id,
        day=l.day,
        source=l.source,
        version=l.version,
        seconds=l.seconds,
        state=progress(s, l),
        **l.body,
    )


def lessons(s):
    return s.scalars(
        select(Lesson).filter_by(profile=s.info["profile"]).order_by(Lesson.day)
    ).all()


@app.get("/api/home")
def home(s=Depends(session)):
    rows = []
    due = []
    attempts = correct = 0
    next_due = None
    instant = now().isoformat()
    for l in lessons(s):
        p = progress(s, l)
        for i, word in p["words"].items():
            when = word.get("due", "")
            if when <= instant:
                due.append(dict(day=l.day, item=i, due=when))
            elif not next_due or when < next_due:
                next_due = when
        for section in ("dictation", "sentence"):
            attempts += len(p[section])
            correct += sum(x["correct"] for x in p[section].values())
        rows.append(
            dict(
                day=l.day,
                topic=l.body["topic"],
                seconds=l.seconds,
                words=len(p["words"]),
                grammar=len(p["grammar"]),
                reading=len(p["reading"]),
                mastered=sum(x["rating"] == 4 for x in p["words"].values()),
                attempts=len(p["listening"]),
                correct=sum(x["correct"] for x in p["listening"].values()),
                total=len(l.body["words"]) + len(l.body["grammar"]) + 1,
            )
        )
    return dict(
        today=today(),
        days=rows,
        due=sorted(due, key=lambda x: x["due"]),
        nextDue=next_due,
        writing=[correct, attempts],
    )


@app.get("/api/library")
def library(s=Depends(session)):
    return [view(s, l) for l in reversed(lessons(s))]


@app.get("/api/lessons/{day}")
def detail(day: date, s=Depends(session)):
    return view(s, find(s, day.isoformat()))


def commit(s, l):
    try:
        s.commit()
    except (IntegrityError, StaleDataError):
        s.rollback()
        raise HTTPException(409, "课程已更新，请刷新查看。")
    return view(s, l)


def card(code, slot):
    return dict(
        **sample(code, slot),
        slot=slot,
        track=code,
        title=label(code),
        id=0,
        version=0,
        day=today(),
        seconds=0,
        source="内置主题课"
        if slot
        else ("内置入门课" if code == "ko" else "内置示例课"),
        state={k: {} for k in ("words", "grammar", "reading", "favorite", "mistake")},
    )


def conflicts(course, history):
    terms = {w["ko"] for w in course["words"]}
    return any(
        (row.source.startswith("内置") and row.body["topic"] == course["topic"])
        or any(w["ko"] in terms for w in row.body["words"])
        for row in history
    )


@app.get("/api/offline")
def offline(s=Depends(session)):
    active = s.info["track"]
    history = lessons(s)
    available = not any(row.day == today() for row in history)
    result = []
    for code in [active] + [k for k in TRACKS if k != active and k[:2] == active[:2]]:
        for slot in (0, 1):
            course = card(code, slot)
            course["available"] = (
                code == active and available and not conflicts(course, history)
            )
            result.append(course)
    return result


@app.get("/api/starter")
def preview(request: Request = None):
    code = request.headers.get("X-Track", "ko") if request else "ko"
    if code not in TRACKS:
        raise HTTPException(422, "未知学习路线")
    return card(code, 0)


@app.post("/api/starter")
def introductory(slot: int = 0, s=Depends(session)):
    if slot not in (0, 1):
        raise HTTPException(422, "未知内置课")
    if find(s, today()):
        raise HTTPException(409, "今天已有课程，请刷新页面。")
    code = s.info["track"]
    course = card(code, slot)
    if conflicts(course, lessons(s)):
        raise HTTPException(409, "这节课已经学过或与已有课程重复。")
    l = Lesson(
        profile=s.info["profile"],
        day=today(),
        source=course["source"],
        body=sample(code, slot),
    )
    s.add(l)
    return commit(s, l)


@app.post("/api/generate")
def build(data: Generate, s=Depends(session)):
    return build_course(data, s, False)


@app.post("/api/auto")
def auto_course(s=Depends(session)):
    c, key = plan(s)
    if (
        not c.automatic
        or not key
        or find(s, today())
        or meter.usage(s, today())["attempted"]
    ):
        return {"generated": False}
    build_course(Generate(), s, True)
    return {"generated": True}


def build_course(data, s, automatic):
    day = today()
    l = find(s, day)
    if l and data.module == "all":
        return view(s, l)
    if data.module != "all" and (not l or data.version != l.version):
        raise HTTPException(409, "请先打开今日课程并刷新。")
    c, key = plan(s)
    saved_plan = s.scalar(
        select(daily.Daily).filter_by(profile=s.info["profile"], day=day)
    )
    decision = saved_plan.data.get("coach") if saved_plan else None
    effective = c
    if (
        decision
        and decision["base"] == planner.baseline(c)
        and decision["mode"] == c.planning
    ):
        effective = c.model_copy(
            update={
                **decision["targets"],
                "minutes": decision.get("minutes", c.minutes),
            }
        )
    history = []
    for row in lessons(s):
        p = progress(s, row)
        weak = [
            row.body["words"][i]["ko"] for i, x in p["words"].items() if x["rating"] < 3
        ]
        weak.extend(
            row.body["grammar"][i]["name"]
            for i, x in p["grammar"].items()
            if x["score"] < 100
        )
        scores = [x["score"] for k in ("grammar", "reading") for x in p[k].values()]
        scores.extend(int(x["correct"]) * 100 for x in p["listening"].values())
        history.append({**row.body, "weak": weak, "scores": scores})
    practice = {k: set() for k in daily.KINDS}
    practice.update(scores=[], weak=[])
    latest = {"words": {}, "grammar": {}}
    for saved in s.scalars(
        select(daily.Daily)
        .filter_by(profile=s.info["profile"])
        .order_by(daily.Daily.day)
    ):
        for k in daily.KINDS:
            for item in daily.entries(saved.data, k):
                if not item.get("done"):
                    continue
                practice[k].add(item["text"])
                if k in latest:
                    latest[k][item["uid"]] = item
                rating = item["review"]["rating"]
                practice["scores"].append([0, 0, 45, 80, 100][rating])
                if rating < 3:
                    practice["weak"].append(item["text"])

    practice["links"] = select_links(latest, now())

    def before():
        nonlocal record
        if today() != day:
            raise HTTPException(409, "日期已变化，请重新打开。")
        record = meter.reserve(s, day, c.call_limit, "auto" if automatic else "course")

    record = None
    if decision and decision.get("focus"):
        practice["focus"] = {
            k: decision[k] for k in ("focus", "action", "energy", "reviews")
        }
    body = generate(
        effective,
        key,
        data,
        l.body if l else None,
        history,
        s.info["track"],
        before=before,
        after=lambda res: meter.report(s, record, res),
        automatic=automatic,
        practice=practice,
    )
    version = l.version if l else None
    s.expire_all()
    if saved_plan and saved_plan.data.get("coach") != decision:
        raise HTTPException(409, "今日计划已更改，请按新计划生成。")
    if l and l.version != version:
        raise HTTPException(409, "课程已有变化，请刷新。")
    if today() != day or plan(s) != (c, key):
        raise HTTPException(409, "日期或学习设置已变化，请重新打开。")
    if l:
        s.add(
            Activity(
                lesson=l.id,
                kind="revision",
                item=0,
                version=l.version,
                value={"body": l.body, "module": data.module},
            )
        )
        l.body = body
        l.version += 1
        if l.source.startswith("内置"):
            l.source = "内置课 · AI 更新"
    else:
        l = Lesson(profile=s.info["profile"], day=day, source="AI 生成", body=body)
        s.add(l)
    try:
        s.flush()
    except (IntegrityError, StaleDataError):
        s.rollback()
        raise HTTPException(409, "课程已更新，请刷新查看。")
    daily.generate(s, day, c, refresh=True)
    return view(s, l)


@app.post("/api/lessons/{day}/actions")
def record(day: date, data: Action, s=Depends(session)):
    l = find(s, day.isoformat())
    if not l:
        raise HTTPException(404, "没有该课程")
    if l.version != data.version:
        raise HTTPException(409, "课程已更新，请刷新。")
    if data.kind == "time":
        s.execute(
            update(Lesson)
            .where(Lesson.id == l.id)
            .values(seconds=Lesson.seconds + data.seconds)
        )
        s.commit()
        return {"ok": True}
    kind, i = data.kind, data.item
    section = kind if kind in ("grammar", "reading") else "words"
    invalid = HTTPException(422, "学习项目或答案无效")
    if kind == "sentence":
        lines = l.body["reading"]["lines"]
        if i >= len(lines) or not data.typed.strip():
            raise invalid
        expected = lines[i]["ko"]
        s.add(
            Activity(
                lesson=l.id,
                kind=kind,
                item=i,
                value=dict(
                    correct=clean(data.typed) == clean(expected),
                    typed=data.typed,
                    expected=expected,
                ),
                version=l.version,
            )
        )
        return commit(s, l)
    if i >= (1 if section == "reading" else len(l.body[section])):
        raise invalid
    value = {"rating": data.rating}
    if kind == "dictation":
        if not data.typed.strip():
            raise invalid
        expected = l.body["words"][i]["ko"]
        ok = clean(expected) == clean(data.typed)
        s.add(
            Activity(
                lesson=l.id,
                kind=kind,
                item=i,
                version=l.version,
                value=dict(correct=ok, typed=data.typed, expected=expected),
            )
        )
        if not ok:
            s.add(
                Activity(
                    lesson=l.id,
                    kind="mistake",
                    item=i,
                    version=l.version,
                    value={"on": True},
                )
            )
        value = schedule(progress(s, l)["words"].get(i, {}), 3 if ok else 1)
        kind = "words"
    elif kind == "words" and data.rating:
        value = schedule(progress(s, l)["words"].get(i, {}), data.rating)
    if kind in ("words", "grammar") and not value["rating"]:
        raise invalid
    if kind in ("grammar", "reading"):
        quiz = (
            [l.body["grammar"][i]["quiz"]]
            if kind == "grammar"
            else l.body["reading"]["quiz"]
        )
        if len(quiz) != len(data.answers) or any(
            a < 0 or a >= len(q["options"]) for a, q in zip(data.answers, quiz)
        ):
            raise invalid
        value.update(
            answers=data.answers,
            score=round(
                100
                * sum(a == q["answer"] for a, q in zip(data.answers, quiz))
                / len(quiz)
            ),
        )
    if kind in ("favorite", "mistake"):
        value = {"on": not progress(s, l)[kind].get(i, {}).get("on", False)}
    s.add(Activity(lesson=l.id, kind=kind, item=i, value=value, version=l.version))
    return commit(s, l)


@app.post("/api/listening")
def listening(answers: list[ListeningAnswer], s=Depends(session)):
    if not 1 <= len(answers) <= 5000:
        raise HTTPException(422, "提交数量无效")
    courses = {}
    correct = 0
    for a in answers:
        if a.day not in courses:
            courses[a.day] = find(s, a.day)
        l = courses[a.day]
        if not l or l.version != a.version:
            raise HTTPException(409, "课程已变动，请刷新后重新练习。")
        b = l.body
        if a.section == "reading":
            items = (
                b["reading"]["lines"]
                + [w["example"] for w in b["words"]]
                + [e for g in b["grammar"] for e in g["examples"]]
            )
        else:
            items = b[a.section]
        if a.item >= len(items):
            raise HTTPException(422, "无效的听音练习")
        item = items[a.item]
        expected = item["meaning" if a.section == "grammar" else "zh"]
        ok = expected == a.choice
        correct += int(ok)
        info = dict(lesson=l.id, item=a.item, version=l.version)
        s.add(
            Activity(
                **info,
                kind="listening",
                value=dict(
                    section=a.section, choice=a.choice, expected=expected, correct=ok
                ),
            )
        )
        if not ok and a.section == "words":
            s.add(
                Activity(
                    **info,
                    kind="words",
                    value=schedule(progress(s, l)["words"].get(a.item, {}), 1),
                )
            )
            s.add(Activity(**info, kind="mistake", value={"on": True}))
    s.commit()
    return {"correct": correct, "total": len(answers)}


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
