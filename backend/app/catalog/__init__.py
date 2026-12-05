"""Curated catalog of well-known AI tools.

Used to prefill manual entries and to recognise tools by name or domain. It holds
identifying facts only (name, vendor, category, domains); it makes no claims about
a provider's data handling or security. Domains are listed only where the domain
identifies the AI product itself (``github.com`` would not identify GitHub Copilot).
"""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AiToolCategory, AiToolType
from app.services.normalization import name_key, normalize_domain, parent_domains

CATALOG_VERSION = "2026-12-05"


class CatalogEntry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(pattern=r"^[a-z0-9-]+$")
    name: str
    vendor: str
    category: AiToolCategory
    tool_type: AiToolType
    website: str
    domains: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()


class Catalog:
    def __init__(self, entries: list[CatalogEntry]) -> None:
        self.entries = sorted(entries, key=lambda e: e.name.lower())
        self._by_key = {e.key: e for e in entries}
        self._by_name: dict[str, CatalogEntry] = {}
        self._by_domain: dict[str, CatalogEntry] = {}
        for entry in entries:
            for name in (entry.name, *entry.aliases):
                self._index(self._by_name, name_key(name), entry)
            for domain in entry.domains:
                normalized = normalize_domain(domain)
                if normalized != domain:
                    raise ValueError(f"catalog domain not normalized: {domain}")
                self._index(self._by_domain, domain, entry)

    @staticmethod
    def _index(index: dict[str, CatalogEntry], key: str, entry: CatalogEntry) -> None:
        existing = index.setdefault(key, entry)
        if existing is not entry:
            raise ValueError(f"catalog key {key!r} used by {existing.key} and {entry.key}")

    def get(self, key: str) -> CatalogEntry | None:
        return self._by_key.get(key)

    def match(self, *, name: str, domains: list[str]) -> CatalogEntry | None:
        """Exact match by normalized name/alias or by domain."""
        entry = self._by_name.get(name_key(name))
        if entry:
            return entry
        return next((self._by_domain[d] for d in domains if d in self._by_domain), None)

    def match_name(self, name: str) -> CatalogEntry | None:
        return self._by_name.get(name_key(name))

    def match_host(self, host: str) -> CatalogEntry | None:
        """The entry owning ``host`` or one of its parent domains (``api.x.com`` -> ``x.com``)."""
        for domain in parent_domains(host):
            if domain in self._by_domain:
                return self._by_domain[domain]
        return None

    def search(self, query: str, limit: int) -> list[CatalogEntry]:
        key = name_key(query)
        if not key:
            return self.entries[:limit]
        starts, contains = [], []
        for entry in self.entries:
            keys = [name_key(n) for n in (entry.name, *entry.aliases)] + [name_key(entry.vendor)]
            if any(k.startswith(key) for k in keys):
                starts.append(entry)
            elif any(key in k for k in keys):
                contains.append(entry)
        return (starts + contains)[:limit]


@lru_cache
def get_catalog() -> Catalog:
    raw = json.loads((Path(__file__).parent / "ai_tools.json").read_text(encoding="utf-8"))
    return Catalog([CatalogEntry.model_validate(item) for item in raw])
