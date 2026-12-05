"""Normalization of tool names, vendors and domains, shared by every discovery source.

Keys are deliberately conservative: they remove formatting differences
("Chat GPT", "chatgpt") but never strip meaningful words ("Notion" vs "Notion AI").
"""

import re
import unicodedata
from difflib import SequenceMatcher
from urllib.parse import urlsplit

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_LEGAL_SUFFIXES = frozenset(
    {"inc", "llc", "ltd", "limited", "corp", "corporation", "co", "plc", "gmbh", "ag",
     "se", "sa", "sas", "srl", "bv", "nv", "oy", "ab", "doo", "dd", "sp", "z", "oo"}
)  # fmt: skip
_DOMAIN_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")


def _ascii_lower(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return folded.lower().replace("&", " and ")


def name_key(value: str) -> str:
    """Comparison key for product names: ASCII, lowercase, letters and digits only."""
    return _NON_ALNUM.sub("", _ascii_lower(value))


def vendor_key(value: str) -> str:
    """Comparison key for vendors, ignoring legal-form suffixes ("OpenAI, Inc." == "OpenAI")."""
    # Drop dots first so abbreviations stay whole: "d.o.o." -> "doo", "Sp. z o.o." -> "sp z oo".
    words = [w for w in _NON_ALNUM.split(_ascii_lower(value).replace(".", "")) if w]
    while len(words) > 1 and words[-1] in _LEGAL_SUFFIXES:
        words.pop()
    return "".join(words)


def normalize_domain(value: str) -> str | None:
    """Host name from a URL or bare domain: lowercase, IDNA, no ``www.``, port or path.

    Returns ``None`` when the value is not a plausible public host name.
    """
    candidate = value.strip()
    if not candidate:
        return None
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    try:
        host = urlsplit(candidate).hostname
    except ValueError:
        return None
    if not host:
        return None
    try:
        host = host.encode("idna").decode("ascii").lower().rstrip(".")
    except UnicodeError:
        return None
    host = host.removeprefix("www.")
    labels = host.split(".")
    if len(labels) < 2 or not all(_DOMAIN_LABEL.match(label) for label in labels):
        return None
    if labels[-1].isdigit():  # IP addresses are not tool domains
        return None
    return host


def parent_domains(host: str) -> list[str]:
    """``a.b.example.com`` -> [``a.b.example.com``, ``b.example.com``, ``example.com``].

    Stops at two labels, so a bare suffix such as ``co.uk`` can still appear for
    three-label hosts; callers compare against known domains only, never suffixes.
    """
    labels = host.split(".")
    return [".".join(labels[i:]) for i in range(len(labels) - 1)]


def names_similar(a: str, b: str) -> bool:
    """Whether two name keys are close enough to ask a human (never to auto-merge)."""
    if not a or not b or a == b:
        return a == b and bool(a)
    shorter, longer = sorted((a, b), key=len)
    if len(shorter) >= 4 and shorter in longer:
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.85
