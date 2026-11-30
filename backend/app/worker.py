from __future__ import annotations

import os
from celery import Celery
from app.config import settings

celery_app = Celery(
    "voxlead",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="app.worker.health_check")
def worker_health_check() -> str:
    return "celery worker is healthy"
