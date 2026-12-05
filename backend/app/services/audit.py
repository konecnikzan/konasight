"""Audit events. Written in the same transaction as the change they describe."""

import uuid
from enum import StrEnum
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


class AuditAction(StrEnum):
    ORG_CREATED = "organization.created"
    ORG_UPDATED = "organization.updated"
    MEMBER_INVITED = "member.invited"
    MEMBER_JOINED = "member.joined"
    MEMBER_ROLE_CHANGED = "member.role_changed"
    MEMBER_DEPARTMENT_CHANGED = "member.department_changed"
    MEMBER_REMOVED = "member.removed"
    INVITATION_REVOKED = "invitation.revoked"
    DEPARTMENT_CREATED = "department.created"
    DEPARTMENT_RENAMED = "department.renamed"
    DEPARTMENT_DELETED = "department.deleted"
    AI_TOOL_CREATED = "ai_tool.created"
    AI_TOOL_UPDATED = "ai_tool.updated"
    AI_TOOL_APPROVAL_CHANGED = "ai_tool.approval_status_changed"
    AI_TOOL_ARCHIVED = "ai_tool.archived"
    AI_TOOL_RESTORED = "ai_tool.restored"
    AI_TOOL_ALIAS_ADDED = "ai_tool.alias_added"
    AI_TOOL_ALIAS_REMOVED = "ai_tool.alias_removed"
    INTEGRATION_CONNECTED = "integration.connected"
    INTEGRATION_DISCONNECTED = "integration.disconnected"
    DISCOVERED_APP_LINKED = "discovered_app.linked"
    DISCOVERED_APP_IGNORED = "discovered_app.ignored"
    DISCOVERED_APP_REOPENED = "discovered_app.reopened"


def record(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
    action: AuditAction,
    target_type: str | None = None,
    target_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action.value,
            target_type=target_type,
            target_id=target_id,
            metadata_=metadata or {},
        )
    )
