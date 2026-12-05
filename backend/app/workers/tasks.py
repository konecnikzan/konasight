"""Background tasks. Thin wrappers: the logic lives in ``app.services``."""

import uuid

from celery import Task

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.services import discovery_sync, integrations
from app.workers.celery_app import celery_app


@celery_app.task(name="konasight.sync_integration", bind=True, max_retries=None)
def sync_integration(self: Task, organization_id: str, run_id: str) -> None:
    outcome = discovery_sync.run_sync(
        uuid.UUID(organization_id), uuid.UUID(run_id), make_client=integrations.make_client
    )
    if outcome.retry_in is not None:
        # The run is queued again; attempts are counted on the run itself.
        raise self.retry(countdown=outcome.retry_in)


@celery_app.task(name="konasight.schedule_integration_syncs")
def schedule_integration_syncs() -> int:
    db = get_session_factory()()
    try:
        return integrations.schedule_due_syncs(db, get_settings())
    finally:
        db.close()
