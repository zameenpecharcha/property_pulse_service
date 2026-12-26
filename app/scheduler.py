"""In-process scheduler. Fetching never happens on a user feed request."""
from __future__ import annotations

import asyncio
import logging

from app.db import get_engine
from app.repository import PulseRepository
from app.services.ingestion import IngestionService
from app.settings import load_settings

logger = logging.getLogger("zpc.property_pulse")


def run_sync_once() -> None:
    settings = load_settings()
    engine = get_engine(settings)
    service = IngestionService(PulseRepository(engine), settings)
    result = service.sync_due_sources()
    logger.info("property pulse sync ran=%s pending=%s", result.get("ran"), result.get("pending_publication"))


async def scheduler_loop() -> None:
    while True:
        settings = load_settings()
        if settings.scheduler_enabled:
            try:
                await asyncio.to_thread(run_sync_once)
            except Exception:
                logger.exception("property pulse scheduler failed")
        await asyncio.sleep(settings.scheduler_tick_seconds)
