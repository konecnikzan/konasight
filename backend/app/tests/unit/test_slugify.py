import pytest

from app.services.organizations import slugify


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("Acme d.o.o.", "acme-d-o-o"),
        ("Čebelarstvo Žužek & Šuštar", "cebelarstvo-zuzek-sustar"),
        ("   ", "org"),
        ("x" * 100, "x" * 60),
    ],
)
def test_slugify(name: str, slug: str) -> None:
    assert slugify(name) == slug
