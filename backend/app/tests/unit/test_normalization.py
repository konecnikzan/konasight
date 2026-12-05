import pytest

from app.services.normalization import name_key, names_similar, normalize_domain, vendor_key


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("ChatGPT", "chatgpt"),
        ("Chat GPT", "chatgpt"),
        ("  chat-gpt! ", "chatgpt"),
        ("Notion AI", "notionai"),  # meaningful words are kept
        ("Otter.ai", "otterai"),
        ("Résumé Writer", "resumewriter"),
        ("R&D Copilot", "randdcopilot"),
        ("!!!", ""),
    ],
)
def test_name_key(value: str, expected: str) -> None:
    assert name_key(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("OpenAI, Inc.", "openai"),
        ("OpenAI", "openai"),
        ("DeepL SE", "deepl"),
        ("Example GmbH", "example"),
        ("Example d.o.o.", "example"),
        ("Example Sp. z o.o.", "example"),
        ("Example Ltd", "example"),
        ("Inc", "inc"),  # a name that is only a suffix is kept
    ],
)
def test_vendor_key_ignores_legal_forms(value: str, expected: str) -> None:
    assert vendor_key(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("chatgpt.com", "chatgpt.com"),
        ("https://WWW.ChatGPT.com:443/c/abc?x=1", "chatgpt.com"),
        ("http://chat.openai.com/", "chat.openai.com"),
        ("münchen.example", "xn--mnchen-3ya.example"),
        ("example.com.", "example.com"),
        ("localhost", None),
        ("10.0.0.1", None),
        ("not a domain", None),
        ("-bad.example", None),
        ("", None),
    ],
)
def test_normalize_domain(value: str, expected: str | None) -> None:
    assert normalize_domain(value) == expected


@pytest.mark.parametrize(
    ("a", "b", "similar"),
    [
        ("chatgpt", "chatgpt", True),
        ("notion", "notionai", True),  # containment: worth asking a human
        ("midjourney", "midjourny", True),  # typo
        ("chatgpt", "claude", False),
        ("ai", "aiwriter", False),  # too short for containment
        ("", "", False),
    ],
)
def test_names_similar(a: str, b: str, similar: bool) -> None:
    assert names_similar(a, b) is similar
