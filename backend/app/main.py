from contextlib import asynccontextmanager
import os
from threading import Lock
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from . import provider, speech
from .db import (
    ROOT,
    Base,
    Conversation,
    Settings,
    connect,
    lock_workshop,
    seed,
    snapshot,
)
from .engine import answer, turn
from .replies import localize


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    session_id: UUID
    request_id: UUID
    text: str = Field(min_length=1, max_length=800)
    token: UUID | None = None
    locale: Literal["en-IN", "hi-IN", "mr-IN"] = "en-IN"


class Workshop(BaseModel):
    name: str = Field(min_length=1, max_length=80, pattern=r".*\S.*")


def make_app(url=None):
    factory = connect(url)
    initialized = False
    init_lock = Lock()

    def initialize():
        nonlocal initialized
        with init_lock:
            if initialized:
                return
            with factory.begin() as db:
                lock_workshop(db)
                Base.metadata.create_all(db.connection())
                seed(db)
            initialized = True

    @asynccontextmanager
    async def lifespan(_):
        initialize()
        yield
        speech.close_worker()
        factory.kw["bind"].dispose()

    api = FastAPI(
        title="KarigarAI", lifespan=lifespan, dependencies=[Depends(initialize)]
    )
    origins = [
        origin.strip().rstrip("/")
        for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
        if origin.strip()
    ]
    if origins:
        api.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST", "PATCH"],
            allow_headers=["Content-Type"],
        )

    @api.get("/api/health")
    def health():
        with factory() as db:
            db.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "mode": "AI enhanced" if provider.enabled() else "Keyless",
            "transcription": "browser-whisper"
            if os.getenv("VERCEL")
            else "local-whisper-base",
        }

    @api.post("/api/transcribe")
    async def transcribe(
        request: Request, locale: Literal["en-IN", "hi-IN", "mr-IN"] = "en-IN"
    ):
        if os.getenv("VERCEL"):
            raise HTTPException(404, "Hosted audio is transcribed in your browser.")
        if request.headers.get("content-type", "").split(";")[0] != "audio/wav":
            raise HTTPException(415, "Please record a WAV clip.")
        audio = bytearray()
        async for chunk in request.stream():
            if len(audio) + len(chunk) > 2_000_000:
                raise HTTPException(
                    413, "Recording is too long. Try a shorter command."
                )
            audio.extend(chunk)
        if len(audio) <= 44 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
            raise HTTPException(422, "No recording received. Please try again.")
        try:
            transcript = await run_in_threadpool(speech.transcribe, audio, locale)
        except speech.SpeechUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        if not transcript or len(transcript) > 800:
            raise HTTPException(422, "Please repeat a short, clear workshop command.")
        return {"text": transcript}

    @api.get("/api/workshop")
    def workshop():
        with factory() as db:
            return snapshot(db)

    @api.patch("/api/settings")
    def settings(body: Workshop):
        with factory.begin() as db:
            db.get(Settings, 1).name = body.name.strip()
        return {"saved": True}

    @api.get("/api/session/{sid}")
    def session(sid: UUID):
        with factory() as db:
            c = db.get(Conversation, str(sid))
            return {
                "history": c.history if c else [],
                "pending": c.pending if c else None,
            }

    @api.post("/api/command")
    def command(body: Command):
        with factory.begin() as db:
            lock_workshop(db)
            c = db.get(Conversation, str(body.session_id))
            if not c:
                c = Conversation(id=str(body.session_id), history=[])
                db.add(c)
            if c.last_request == str(body.request_id):
                return c.last_response
            previous = c.pending
            try:
                with db.begin_nested():
                    result = turn(
                        db, c, body.text, str(body.token) if body.token else None
                    )
            except ValueError as exc:
                result = answer(
                    "UNKNOWN", str(exc), c.pending["data"] if c.pending else None
                )
            localize(result, previous, body.locale)
            c.intent = result["intent"]
            result["pending"] = c.pending
            c.history = (
                c.history + [{"user": body.text, "assistant": result["message"]}]
            )[-40:]
            c.last_request, c.last_response = str(body.request_id), result
        return result

    dist = ROOT / "frontend/dist"
    if not os.getenv("VERCEL") and dist.is_dir():
        api.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return api


app = make_app()
