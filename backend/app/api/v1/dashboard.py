from fastapi import APIRouter

from app.api.v1.ai_tools import InventoryReader, list_item
from app.models.enums import AiToolCategory, ApprovalStatus
from app.schemas.ai_tool import InventorySummary
from app.security.deps import DbSession
from app.services import inventory

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def get_summary(db: DbSession, ctx: InventoryReader) -> InventorySummary:
    s = inventory.summary(db, ctx)
    return InventorySummary(
        total=s.total,
        by_approval_status={ApprovalStatus(k): v for k, v in s.by_approval_status.items()},
        by_category={AiToolCategory(k): v for k, v in s.by_category.items()},
        added_last_30_days=s.added_last_30_days,
        recent=[list_item(r) for r in s.recent],
    )
