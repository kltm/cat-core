"""The runner classes an installation can launch.

Each is one file, a `RunnerClassDefinition`, under `classes/` in the
organization's `runner-templates` repository, which the group may edit. A
file that is not a valid definition is left out: a Brief that names its
class is then refused as naming no known class.
"""
from __future__ import annotations

import yaml
from catcore.contracts import model, validate

from .ledger import Ledger

REPOSITORY = "runner-templates"
DIRECTORY = "classes"


def load(ledger: Ledger, organization: str) -> dict[str, model.RunnerClassDefinition]:
    repository = f"{organization}/{REPOSITORY}"
    found: dict[str, model.RunnerClassDefinition] = {}
    for name in ledger.names(repository, DIRECTORY):
        if not name.endswith((".yaml", ".yml")):
            continue
        raw = ledger.read(repository, f"{DIRECTORY}/{name}")
        if raw is None or not validate(raw, kind="RunnerClassDefinition").ok:
            continue
        definition = model.RunnerClassDefinition.model_validate(yaml.safe_load(raw))
        found[definition.name] = definition
    return found
