"""A kit's form: a skill's `SKILL.md`, and a repository's index of its kits."""
from __future__ import annotations

import json
from pathlib import Path

from catcore.contracts import Failed, kits, kits_cli, validate

GOOD = """---
name: literature-search
description: How this group searches the literature. Use for any request that asks what is known.
license: CC-BY-4.0
metadata:
  cat-core.classes: Researcher Builder
  author: example-org
---

Search the publisher's own pages first.

---

Say which searches found nothing.
"""


def test_a_kit_is_read_from_its_front_matter_and_everything_after_is_its_body() -> None:
    made, failed = kits.parse(GOOD, "literature-search")
    assert failed == []
    assert (made.name, made.classes) == ("literature-search", ("Researcher", "Builder"))
    assert made.description.startswith("How this group searches")
    # A rule of three hyphens further down is part of the body, not a second front matter.
    assert made.body == "Search the publisher's own pages first.\n\n---\n\nSay which searches found nothing."
    plain, failed = kits.parse("---\nname: a-kit\ndescription: A kit.\n---\n")
    assert failed == [] and (plain.classes, plain.body) == ((), "")


def test_what_is_not_a_kit_is_said_by_name() -> None:
    def wrong(text: str, directory: str | None = None) -> list[str]:
        made, failed = kits.parse(text, directory)
        assert made is None
        return [one.check for one in failed]

    assert wrong("Just some words.\n") == ["kit.no-front-matter"]
    assert wrong("") == ["kit.no-front-matter"]
    assert wrong("---\nname: [unclosed\n---\n") == ["kit.front-matter-not-readable"]
    assert wrong("---\n- a list\n---\n") == ["kit.front-matter-not-readable"]
    assert wrong("---\ndescription: A kit.\n---\n") == ["kit.name-not-valid"]
    for name in ("Literature", "a_kit", "-a-kit", "a-kit-", "a--kit", "a" * 65, "12 3"):
        assert wrong(f"---\nname: {name}\ndescription: A kit.\n---\n") == ["kit.name-not-valid"], name
    assert wrong("---\nname: a-kit\ndescription: A kit.\n---\n", "another") == ["kit.name-not-its-directory"]
    assert wrong("---\nname: a-kit\n---\n") == ["kit.description-missing"]
    assert wrong("---\nname: a-kit\ndescription: '  '\n---\n") == ["kit.description-missing"]
    assert wrong(f"---\nname: a-kit\ndescription: {'x' * 1025}\n---\n") == ["kit.description-too-long"]
    assert wrong("---\nname: a-kit\ndescription: A kit.\nmetadata:\n  version: 2\n---\n") == ["kit.metadata-not-text"]
    assert wrong("---\nname: a-kit\ndescription: A kit.\nmetadata: words\n---\n") == ["kit.metadata-not-text"]
    # Never the text that failed: a check has a name and a place.
    _, failed = kits.parse("---\nname: A Secret Name\ndescription: A kit.\n---\n")
    assert failed == [Failed("kit.name-not-valid", "name")]


def test_a_repositorys_index_lists_its_kits_by_name_and_is_a_valid_index() -> None:
    one, _ = kits.parse(GOOD)
    two, _ = kits.parse("---\nname: a-kit\ndescription: A kit.\n---\n")
    made = kits.index([kits.entry(one, "kits/literature-search"), kits.entry(two, "kits/a-kit")])
    assert validate(made, kind="KitIndex").ok
    assert [entry["name"] for entry in made["kits"]] == ["a-kit", "literature-search"]
    assert made["kits"][1]["classes"] == ["Researcher", "Builder"] and "classes" not in made["kits"][0]


def test_the_command_checks_a_directory_of_kits_and_writes_its_index(tmp_path: Path, capsys) -> None:
    (tmp_path / "kits" / "literature-search").mkdir(parents=True)
    (tmp_path / "kits" / "literature-search" / "SKILL.md").write_text(GOOD)
    (tmp_path / "kits" / "README.md").write_text("Not a kit: a file beside them.\n")
    assert kits_cli.main(["index", str(tmp_path)]) == 0
    written = json.loads((tmp_path / "index.json").read_text())
    assert validate(written, kind="KitIndex").ok and [one["path"] for one in written["kits"]] == [
        "kits/literature-search"]
    # A directory that is not a kit fails the check, by name, and no index is written over the good one.
    (tmp_path / "kits" / "broken").mkdir()
    (tmp_path / "kits" / "empty").mkdir()
    (tmp_path / "kits" / "broken" / "SKILL.md").write_text("---\nname: someone-else\ndescription: A kit.\n---\n")
    before = (tmp_path / "index.json").read_text()
    assert kits_cli.main(["index", str(tmp_path)]) == 1
    said = capsys.readouterr()
    assert "broken: kit.name-not-its-directory at name" in said.err and "empty: no SKILL.md" in said.err
    assert (tmp_path / "index.json").read_text() == before
    assert kits_cli.main(["check", str(tmp_path / "nothing-here")]) == 0
