import os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from sqlalchemy import create_engine, String, JSON, ForeignKey, UniqueConstraint, event
from sqlalchemy.orm import DeclarativeBase, mapped_column, Mapped, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
path = Path(os.getenv("STUDY_DB", ROOT / "data" / "study.sqlite")).resolve()
path.parent.mkdir(exist_ok=True, parents=True)
engine = create_engine(
    "sqlite:///" + path.as_posix(),
    connect_args={"timeout": 15, "check_same_thread": False},
)
Session = sessionmaker(engine, expire_on_commit=False)


def today():
    return (
        datetime.now(ZoneInfo(os.getenv("STUDY_TZ", "Asia/Shanghai")))
        .date()
        .isoformat()
    )


@event.listens_for(engine, "connect")
def foreign_keys(conn, _):
    conn.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


class Profile(Base):
    __tablename__ = "language_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    language_id: Mapped[str]
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    secret: Mapped[str] = mapped_column(default="")
    speech: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (UniqueConstraint("user_id", "language_id"),)


class Lesson(Base):
    __tablename__ = "daily_lessons"
    id: Mapped[int] = mapped_column(primary_key=True)
    profile: Mapped[int] = mapped_column(ForeignKey("language_profiles.id"))
    day: Mapped[str]
    source: Mapped[str]
    body: Mapped[dict] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(default=1)
    seconds: Mapped[int] = mapped_column(default=0)
    __table_args__ = (UniqueConstraint("profile", "day"),)
    __mapper_args__ = {"version_id_col": version, "version_id_generator": False}


class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson: Mapped[int] = mapped_column(ForeignKey("daily_lessons.id"), index=True)
    day: Mapped[str] = mapped_column(default=today)
    kind: Mapped[str]
    item: Mapped[int]
    value: Mapped[dict] = mapped_column(JSON)
    version: Mapped[int]


class AIRequest(Base):
    __tablename__ = "ai_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[str]
    slot: Mapped[int]
    profile: Mapped[int]
    purpose: Mapped[str]
    auto_key: Mapped[str | None] = mapped_column(unique=True)
    tokens: Mapped[int | None]
    __table_args__ = (UniqueConstraint("day", "slot"),)


class Explanation(Base):
    __tablename__ = "ai_notes"
    profile: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(primary_key=True)
    answer: Mapped[str]


class Daily(Base):
    __tablename__ = "daily_practice"
    id: Mapped[int] = mapped_column(primary_key=True)
    profile: Mapped[int] = mapped_column(ForeignKey("language_profiles.id"))
    day: Mapped[str]
    data: Mapped[dict] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}
    __table_args__ = (UniqueConstraint("profile", "day"),)


class Flashcard(Base):
    __tablename__ = "flashcards"
    id: Mapped[int] = mapped_column(primary_key=True)
    profile: Mapped[int] = mapped_column(ForeignKey("language_profiles.id"))
    token: Mapped[str]
    content: Mapped[dict] = mapped_column(JSON, default=dict)
    review: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (UniqueConstraint("profile", "token"),)


class Preference(Base):
    __tablename__ = "preferences"
    id: Mapped[int] = mapped_column(primary_key=True)
    track: Mapped[str] = mapped_column(default="ko")


def migrate():
    from .tracks import TRACKS

    with engine.begin() as conn:
        version = conn.exec_driver_sql("PRAGMA user_version").scalar()
        if version > 3:
            raise RuntimeError("数据库版本高于程序版本")
        if version in (1, 2):
            import sqlite3
            from contextlib import closing
            from tempfile import NamedTemporaryFile

            folder = path.parent / "backups"
            folder.mkdir(exist_ok=True)
            with NamedTemporaryFile(
                dir=folder,
                prefix=path.stem + "-before-v3-",
                suffix=".sqlite",
                delete=False,
            ) as backup:
                destination = backup.name
            with closing(sqlite3.connect(destination)) as target:
                conn.connection.driver_connection.backup(target)
        Base.metadata.create_all(conn)
        if version == 1:
            conn.exec_driver_sql(
                "ALTER TABLE language_profiles ADD COLUMN speech JSON NOT NULL DEFAULT '{}'"
            )
        conn.exec_driver_sql("PRAGMA user_version=3")
        if not conn.exec_driver_sql(
            "SELECT id FROM language_profiles WHERE id=1"
        ).first():
            conn.execute(
                Profile.__table__.insert().values(id=1, user_id=1, language_id="ko")
            )

        for code in TRACKS:
            conn.execute(
                Profile.__table__.insert()
                .prefix_with("OR IGNORE")
                .values(user_id=1, language_id=code)
            )
        conn.execute(
            Preference.__table__.insert()
            .prefix_with("OR IGNORE")
            .values(id=1, track="ko")
        )


if __name__ == "__main__":
    migrate()
