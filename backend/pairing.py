"""Temporary authenticated study-data exchange. No credentials or settings in snapshots."""

import hashlib
import ipaddress
import json
import secrets
import socket
import threading
import time
from datetime import date
from copy import deepcopy
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from .db import Daily, Lesson, Profile, Session, Activity, Flashcard
from .models import Course
from .tracks import TRACKS
from .cards import token, builtin
from .daily import KINDS, identity, entries

router = APIRouter()
MAX = 12 * 1024 * 1024
lock = threading.Lock()
state = {}
networks = [
    ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
]


def private(ip):
    return any(ipaddress.ip_address(ip) in network for network in networks)


def translate(p, phone=False):
    p = deepcopy(p)
    for k in KINDS:
        queue = (p.get("coach") or {}).get("queue", {}).get(k, {})
        for x in entries(p, k):
            old = x["uid"]
            x["uid"] = (
                k + "|" + token(x["text"]).rstrip("。！？!?.")
                if phone
                else identity(k, x["text"])
            )
            if old in queue:
                queue[x["uid"]] = queue.pop(old)
    return p


def reviews(x):
    return (x.get("review") or {}).get("reviews", 0)


def combine(a, b):
    # Keep the planned list with more work done. Preserve extra completed items.
    def done(p):
        return sum(bool(x.get("done")) for k in KINDS for x in p[k])

    if done(b) > done(a):
        a, b = b, a
    result = deepcopy(a)
    for k in KINDS:
        indexed = {x["uid"]: x for x in entries(result, k)}
        for item in entries(b, k):
            if not item.get("done"):
                continue
            old = indexed.get(item["uid"])
            if not old:
                result.setdefault("reviewed", {}).setdefault(k, []).append(item)
                indexed[item["uid"]] = item
            elif not old.get("done") or reviews(item) > reviews(old):
                old.update(item)
    return result


