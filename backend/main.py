import os
from contextlib import asynccontextmanager
from datetime import date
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
from .starter import starter
from .speech import router


@asynccontextmanager
async def lifespan(app):
    migrate()
    yield


app = FastAPI(title="Haru · 韩语学习", lifespan=lifespan)
app.include_router(router)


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


def session():
    with Session() as s:
        yield s


def config(p):
    settings = Settings.model_validate(
        p.config
        or {
            "url": os.getenv("AI_BASE_URL", "https://api.openai.com/v1"),
            "model": os.getenv("AI_MODEL", "gpt-4o-mini"),
        }
    )
    return settings, p.secret if p.config else os.getenv("AI_API_KEY", "")


@app.get("/api/settings")
def settings(s=Depends(session)):
    c, key = config(s.get(Profile, 1))
    return dict(**c.model_dump(), configured=bool(key))


@app.put("/api/settings")
def save(data: Update, s=Depends(session)):
    p = s.get(Profile, 1)
    old, key = config(p)
    p.secret = (
        "" if data.clear else data.key.strip() or (key if old.url == data.url else "")
    )
    p.config = data.model_dump(exclude={"clear", "key"})
    s.commit()
    return settings(s)


def find(s, day):
    return s.scalar(select(Lesson).filter_by(profile=1, day=day))


def events(s, l):
    return s.scalars(
        select(Activity).filter_by(lesson=l.id).order_by(Activity.id)
    ).all()


def progress(s, l):
    state = {
        k: {}
        for k in ("words", "grammar", "reading", "favorite", "mistake", "listening")
    }
    for e in events(s, l):
        if e.kind == "revision":
            key = e.value["module"]
            state[key] = {}
            if key == "words":
                state["favorite"] = {}
                state["mistake"] = {}
        elif e.kind == "listening":
            state["listening"][e.id] = e.value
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
    return s.scalars(select(Lesson).filter_by(profile=1).order_by(Lesson.day)).all()


@app.get("/api/home")
def home(s=Depends(session)):
    rows = []
    for l in lessons(s):
        p = progress(s, l)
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
    return dict(today=today(), days=rows)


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


@app.get("/api/starter")
def preview():
    return dict(
        **starter(),
        id=0,
        version=0,
        day=today(),
        seconds=0,
        source="内置入门课",
        state={k: {} for k in ("words", "grammar", "reading", "favorite", "mistake")},
    )


@app.post("/api/starter")
def introductory(s=Depends(session)):
    if find(s, today()) or any(l.source.startswith("内置") for l in lessons(s)):
        raise HTTPException(409, "今天已有课程或已使用过入门课。")
    body = starter()
    used = {w["ko"] for l in lessons(s) for w in l.body["words"]}
    if used.intersection(w["ko"] for w in body["words"]):
        raise HTTPException(409, "入门课与已有课程重复。")
    l = Lesson(profile=1, day=today(), source="内置入门课", body=body)
    s.add(l)
    return commit(s, l)


@app.post("/api/generate")
def build(data: Generate, s=Depends(session)):
    day = today()
    l = find(s, day)
    if l and data.module == "all":
        return view(s, l)
    if data.module != "all" and (not l or data.version != l.version):
        raise HTTPException(409, "请先打开今日课程并刷新。")
    c, key = config(s.get(Profile, 1))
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
    body = generate(c, key, data, l.body if l else None, history)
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
        l = Lesson(profile=1, day=day, source="AI 生成", body=body)
        s.add(l)
    return commit(s, l)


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
    if i >= (1 if section == "reading" else len(l.body[section])):
        raise invalid
    value = {"rating": data.rating}
    if kind in ("words", "grammar") and not data.rating:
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
            s.add(Activity(**info, kind="mistake", value={"on": True}))
    s.commit()
    return {"correct": correct, "total": len(answers)}


dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
