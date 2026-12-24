"""REST API for the Product Observatory React app.

Dev:  uvicorn observatory.api:app --reload --port 8001   (React dev server proxies /api here)
Prod: build the frontend (npm run build); this app then serves it at /
Needs a migrated, seeded database first: python -m observatory.db init
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from . import analytics, ask, db, evaluation, segments
from .models import AskRequest, AskResponse, Overview, ProductReport, Segmentation
from .stats import SPREAD_FLOOR, Z

log = logging.getLogger("observatory.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        if not db.is_ready():
            log.error("Database is not set up. Run: python -m observatory.db init")
    except SQLAlchemyError as e:
        log.error("Can't connect to the database: %s", e)
    yield
    db.get_engine().dispose()


app = FastAPI(title="Product Observatory API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("OBSERVATORY_CORS", "http://localhost:5174").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(SQLAlchemyError)
async def _db_error(_: Request, e: SQLAlchemyError):
    log.exception("Database error")
    return JSONResponse(status_code=503, content={
        "detail": "The database is unavailable or not set up. Run: python -m observatory.db init"})


class AskBody(AskRequest):
    offline: bool = False


