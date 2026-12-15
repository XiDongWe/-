from hashlib import sha256
from pathlib import Path
import tempfile
import os
import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from .models import Settings, Text
from .protection import seal, unseal
from .db import Session, Profile, path

router = APIRouter(prefix="/api")


class SpeechConfig(BaseModel):
    url: str = "https://api.openai.com/v1"
    model: Text = "tts-1"
    voice: Text = "alloy"
    key: str = Field(default="", max_length=4096)
    clear: bool = False

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        return Settings.endpoint(value)


def public(config):
    return dict(
        **config.model_dump(exclude={"key", "clear"}), configured=bool(config.key)
    )


@router.get("/speech")
def read():
    with Session() as s:
        return public(SpeechConfig(**s.get(Profile, 1).speech))


@router.put("/speech")
def save(config: SpeechConfig):
    with Session() as s:
        p = s.get(Profile, 1)
        prev = SpeechConfig(**p.speech)
        prev.key = unseal(prev.key)
        config.key = (
            ""
            if config.clear
            else config.key.strip() or (prev.key if config.url == prev.url else "")
        )
        p.speech = {**config.model_dump(exclude={"clear"}), "key": seal(config.key)}
        s.commit()
        return public(config)


class Clip(BaseModel):
    text: Text
    remote: bool = False
    male: bool = False


@router.post("/sound")
def sound(data: Clip):
    if not data.remote:
        folder = Path(__file__).parent / "audio"
        if data.male:
            folder = folder / "male"
        file = folder / (sha256(data.text.encode()).hexdigest() + ".mp3")
        if not file.is_file():
            raise HTTPException(404, "当前文本没有内置音频。")
    else:
        with Session() as s:
            config = SpeechConfig(**s.get(Profile, 1).speech)
        if not config.key:
            raise HTTPException(409, "请在设置中配置 TTS 服务。")
        folder = path.parent / "cache"
        folder.mkdir(exist_ok=True)
        key = "\n".join([config.url, config.model, config.voice, data.text])
        file = folder / (sha256(key.encode()).hexdigest() + ".mp3")
        if not file.exists():
            try:
                r = httpx.post(
                    config.url + "/audio/speech",
                    headers={"Authorization": "Bearer " + unseal(config.key)},
                    json={
                        "model": config.model,
                        "voice": config.voice,
                        "input": data.text,
                        "response_format": "mp3",
                    },
                    timeout=50,
                )
                r.raise_for_status()
                if not r.content.startswith((b"ID3", b"\xff")):
                    raise HTTPException(502, "语音服务未返回 MP3。")
                with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
                    f.write(r.content)
                os.replace(f.name, file)
            except (httpx.HTTPError, httpx.InvalidURL):
                raise HTTPException(502, "语音合成失败，请检查 TTS 配置。")
    return FileResponse(file, media_type="audio/mpeg")