def merge(s, request):
    from .main import progress

    result = {"routes": {}, "conflicts": 0, "courses": 0, "daily": 0}
    profiles = {
        x.language_id: x.id for x in s.scalars(select(Profile).filter_by(user_id=1))
    }
    for code, pid in profiles.items():
        if code not in TRACKS:
            continue
        incoming = request["routes"].get(code, {})
        outgoing = {"courses": [], "plans": [], "cards": []}
        daily = {r.day: r for r in s.scalars(select(Daily).filter_by(profile=pid))}
        for p in incoming.get("plans", []):
            day = date.fromisoformat(p["day"]).isoformat()
            data = translate(
                {k: v for k, v in p.items() if k != "day" and v is not None}
            )
            if day in daily:
                row = daily[day]
                row.data = combine(row.data, data)
            else:
                daily[day] = Daily(profile=pid, day=day, data=data)
                s.add(daily[day])
        for day, row in daily.items():
            outgoing["plans"].append(dict(day=day, **translate(row.data, True)))
        result["daily"] += len(daily)
        cards = {
            c.token: c for c in s.scalars(select(Flashcard).filter_by(profile=pid))
        }
        for card in incoming.get("cards", []):
            key = token(card["word"])
            if key not in cards:
                cards[key] = Flashcard(
                    profile=pid,
                    token=key,
                    content={
                        k: v for k, v in card.items() if k not in ("review", "custom")
                    }
                    if card.get("custom")
                    else {},
                    review={},
                )
                s.add(cards[key])
            local = cards[key]
            if reviews(card) > (local.review or {}).get("reviews", 0):
                local.review = card["review"]
        for card in cards.values():
            content = card.content or builtin(code).get(card.token)
            if content:
                outgoing["cards"].append(
                    {
                        **content,
                        "review": card.review,
                        "custom": content.get("custom", bool(card.content)),
                    }
                )
        courses = {x.day: x for x in s.scalars(select(Lesson).filter_by(profile=pid))}
        phone = {
            date.fromisoformat(x["day"]).isoformat(): x
            for x in incoming.get("courses", [])
        }
        for day in sorted(courses.keys() | phone.keys()):
            other = phone.get(day)
            row = courses.get(day)
            if other:
                body = Course.model_validate(other).model_dump()
                if row and Course.model_validate(row.body).model_dump() != body:
                    result["conflicts"] += 1
                    continue
                if not row:
                    row = Lesson(
                        profile=pid,
                        day=day,
                        source=other["source"],
                        body=body,
                        seconds=0,
                    )
                    s.add(row)
                    s.flush()
                row.seconds = max(row.seconds, other["seconds"])
                saved = progress(s, row)
                for kind in ("words", "grammar", "reading", "favorite", "mistake"):
                    for i, value in other["state"][kind].items():
                        i = int(i)
                        if (
                            not 0
                            <= i
                            < (
                                1
                                if kind == "reading"
                                else len(
                                    body["grammar" if kind == "grammar" else "words"]
                                )
                            )
                        ):
                            continue
                        prev = saved[kind].get(i)
                        if (
                            prev
                            and value.get("reviews", 0) <= prev.get("reviews", 0)
                            and not (value.get("on") and not prev.get("on"))
                        ):
                            continue
                        s.add(
                            Activity(
                                lesson=row.id,
                                item=i,
                                kind=kind,
                                value=value,
                                version=row.version,
                                day=day,
                            )
                        )
                attempts = len(saved["listening"])
                successes = sum(
                    bool(x.get("correct")) for x in saved["listening"].values()
                )
                for i in range(min(5000, other.get("attempts", 0) - attempts)):
                    s.add(
                        Activity(
                            lesson=row.id,
                            item=0,
                            kind="listening",
                            version=row.version,
                            day=day,
                            value={"correct": i < other.get("correct", 0) - successes},
                        )
                    )
                for kind in ("dictation", "sentence"):
                    values = other.get("marks", {}).get(kind, [])
                    for score in values[len(saved[kind]) :]:
                        s.add(
                            Activity(
                                lesson=row.id,
                                item=0,
                                kind=kind,
                                version=row.version,
                                day=day,
                                value={"correct": score == 100},
                            )
                        )
                s.flush()
            current = progress(s, row)
            marks = {
                k: [int(x["correct"]) * 100 for x in current.pop(k).values()]
                for k in ("sentence", "dictation")
            }
            scores = marks["sentence"] + marks["dictation"]
            listening = current.pop("listening")
            outgoing["courses"].append(
                dict(
                    **row.body,
                    day=day,
                    id=row.id,
                    version=row.version,
                    source=row.source,
                    seconds=row.seconds,
                    state=current,
                    marks=marks,
                    writing=[sum(scores) // 100, len(scores)],
                    attempts=len(listening),
                    correct=sum(bool(v["correct"]) for v in listening.values()),
                )
            )
        result["courses"] += len(outgoing["courses"])
        if any(outgoing.values()):
            result["routes"][code] = outgoing
    return result


def receive(conn, size):
    buf = bytearray()
    while len(buf) < size:
        part = conn.recv(min(65536, size - len(buf)))
        if not part:
            raise EOFError
        buf.extend(part)
    return bytes(buf)


def serve(server, cipher, event):
    with server:
        while not event.is_set() and time.monotonic() < event.until:
            try:
                conn, addr = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                if not private(addr[0]):
                    continue
                conn.settimeout(10)
                try:
                    nonce = secrets.token_bytes(12)
                    conn.sendall(nonce)
                    size = int.from_bytes(receive(conn, 4), "big")
                    if not 16 <= size <= MAX:
                        continue
                    iv = receive(conn, 12)
                    data = cipher.decrypt(iv, receive(conn, size), b"haru-in" + nonce)
                    if event.is_set() or time.monotonic() >= event.until:
                        break
                except Exception:
                    continue
                try:
                    with Session() as s:
                        result = merge(s, json.loads(data))
                        raw = json.dumps(
                            result, ensure_ascii=False, separators=(",", ":")
                        ).encode()
                        if len(raw) + 16 > MAX:
                            raise ValueError()
                        if event.is_set():
                            break
                        s.commit()
                    reply = secrets.token_bytes(12)
                    body = cipher.encrypt(reply, raw, b"haru-out" + nonce + iv)
                    conn.sendall(reply + len(body).to_bytes(4, "big") + body)
                    event.message = f"已同步 {result['daily']} 份清单、{result['courses']} 节课程。不同主题保留各自进度 {result['conflicts']} 节。"
                except Exception:
                    event.message = "同步未完成，请重新配对。"
                break
    event.set()


@router.post("/api/pair/{action}")
def pairing(action: str, request: Request):
    if request.url.hostname not in ("127.0.0.1", "localhost", "testserver"):
        raise HTTPException(403, "请在电脑本机操作。")
    with lock:
        event = state.get("session")
        if action == "status":
            return dict(
                active=bool(event and not event.is_set()),
                message=getattr(event, "message", "配对已过期"),
            )
        if event:
            event.set()
        if action == "stop":
            return {"active": False}
        if action != "start":
            raise HTTPException(404)
        addresses = sorted(
            set(
                ip
                for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                if private(ip)
            ),
            key=lambda ip: not ip.startswith("192.168."),
        )
        if not addresses:
            raise HTTPException(409, "请连接 Wi-Fi 或局域网后重试。")
        server = socket.socket()
        server.bind(("", 0))
        server.listen(3)
        server.settimeout(1)
        event = threading.Event()
        event.until = time.monotonic() + 180
        state["session"] = event
        code = "".join(
            secrets.choice("23456789ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(20)
        )
        cipher = AESGCM(hashlib.sha256(code.encode()).digest())
        port = server.getsockname()[1]
        threading.Thread(
            target=serve, args=(server, cipher, event), daemon=True
        ).start()
        return dict(
            active=True, addresses=[f"{ip}:{port}" for ip in addresses], code=code
        )
