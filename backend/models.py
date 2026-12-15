from typing import Annotated, Literal
from urllib.parse import urlsplit
from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
Korean = Annotated[Text, Field(pattern="[가-힣]")]


class Settings(BaseModel):
    url: str = "https://api.openai.com/v1"
    model: Text = "gpt-4o-mini"
    goal: Text = "提高韩文识别速度、拼写和日常表达"
    level: Text = "初级"
    words: int = Field(default=20, ge=1, le=40)
    grammar: int = Field(default=2, ge=1, le=10)
    sentences: int = Field(default=5, ge=1, le=30)
    planning: Literal["ai", "local", "fixed"] = "ai"
    automatic: bool = False
    call_limit: int = Field(default=10, ge=0, le=100)
    minutes: int = Field(default=50, ge=5, le=180)

    @field_validator("url")
    @classmethod
    def endpoint(cls, v):
        v = v.strip().rstrip("/")
        u = urlsplit(v)
        if (
            (
                u.scheme != "https"
                and not (
                    u.scheme == "http"
                    and u.hostname in ("localhost", "127.0.0.1", "::1")
                )
            )
            or not u.hostname
            or u.username is not None
            or u.query
            or u.fragment
        ):
            raise ValueError("请使用不含凭据和参数的服务地址")
        return v


class Update(Settings):
    key: str = Field(default="", max_length=4096)
    clear: bool = False


class Example(BaseModel):
    ko: Text
    zh: Text


class Word(Example):
    pos: Text
    level: Text
    hanja: str = ""
    note: Text
    pairs: list[Text] = Field(min_length=1)
    example: Example


class Quiz(BaseModel):
    question: Text
    options: list[Text] = Field(min_length=2, max_length=6)
    answer: int = Field(ge=0)
    why: Text

    @model_validator(mode="after")
    def valid(self):
        if self.answer >= len(self.options) or len(set(self.options)) != len(
            self.options
        ):
            raise ValueError("选项错误")
        return self


class Grammar(BaseModel):
    name: Text
    meaning: Text
    rule: Text
    scene: Text
    detail: Text
    change: Text
    error: Text
    compare: Text
    examples: list[Example] = Field(min_length=3)
    quiz: Quiz


class Line(Example):
    chunks: Text
    analysis: Text
    glossary: dict[Text, Text] = Field(min_length=1)


class Reading(BaseModel):
    title: Text
    lines: list[Line] = Field(min_length=1)
    quiz: list[Quiz] = Field(min_length=1)


class Course(BaseModel):
    topic: Text
    words: list[Word] = Field(min_length=1, max_length=40)
    grammar: list[Grammar] = Field(min_length=1, max_length=10)
    reading: Reading

    @model_validator(mode="after")
    def distinct(self):
        for items in [[w.ko for w in self.words], [g.name for g in self.grammar]]:
            if len(set(items)) != len(items):
                raise ValueError("课程内有重复项")
        return self


class Generate(BaseModel):
    module: Literal["all", "words", "grammar", "reading"] = "all"
    topic: str = Field(default="", max_length=80)
    version: int = 0


class Action(BaseModel):
    version: int
    kind: Literal[
        "dictation",
        "sentence",
        "words",
        "grammar",
        "reading",
        "time",
        "favorite",
        "mistake",
    ]
    item: int = Field(ge=0, default=0)
    typed: str = Field(default="", max_length=2000)
    rating: int = Field(ge=0, le=4, default=0)
    answers: list[int] = Field(default_factory=list, max_length=100)
    seconds: int = Field(default=0, ge=0, le=60)


class ListeningAnswer(BaseModel):
    day: str
    version: int
    section: Literal["words", "grammar", "reading"]
    item: int = Field(ge=0)
    choice: Text
