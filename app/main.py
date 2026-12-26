"""ZPC Property Pulse — standalone FastAPI REST service."""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.api.public import router as public_router
from app.db import get_engine, migrate
from app.deps import settings
from app.scheduler import scheduler_loop
from app.seed import seed_all

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("zpc.property_pulse")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    import asyncio

    cfg = settings()
    engine = get_engine(cfg)
    if cfg.auto_migrate:
        migrate(engine, cfg)
        seed_all(engine)
        logger.info("property pulse schema ready")
    task = None
    if cfg.scheduler_enabled and cfg.store != "sqlite":
        task = asyncio.create_task(scheduler_loop())
    yield
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="ZPC Property Pulse",
    version="1.0.0",
    description="Automated Hyderabad and Telangana real-estate news aggregation with source attribution.",
    lifespan=lifespan,
)

app.include_router(public_router)

origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "healthy", "service": "property_pulse_service"}


@app.get("/")
def root():
    return {
        "service": "ZPC Property Pulse",
        "docs": "/docs",
        "feed": "/api/v1/property-pulse",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8096"))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=False)
