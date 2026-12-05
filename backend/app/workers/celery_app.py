"""Celery application.

Run locally with ``make dev-worker`` (worker with an embedded beat scheduler).
Job state lives in Postgres (``integration_sync_runs``), so no result backend is
configured. Tasks are idempotent: a redelivered task finds its run already handled.
"""

from celery import Celery

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

celery_app = Celery("konasight", broker=settings.redis_url, include=["app.workers.tasks"])
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_ignore_result=True,
    # At-least-once delivery: acknowledge after the task finishes.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "schedule-integration-syncs": {
            "task": "konasight.schedule_integration_syncs",
            "schedule": 15 * 60.0,
        },
    },
)
