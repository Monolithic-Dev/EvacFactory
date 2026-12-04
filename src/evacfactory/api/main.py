"""FastAPI application factory for EvacFactory HTTP API & static demo (docs/api-spec.md)."""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from evacfactory.api.deps import (
    BuildStore,
    RateLimiter,
    cleanup_old_sessions,
    get_settings,
)
from evacfactory.api.errors import install_handlers
from evacfactory.api.models import HealthResponse
from evacfactory.api.routes import card, edits, items, models, results, scenes
from evacfactory.core.io import ensure_dir
from evacfactory.core.version import SCHEMA_VERSION, git_short_hash
from evacfactory.harness.replay import ReplayStore


def create_app(
    build_dir: Path | None = None,
    mode: Literal["live", "replay"] | None = None,
    runs_dir: Path | None = None,
    web_dist: Path | None = None,
    reports_dir: Path | None = None,
) -> FastAPI:
    """Create and configure the EvacFactory FastAPI application."""
    settings = get_settings()
    resolved_mode: Literal["live", "replay"] = mode or settings.mode
    resolved_build = (build_dir or Path("data/samples")).resolve()
    resolved_runs = (runs_dir or Path("data/runs")).resolve()
    resolved_web = (web_dist or Path("web/dist")).resolve()

    cleanup_old_sessions(settings.data_dir / "demo_sessions", max_age_hours=6.0)

    app = FastAPI(
        title="EvacFactory API",
        version=f"{SCHEMA_VERSION}.0",
        docs_url="/api/docs",
        openapi_url="/openapi.json",
    )

    app.state.mode = resolved_mode
    app.state.reports_dir = reports_dir.resolve() if reports_dir is not None else None
    app.state.store = BuildStore(resolved_build, data_dir=settings.data_dir)
    replay_store = ReplayStore(resolved_runs if resolved_runs.is_dir() else None)
    build_runs = resolved_build / "runs"
    if build_runs.is_dir():
        replay_store.load_dir(build_runs)
    app.state.replay_store = replay_store
    app.state.rate_limiter = RateLimiter(max_calls=10, window_s=60.0)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    log_dir = ensure_dir(settings.data_dir / "logs")
    api_log = log_dir / "api.jsonl"

    @app.middleware("http")
    async def _log_requests(request: Request, call_next) -> Response:
        req_id = uuid.uuid4().hex[:12]
        t0 = time.perf_counter()
        response = await call_next(request)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        entry = {
            "id": req_id,
            "method": request.method,
            "route": request.url.path,
            "status": response.status_code,
            "latency_ms": latency_ms,
        }
        try:
            with api_log.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry) + "\n")
        except OSError:
            pass
        return response

    install_handlers(app)

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
    async def health_v1() -> HealthResponse:
        return HealthResponse(
            status="ok",
            mode=app.state.mode,
            version=f"{SCHEMA_VERSION}.0",
            commit=git_short_hash(),
        )

    @app.get("/health", response_model=HealthResponse, tags=["health"])
    async def health_root() -> HealthResponse:
        return HealthResponse(
            status="ok",
            mode=app.state.mode,
            version=f"{SCHEMA_VERSION}.0",
            commit=git_short_hash(),
        )

    app.include_router(scenes.router, prefix="/api/v1")
    app.include_router(items.router, prefix="/api/v1")
    app.include_router(edits.router, prefix="/api/v1")
    app.include_router(models.router, prefix="/api/v1")
    app.include_router(results.router, prefix="/api/v1")
    app.include_router(card.router, prefix="/api/v1")

    if resolved_web.is_dir():
        app.mount("/", StaticFiles(directory=str(resolved_web), html=True), name="web")

    return app
