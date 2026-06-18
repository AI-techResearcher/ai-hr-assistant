"""FastAPI application entrypoint for the Autonomous HR Assistant."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import settings
from app.database import Base, engine
from app.routers import (
    admin_router,
    auth_router,
    chat_router,
    employees_router,
    finance_router,
    leave_router,
    payroll_router,
)

logger = logging.getLogger("hr_assistant")
logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables and seed demo data (idempotent) on startup.
    try:
        Base.metadata.create_all(bind=engine)
        from app.seed.seed_data import run_seed

        run_seed()
    except Exception as exc:  # don't crash the API if seeding hiccups
        logger.warning("Startup seeding skipped/failed: %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    description=(
        "An on-premise, agentic HR assistant: leave, payroll, policy and "
        "employee finance — automated to save employees and HR time."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (
    auth_router.router,
    employees_router.router,
    leave_router.router,
    payroll_router.router,
    finance_router.router,
    chat_router.router,
    admin_router.router,
):
    app.include_router(r)


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": __version__,
        "llm_provider": settings.llm_provider,
    }
