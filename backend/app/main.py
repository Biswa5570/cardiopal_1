from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routers import agents, audit, events, health, patients, reports, review, workflow, ws
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.security import rate_limiter
from app.database.session import SessionLocal, init_db
from app.services.ws_manager import ws_manager
from scripts.seed_db import seed_database

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    ws_manager.set_loop(asyncio.get_running_loop())
    init_db()
    with SessionLocal() as db:
        seed_info = seed_database(db, run_sample_workflows=True)
        logger.info("CardioPal startup DB check complete", extra={"extra_data": seed_info})
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="CardioPal API",
        description=(
            "AI-Powered Multi-Agent Cardiac Event Intelligence & Clinical Workflow Orchestration Platform "
            "(Simulation & Research Prototype Only - Not a Certified Medical Device)."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    cors_wildcard = settings.CORS_ORIGINS.strip() == "*"
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[] if cors_wildcard else settings.cors_origins_list,
        allow_origin_regex=".*" if cors_wildcard else None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        if not rate_limiter.check(client_ip):
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Slow down requests."})
        return await call_next(request)

    app.include_router(health.router)
    app.include_router(patients.router)
    app.include_router(events.router)
    app.include_router(agents.router)
    app.include_router(reports.router)
    app.include_router(review.router)
    app.include_router(workflow.router)
    app.include_router(audit.router)
    app.include_router(ws.router)

    return app


app = create_app()
