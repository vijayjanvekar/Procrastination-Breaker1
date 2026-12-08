import hashlib
import hmac
import re
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import os

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from db import connect, initialize
from coach import generate, Plan


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(title="Procrastination Breaker AI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        o.strip().rstrip("/")
        for o in os.getenv(
            "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"loc": list(error["loc"]), "msg": error["msg"]}
                for error in exc.errors()
            ]
        },
    )


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Input):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def email_address(cls, v):
        v = v.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", v):
            raise ValueError("Enter a valid email address")
        return v


class Profile(Input):
    name: str = Field(min_length=1, max_length=60)
    timezone: str = Field(default="UTC", max_length=80)
    theme: Literal["light", "dark"] = "light"

    @field_validator("timezone")
    @classmethod
    def valid_zone(cls, v):
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Use a time zone such as Asia/Kolkata")
        return v

    @field_validator("name")
    @classmethod
    def valid_name(cls, v):
        if not v.strip():
            raise ValueError("Enter a name")
        return v.strip()


class Register(Credentials, Profile):
    password: str = Field(min_length=10, max_length=128)


class Task(Input):
    title: str = Field(min_length=1, max_length=180)
    category: str = Field(default="Study", min_length=1, max_length=50)
    priority: Literal["High", "Medium", "Low"] = "Medium"
    deadline: date | None = None

    @field_validator("title", "category")
    @classmethod
    def filled(cls, v):
        if not v.strip():
            raise ValueError("Enter a value")
        return v.strip()


class Status(Input):
    done: bool


class Goal(Input):
    tasks: int = Field(ge=1, le=50)
    minutes: int = Field(ge=1, le=720)


class Message(Input):
    message: str = Field(min_length=1, max_length=3000)


class TimerID(Input):
    id: str = Field(max_length=64)


class Start(Input):
    kind: Literal["focus", "break"]
    minutes: int = Field(ge=1, le=180)
    id: None = None


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password, salt):
    return hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=2**15,
        r=8,
        p=2,
        maxmem=64 * 1024 * 1024,
    ).hex()


def session(db, uid):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.run("DELETE FROM sessions WHERE expires<?", (now,))
    db.run("INSERT INTO sessions VALUES(?,?,?)", (digest(token), uid, now + 7 * 86400))
    return {"token": token}


def current(authorization: str = Header(default="")):
    token = authorization.removeprefix("Bearer ")
    with connect() as db:
        user = db.one(
            "SELECT u.* FROM users u JOIN sessions s ON s.uid=u.id WHERE s.token=? AND s.expires>?",
            (digest(token), int(time.time())),
        )
    if not authorization.startswith("Bearer ") or not user:
        raise HTTPException(401, "Please log in again.")
    return user


def limit(key, maximum, seconds):
    slot = int(time.time()) // seconds
    with connect() as db:
        db.run("DELETE FROM rate_limits WHERE expires<?", (int(time.time()),))
        row = db.one(
            """INSERT INTO rate_limits(bucket,hits,expires) VALUES(?,1,?)
        ON CONFLICT(bucket) DO UPDATE SET hits=rate_limits.hits+1 RETURNING hits""",
            (digest(key + str(slot)), (slot + 1) * seconds),
        )
    if row["hits"] > maximum:
        raise HTTPException(429, "Too many requests. Please try again later.")


@app.get("/api/health")
def health():
    with connect() as db:
        db.one("SELECT 1 AS healthy")
    return {"status": "ok"}


@app.post("/api/register", status_code=201)
def register(v: Register, request: Request):
    limit("register:" + request.client.host, 15, 3600)
    salt = secrets.token_hex(16)
    hashed = password_hash(v.password, salt)
    with connect() as db:
        row = db.one(
            """INSERT INTO users(name,email,timezone,theme,salt,hash) VALUES(?,?,?,?,?,?)
        ON CONFLICT(email) DO NOTHING RETURNING id""",
            (v.name, v.email, v.timezone, v.theme, salt, hashed),
        )
        if not row:
            raise HTTPException(409, "This email is already registered.")
        return session(db, row["id"])


@app.post("/api/login")
def login(v: Credentials, request: Request):
    limit("login:" + request.client.host, 60, 900)
    limit("account:" + v.email, 20, 900)
    with connect() as db:
        u = db.one("SELECT * FROM users WHERE email=?", (v.email,))
    match = password_hash(v.password, u["salt"] if u else "00" * 16)
    if not u or not hmac.compare_digest(match, u["hash"]):
        raise HTTPException(401, "Email or password is incorrect.")
    with connect() as db:
        return session(db, u["id"])


@app.post("/api/logout")
def logout(u=Depends(current), authorization: str = Header()):
    with connect() as db:
        db.run(
            "DELETE FROM sessions WHERE token=?",
            (digest(authorization.removeprefix("Bearer ")),),
        )
    return {"ok": True}


def local_day(u, timestamp=None):
    return (
        datetime.fromtimestamp(
            timestamp if timestamp is not None else time.time(), ZoneInfo(u["timezone"])
        )
        .date()
        .isoformat()
    )


