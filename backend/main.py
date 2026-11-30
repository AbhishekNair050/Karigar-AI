"""Vercel FastAPI service for all /api routes."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException


@asynccontextmanager
async def lifespan(service):
    if workshop is None:
        yield
    else:
        async with workshop.router.lifespan_context(workshop):
            yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
if os.getenv("VERCEL") and not (os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")):
    workshop = None

    @app.api_route("/{path:path}", methods=["GET", "POST", "PATCH"])
    def database_required(path: str):
        raise HTTPException(503, "Connect Postgres, set DATABASE_URL, and redeploy this project.")
else:
    from app.main import app as workshop

    app.mount("/", workshop)

__all__ = ["app"]
