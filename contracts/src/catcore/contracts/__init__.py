"""The CAT System's contracts: every structure that crosses a surface.

    from catcore.contracts import validate, model

    report = validate(text)        # a mapping, or YAML or JSON text
    report.ok                      # no check failed
    report.failed                  # [Failed(check="...", where="...")]
    report.not_run                 # checks that needed a Context
"""
from . import causes, identity, kits, log, markers, states
from .generated import model
from .validator import (
    CONTRACT_VERSION,
    GIVEN_DIRECTORY,
    KINDS,
    KNOWN_VERSIONS,
    RESULTS_POLICIES,
    Context,
    Failed,
    Report,
    dump,
    identity_failures,
    item_key,
    parse,
    runner_text_fields,
    validate,
)

__all__ = [
    "CONTRACT_VERSION",
    "GIVEN_DIRECTORY",
    "KINDS",
    "KNOWN_VERSIONS",
    "RESULTS_POLICIES",
    "Context",
    "Failed",
    "Report",
    "causes",
    "dump",
    "identity",
    "identity_failures",
    "item_key",
    "kits",
    "log",
    "markers",
    "model",
    "parse",
    "runner_text_fields",
    "states",
    "validate",
]