@app.put("/api/profile")
def profile(v: Profile, u=Depends(current)):
    with connect() as db:
        db.run(
            "UPDATE users SET name=?,timezone=?,theme=? WHERE id=?",
            (v.name, v.timezone, v.theme, u["id"]),
        )
    return {"ok": True}


@app.put("/api/goal")
def goal(v: Goal, u=Depends(current)):
    with connect() as db:
        db.run(
            """INSERT INTO daily_goals VALUES(?,?,?,?) ON CONFLICT(uid,day)
        DO UPDATE SET tasks=excluded.tasks,minutes=excluded.minutes""",
            (u["id"], local_day(u), v.tasks, v.minutes),
        )
    return {"ok": True}


def get_goal(db, uid, day):
    return db.one(
        "SELECT tasks,minutes FROM daily_goals WHERE uid=? AND day=?", (uid, day)
    ) or {"tasks": 3, "minutes": 50}


def own_task(db, uid, tid):
    row = db.one("SELECT * FROM tasks WHERE id=? AND uid=?", (tid, uid))
    if not row:
        raise HTTPException(404, "Task not found.")
    return row


def add(db, uid, v):
    return db.one(
        "INSERT INTO tasks(uid,title,category,priority,deadline) VALUES(?,?,?,?,?) RETURNING id",
        (
            uid,
            v.title,
            v.category,
            v.priority,
            v.deadline.isoformat() if v.deadline else None,
        ),
    )


@app.post("/api/tasks", status_code=201)
def create_task(v: Task, u=Depends(current)):
    with connect() as db:
        return add(db, u["id"], v)


@app.post("/api/tasks/import", status_code=201)
def import_tasks(v: Plan, u=Depends(current)):
    with connect() as db:
        for position, step in enumerate(v.steps, 1):
            row = add(
                db,
                u["id"],
                Task(title=step.title, category="AI plan", priority=step.priority),
            )
            db.run(
                "UPDATE tasks SET estimate=?,schedule=?,plan_order=? WHERE id=?",
                (step.minutes, step.schedule, position, row["id"]),
            )
    return {"added": len(v.steps)}


@app.put("/api/tasks/{tid}")
def edit(tid: int, v: Task, u=Depends(current)):
    with connect() as db:
        db.lock(u["id"])
        own_task(db, u["id"], tid)
        db.run(
            "UPDATE tasks SET title=?,category=?,priority=?,deadline=? WHERE id=? AND uid=?",
            (
                v.title,
                v.category,
                v.priority,
                str(v.deadline) if v.deadline else None,
                tid,
                u["id"],
            ),
        )
    return {"ok": True}


def count_task(db, uid, day, change):
    if change == 1:
        db.run(
            """INSERT INTO productivity_statistics(uid,day,done) VALUES(?,?,1)
        ON CONFLICT(uid,day) DO UPDATE SET done=productivity_statistics.done+1""",
            (uid, day),
        )
    else:
        db.run(
            "UPDATE productivity_statistics SET done=done-1 WHERE uid=? AND day=? AND done>0",
            (uid, day),
        )


@app.put("/api/tasks/{tid}/status")
def status(tid: int, v: Status, u=Depends(current)):
    with connect() as db:
        db.lock(u["id"])
        t = own_task(db, u["id"], tid)
        if bool(t["done"]) != v.done:
            day = local_day(u) if v.done else t["finished_day"]
            count_task(db, u["id"], day, 1 if v.done else -1)
            db.run(
                "UPDATE tasks SET done=?,finished_day=? WHERE id=? AND uid=?",
                (int(v.done), day if v.done else None, tid, u["id"]),
            )
    return {"ok": True}


@app.delete("/api/tasks/{tid}")
def delete(tid: int, u=Depends(current)):
    with connect() as db:
        db.lock(u["id"])
        own_task(db, u["id"], tid)
        db.run("DELETE FROM tasks WHERE id=? AND uid=?", (tid, u["id"]))
    return {"ok": True}


def settle(db, u):
    uid = u["id"]
    t = db.one("SELECT * FROM timers WHERE uid=?", (uid,))
    if t and t["ends"] and t["ends"] <= time.time():
        day = local_day(u, t["ends"])
        if t["kind"] == "focus":
            db.run(
                "INSERT INTO focus_sessions(id,uid,day,minutes) VALUES(?,?,?,?)",
                (t["id"], uid, day, t["minutes"]),
            )
            db.run(
                """INSERT INTO productivity_statistics(uid,day,minutes,sessions) VALUES(?,?,?,1)
            ON CONFLICT(uid,day) DO UPDATE SET minutes=productivity_statistics.minutes+excluded.minutes,
            sessions=productivity_statistics.sessions+1""",
                (uid, day, t["minutes"]),
            )
        db.run("DELETE FROM timers WHERE uid=?", (uid,))
        return None
    return t


@app.post("/api/timer/start")
def start(v: Start, u=Depends(current)):
    with connect() as db:
        db.lock(u["id"])
        if settle(db, u):
            raise HTTPException(
                409, "A session is already open. Refresh your workspace."
            )
        db.run(
            "INSERT INTO timers VALUES(?,?,?,?,?,?)",
            (
                u["id"],
                secrets.token_hex(12),
                v.kind,
                v.minutes,
                v.minutes * 60,
                int(time.time()) + 60 * v.minutes,
            ),
        )
    return {"ok": True}


