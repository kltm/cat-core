"""The hazard checkpoint: the one step at which hazard checks run.

The blackboard passes every input, every pushed Result, and every reply it
is about to write through this step. A check is given texts by name and
returns the names of what it found, never the text. The first version runs
one check, the identity guard, which is patterns in code. A stricter or
harder-coded rule is added to `CHECKS`; the reading a hazard directive asks
of a model comes here too, when an installation has a directive.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from catcore.contracts import Failed
from catcore.contracts.identity import find_identity_data

Check = Callable[[Mapping[str, str]], list[str]]

#: The prefixes of the checks that are hazard checks: the identity guard's,
#: and the reading of an installation's hazard directive.
PREFIXES = ("identity.", "directive.")


def identity(texts: Mapping[str, str]) -> list[str]:
    """The identity guard: a passport or licence number, a date of birth, a
    social security number, a home address."""
    return [f"identity.{label}" for text in texts.values() for label in find_identity_data(text)]


#: The checks run at the checkpoint, in order.
CHECKS: list[Check] = [identity]


def check(texts: Mapping[str, str]) -> list[str]:
    """The names of the hazard checks these texts match, each once."""
    found: set[str] = set()
    for one in CHECKS:
        found.update(one(texts))
    return sorted(found)


def among(failed: Iterable[Failed]) -> list[str]:
    """The hazard checks among a validator's failed checks."""
    return sorted({f.check for f in failed if f.check.startswith(PREFIXES)})
