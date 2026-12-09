"""The state table of a request, read from the data beside this file.

    from catcore.contracts import states
    states.cell("briefed", "go")        # Cell(effect="move", to="launching", ...)
    states.CHECKED["fails-first"]       # Checked(to="running", sent_back=True, ...)

The table itself is `state_table.yaml`. Nothing here adds to it: this module
reads it, and refuses a table with a state, an input, or a cell missing.
"""
from __future__ import annotations

from dataclasses import dataclass
from importlib import resources

import yaml

from .generated import model

EFFECTS = frozenset({"move", "refuse", "none", "keep", "ignore", "check", "diagnose", "correct"})

#: A run is in progress in these states.
IN_PROGRESS = frozenset({"launching", "running"})
#: A request has ended in these states, until it is run again.
FINAL = frozenset({"done", "failed", "cancelled", "timed-out"})


@dataclass(frozen=True)
class Cell:
    effect: str
    to: str | None = None
    check: str | None = None
    why: str | None = None
    cause: str | None = None
    retry_once: bool = False


@dataclass(frozen=True)
class Checked:
    to: str
    cause: str | None = None
    sent_back: bool = False


def _load() -> tuple[tuple[str, ...], dict[str, dict[str, Cell]], dict[str, Checked]]:
    text = resources.files("catcore.contracts").joinpath("state_table.yaml").read_text()
    data = yaml.safe_load(text)
    inputs = tuple(data["inputs"])
    names = [state.value for state in model.RequestState]
    causes = {cause.value for cause in model.FailureCause}
    if sorted(data["states"]) != sorted(names):
        raise ValueError("the state table does not have exactly the states of a request")
    table: dict[str, dict[str, Cell]] = {}
    for state, row in data["states"].items():
        if sorted(row) != sorted(inputs):
            raise ValueError(f"the state table's row for {state} does not have every input")
        table[state] = {}
        for name, fields in row.items():
            made = Cell(**fields)
            if made.effect not in EFFECTS:
                raise ValueError(f"{state}/{name}: an effect that is not one")
            if made.effect == "move" and made.to not in names:
                raise ValueError(f"{state}/{name}: moves to a state that is not one")
            if made.effect == "refuse" and not made.check:
                raise ValueError(f"{state}/{name}: a refusal names its check")
            if made.cause is not None and made.cause not in causes:
                raise ValueError(f"{state}/{name}: a cause that is not one")
            table[state][name] = made
    checked = {name: Checked(**fields) for name, fields in data["checked"].items()}
    for name, made in checked.items():
        if made.to not in names or (made.cause is not None and made.cause not in causes):
            raise ValueError(f"checked/{name}: not a state or not a cause")
    return inputs, table, checked


INPUTS, TABLE, CHECKED = _load()


def cell(state: str, given: str) -> Cell:
    """What the input `given` gives for a request in `state`."""
    return TABLE[state][given]
