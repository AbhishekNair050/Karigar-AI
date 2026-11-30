"""Vercel Python function for all /api routes."""

import os

if os.getenv("VERCEL") and not (os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")):
    from fastapi import FastAPI, HTTPException

    app = FastAPI()

    @app.api_route("/{path:path}", methods=["GET", "POST", "PATCH"])
    def database_required(path: str):
        raise HTTPException(503, "Connect Postgres, set DATABASE_URL, and redeploy this project.")
else:
    from backend.app.main import app

__all__ = ["app"]
