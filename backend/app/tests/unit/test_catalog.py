import pytest

from app.catalog import Catalog, CatalogEntry, get_catalog
from app.models.enums import AiToolCategory, AiToolType
from app.services.normalization import normalize_domain

# Domains that identify a whole platform rather than one AI product must never be
# catalog domains: matching on them would mislabel ordinary usage as AI usage.
GENERIC_DOMAINS = {"github.com", "google.com", "microsoft.com", "notion.so", "notion.com"}


def test_catalog_loads_and_keys_are_unique() -> None:
    catalog = get_catalog()
    keys = [e.key for e in catalog.entries]
    assert len(keys) == len(set(keys))
    assert len(keys) >= 20


def test_catalog_domains_are_normalized_and_specific() -> None:
    for entry in get_catalog().entries:
        for domain in entry.domains:
            assert normalize_domain(domain) == domain, entry.key
            assert domain not in GENERIC_DOMAINS, entry.key


@pytest.mark.parametrize(
    ("name", "domains", "expected"),
    [
        ("ChatGPT", [], "chatgpt"),
        ("chat gpt", [], "chatgpt"),
        ("Bard", [], "google-gemini"),
        ("Something", ["claude.ai"], "claude"),
        ("Unknown tool", ["unknown.example"], None),
    ],
)
def test_match(name: str, domains: list[str], expected: str | None) -> None:
    entry = get_catalog().match(name=name, domains=domains)
    assert (entry.key if entry else None) == expected


def test_search_prefers_prefix_matches() -> None:
    results = [e.key for e in get_catalog().search("cop", 10)]
    # Microsoft Copilot's alias "Copilot" is a prefix match; the others only contain "cop".
    assert results == ["microsoft-copilot", "github-copilot", "microsoft-365-copilot"]
    assert get_catalog().search("", 3) == get_catalog().entries[:3]


def _entry(key: str, name: str, domains: tuple[str, ...] = ()) -> CatalogEntry:
    return CatalogEntry(
        key=key,
        name=name,
        vendor="V",
        category=AiToolCategory.OTHER,
        tool_type=AiToolType.STANDALONE,
        website="https://example.com",
        domains=domains,
    )


def test_catalog_rejects_ambiguous_names_and_unnormalized_domains() -> None:
    with pytest.raises(ValueError, match="used by"):
        Catalog([_entry("a", "Tool"), _entry("b", "tool")])
    with pytest.raises(ValueError, match="not normalized"):
        Catalog([_entry("a", "Tool", ("WWW.Example.com",))])
