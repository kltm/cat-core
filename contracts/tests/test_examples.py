"""Every example passes or fails as its file says.

A file under examples/valid passes every check. A file under
examples/invalid names, in its first line, exactly the checks it fails.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from catcore.contracts import KINDS, validate

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
VALID = sorted((EXAMPLES / "valid").glob("*.yaml"))
INVALID = sorted((EXAMPLES / "invalid").glob("*.yaml"))


def expected(path: Path) -> list[str]:
    first = path.read_text().splitlines()[0]
    assert first.startswith("# fails: "), f"{path.name} does not say what it fails"
    return sorted(name.strip() for name in first.removeprefix("# fails: ").split(","))


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.name)
def test_valid_example_passes(path: Path) -> None:
    report = validate(path.read_text())
    assert report.failed == []
    assert report.kind in KINDS


@pytest.mark.parametrize("path", INVALID, ids=lambda p: p.name)
def test_invalid_example_fails_as_it_says(path: Path) -> None:
    report = validate(path.read_text())
    assert report.names() == expected(path)


def test_every_kind_has_a_valid_example() -> None:
    seen = {validate(path.read_text()).kind for path in VALID}
    assert seen == set(KINDS)


def test_there_are_examples() -> None:
    assert len(VALID) >= len(KINDS) and len(INVALID) >= 20
