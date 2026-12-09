from __future__ import annotations

from catcore.contracts import markers, model, states


def test_the_table_reads_and_names_only_states_and_causes() -> None:
    assert set(states.TABLE) == {state.value for state in model.RequestState}
    assert states.IN_PROGRESS | states.FINAL | {"filed", "briefed"} == set(states.TABLE)
    assert states.cell("briefed", "go") == states.Cell(effect="move", to="launching")
    assert states.cell("launching", "silent").retry_once
    assert states.CHECKED["hazard"].cause == "contained"


def test_a_marker_cannot_be_ended_from_inside() -> None:
    made = markers.encode(markers.ASK, {"kind": "Ask", "reason": "a --> b <!-- c & d"})
    assert made.count("-->") == 1 and made.count("<!--") == 1
    assert markers.find(markers.ASK, "Words.\n\n" + made) == {"kind": "Ask", "reason": "a --> b <!-- c & d"}


def test_the_last_marker_of_a_kind_is_the_one_read() -> None:
    first = markers.encode(markers.ASK, {"n": 1})
    second = markers.encode(markers.ASK, {"n": 2})
    reply = markers.encode(markers.REPLY, {"n": 3})
    assert markers.find(markers.ASK, f"{first}\n{reply}\n{second}") == {"n": 2}
    assert markers.find(markers.REPLY, f"{first}\n{reply}\n{second}") == {"n": 3}
    assert markers.find(markers.ASK, "no marker here") is None
    assert markers.find(markers.ASK, "<!-- cat:ask {not json} -->") is None


def test_quoted_material_is_not_its_writers_words() -> None:
    marker = markers.encode(markers.ASK, {"n": 1})
    assert markers.find(markers.ASK, f"> {marker}") is None
    assert markers.find(markers.ASK, f"```\n{marker}\n```") is None
    assert markers.command("> /go") is None
    assert markers.command("~~~\n/stop\n~~~") is None
    assert markers.command("please /go now") is None
    assert markers.command("Yes.\n\n`/go`") == "/go"


def test_a_stop_counts_over_any_other_command_in_one_text() -> None:
    assert markers.command("/go\n/stop") == "/stop"
    assert markers.command("/retry\n/go") == "/retry"


def test_without_gives_the_part_people_read() -> None:
    marker = markers.encode(markers.REPLY, {"n": 1})
    assert markers.without(f"**Done.**\n\n{marker}") == "**Done.**"