@app.post("/api/timer/{command}")
def timer(command: Literal["pause", "resume", "reset"], v: TimerID, u=Depends(current)):
    with connect() as db:
        db.lock(u["id"])
        t = settle(db, u)
        if t and t["id"] != v.id:
            raise HTTPException(
                409, "A different session is active. Refresh your workspace."
            )
        if t:
            if command == "reset":
                db.run("DELETE FROM timers WHERE uid=?", (u["id"],))
            elif command == "pause" and t["ends"]:
                db.run(
                    "UPDATE timers SET remaining=?,ends=NULL WHERE uid=?",
                    (max(1, t["ends"] - int(time.time())), u["id"]),
                )
            elif command == "resume" and not t["ends"]:
                db.run(
                    "UPDATE timers SET ends=? WHERE uid=?",
                    (int(time.time()) + t["remaining"], u["id"]),
                )
    return {"ok": True}


def analytics(db, u, tasks, today):
    uid = u["id"]
    rows = db.all(
        "SELECT * FROM productivity_statistics WHERE uid=? ORDER BY day DESC", (uid,)
    )
    history = {r["day"]: r for r in rows}
    end = date.fromisoformat(today)
    week = []
    for offset in range(6, -1, -1):
        day = (end - timedelta(days=offset)).isoformat()
        r = history.get(day, {"done": 0, "minutes": 0, "sessions": 0})
        g = get_goal(db, uid, day)
        score = round(
            50 * min(1, r["done"] / g["tasks"])
            + 50 * min(1, r["minutes"] / g["minutes"])
        )
        week.append(
            {
                "day": day,
                "done": r["done"],
                "minutes": r["minutes"],
                "sessions": r["sessions"],
                "score": score,
            }
        )
    active = {d for d, r in history.items() if r["done"] or r["minutes"]}
    cursor = end if today in active else end - timedelta(days=1)
    streak = 0
    while cursor.isoformat() in active:
        streak += 1
        cursor -= timedelta(days=1)
    completed = sum(t["done"] for t in tasks)
    return {
        "week": week,
        "score": week[-1]["score"],
        "minutes": week[-1]["minutes"],
        "streak": streak,
        "total": len(tasks),
        "completed": completed,
        "pending": len(tasks) - completed,
    }


@app.get("/api/workspace")
def workspace(u=Depends(current)):
    today = local_day(u)
    with connect() as db:
        db.lock(u["id"])
        timer = settle(db, u)
        tasks = db.all(
            "SELECT * FROM tasks WHERE uid=? ORDER BY done,CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END,deadline IS NULL,deadline,id DESC",
            (u["id"],),
        )
        stats = analytics(db, u, tasks, today)
        chat = db.all(
            "SELECT id,role,content FROM chat_history WHERE uid=? ORDER BY id DESC LIMIT 100",
            (u["id"],),
        )[::-1]
        g = get_goal(db, u["id"], today)
    phrases = [
        "Start with five minutes.",
        "Give one task your full attention.",
        "Choose the smallest useful step.",
        "Make a little space to begin.",
    ]
    motivation = phrases[date.fromisoformat(today).toordinal() % len(phrases)]
    if stats["score"] == 100:
        motivation = "You reached both daily goals. Take a breather."
    elif stats["minutes"]:
        motivation = f"You’ve made room for {stats['minutes']} minutes of focus today."
    return {
        "user": {k: u[k] for k in ("name", "email", "theme", "timezone")},
        "tasks": tasks,
        "today": today,
        "timer": timer,
        "goal": g,
        "stats": stats,
        "chat": chat,
        "motivation": motivation,
    }


def coaching(v, u, structured):
    if not v.message.strip():
        raise HTTPException(422, "Enter a message.")
    uid = u["id"]
    limit("coach:" + str(uid), 30, 3600)
    with connect() as db:
        tasks = db.all(
            "SELECT title,deadline,priority FROM tasks WHERE uid=? AND done=0 ORDER BY id DESC LIMIT 12",
            (uid,),
        )
        history = db.all(
            "SELECT role,content FROM chat_history WHERE uid=? ORDER BY id DESC LIMIT 12",
            (uid,),
        )[::-1]
        today = local_day(u)
        context = {
            "date": today,
            "timezone": u["timezone"],
            "goal": get_goal(db, uid, today),
            "pending_tasks": tasks,
        }
    reply = generate(v.message, context, history, structured)
    if structured:
        return reply
    with connect() as db:
        db.lock(uid)
        for role, msg in [("user", v.message), ("model", reply)]:
            db.run(
                "INSERT INTO chat_history(uid,role,content) VALUES(?,?,?)",
                (uid, role, msg),
            )
    return {"reply": reply}


@app.post("/api/chat")
def chat(v: Message, u=Depends(current)):
    return coaching(v, u, False)


@app.post("/api/breakdown")
def breakdown(v: Message, u=Depends(current)):
    return coaching(v, u, True)
