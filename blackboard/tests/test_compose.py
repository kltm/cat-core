from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from catcore.blackboard import NotValid, compose
from catcore.blackboard.cli import main
from catcore.contracts import markers, validate

BRIEF = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "contracts/examples/valid/brief.yaml").read_text()
)


def test_the_body_is_the_words_then_a_marker_the_blackboard_reads() -> None:
    body = compose("file_brief", "Here is the Brief.\n", brief=BRIEF)
    assert body.startswith("Here is the Brief.\n\n<!-- cat:ask ")
    data = markers.find(markers.ASK, body)
    assert validate(data, kind="Ask").ok and data["brief"]["id"] == BRIEF["id"]


def test_a_brief_that_would_be_refused_is_refused_before_it_is_written() -> None:
    with pytest.raises(NotValid) as caught:
        compose("file_brief", "Words.", brief=BRIEF | {"latitude": "loose"})
    assert [f.check for f in caught.value.failed] == ["form.value"]
    with pytest.raises(NotValid):
        compose("file_brief", "Words.", brief=BRIEF | {"task": "Her date of birth: 1901-01-01."})


def test_the_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "brief.yaml").write_text(yaml.safe_dump(BRIEF))
    (tmp_path / "words.md").write_text("Here is the Brief.")
    assert main(["brief", "--brief", str(tmp_path / "brief.yaml"), "--text-file", str(tmp_path / "words.md")]) == 0
    assert markers.find(markers.ASK, capsys.readouterr().out)["operation"] == "file_brief"
