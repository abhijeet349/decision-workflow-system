"""FastAPI Application Entrypoint.

Configures the FastAPI application, registers middleware,
mounts API routes, and sets up startup/shutdown hooks.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware import RequestIdMiddleware
from app.api.routes import router
from app.core.config import settings
from app.core.logging_config import setup_logging
from app.workflows.loader import config_loader


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    # ── Startup ───────────────────────────────────────────────────────
    setup_logging()
    config_loader.load()
    yield
    # ── Shutdown ──────────────────────────────────────────────────────
    pass


app = FastAPI(
    title=settings.app_name,
    description=(
        "A configurable workflow decision platform that evaluates rules, "
        "executes multi-stage workflows, and produces explainable decisions. "
        "Supports configurable workflows via YAML, idempotency, retry logic, "
        "and comprehensive audit trails."
    ),
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── Middleware ─────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestIdMiddleware)

# ── Routes ─────────────────────────────────────────────────────────────────

app.include_router(router, tags=["Workflow"])
