"""Matching of candidate tools against an organization's inventory.

Shared by manual entry now and by discovery integrations later. It only *finds*
candidates; it never merges. Exact matches (same normalized name or domain key)
are conflicts; similar names are for a human to review.
"""

import uuid
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from app.models import AiTool, AiToolAlias
from app.models.enums import AliasKind
from app.services.normalization import name_key, names_similar, vendor_key


class MatchReason(StrEnum):
    NAME = "name"  # exact normalized name or name alias
    DOMAIN = "domain"  # exact domain alias
    SIMILAR_NAME = "similar_name"


@dataclass(frozen=True)
class MatchCandidate:
    tool: AiTool
    reason: MatchReason

    @property
    def exact(self) -> bool:
        return self.reason is not MatchReason.SIMILAR_NAME


MAX_CANDIDATES = 5


def find_matches(
    db: Session,
    organization_id: uuid.UUID,
    *,
    name: str,
    domains: list[str],
    other_names: list[str] | None = None,
    vendor: str | None = None,
    exclude_tool_id: uuid.UUID | None = None,
) -> list[MatchCandidate]:
    """Existing tools that may be the same as the candidate, exact matches first.

    ``name`` is the primary name (also compared for similarity); ``other_names`` are
    further names the candidate will claim, such as catalog aliases.
    """
    key = name_key(name)
    name_keys = {key, *(name_key(n) for n in other_names or [])} - {""}
    alias_filter = [(AiToolAlias.kind == AliasKind.NAME.value) & AiToolAlias.value.in_(name_keys)]
    if domains:
        alias_filter.append(
            (AiToolAlias.kind == AliasKind.DOMAIN.value) & AiToolAlias.value.in_(domains)
        )
    rows = db.execute(
        select(AiToolAlias.kind, AiTool)
        .join(AiTool, AiTool.id == AiToolAlias.ai_tool_id)
        .where(AiToolAlias.organization_id == organization_id, or_(*alias_filter))
        # A tool matching on both name and domain is reported as a name match.
        .order_by(case((AiToolAlias.kind == AliasKind.NAME.value, 0), else_=1))
    ).all()

    found: dict[uuid.UUID, MatchCandidate] = {}
    for kind, tool in rows:
        if tool.id == exclude_tool_id or tool.id in found:
            continue
        reason = MatchReason.NAME if kind == AliasKind.NAME.value else MatchReason.DOMAIN
        found[tool.id] = MatchCandidate(tool, reason)

    candidate_vendor = vendor_key(vendor) if vendor else None
    others = db.scalars(select(AiTool).where(AiTool.organization_id == organization_id)).all()
    for tool in others:
        if tool.id == exclude_tool_id or tool.id in found:
            continue
        same_vendor = bool(candidate_vendor) and vendor_key(tool.vendor or "") == candidate_vendor
        if names_similar(key, tool.normalized_name) or (
            same_vendor and _shares_prefix(key, tool.normalized_name)
        ):
            found[tool.id] = MatchCandidate(tool, MatchReason.SIMILAR_NAME)

    ordered = sorted(found.values(), key=lambda m: (not m.exact, m.tool.name.lower()))
    return ordered[:MAX_CANDIDATES]


def _shares_prefix(a: str, b: str, length: int = 4) -> bool:
    return len(a) >= length and len(b) >= length and a[:length] == b[:length]
