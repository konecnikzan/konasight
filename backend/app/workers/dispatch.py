"""Enqueueing jobs. Kept separate from the Celery app so the API imports stay light
and tests can replace the dispatcher."""

import uuid


def enqueue_sync(organization_id: uuid.UUID, run_id: uuid.UUID) -> None:
    from app.workers.tasks import sync_integration

    sync_integration.apply_async(args=[str(organization_id), str(run_id)])
