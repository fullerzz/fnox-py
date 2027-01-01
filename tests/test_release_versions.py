import pytest

from scripts.release_version import validate_versions


def test_release_versions() -> None:
    validate_versions("1.59.0", "1.59.0", "1.59.0", "v1.59.0")
    validate_versions("1.59.0", "1.59.0.post1", "1.59.0.post1", "v1.59.0.post1")


@pytest.mark.parametrize(
    ("upstream", "package", "locked", "tag"),
    [
        ("1.59.0", "1.58.0", "1.58.0", "v1.58.0"),
        ("1.59.0", "1.59.0", "1.58.0", "v1.59.0"),
        ("1.59.0", "1.59.0", "1.59.0", "v1.59.0.post1"),
        ("1.59.0", "1.59.0rc1", "1.59.0rc1", None),
        ("bad", "bad", "bad", None),
    ],
)
def test_mismatch(upstream: str, package: str, locked: str, tag: str | None) -> None:
    with pytest.raises(ValueError, match="version"):
        validate_versions(upstream, package, locked, tag)
