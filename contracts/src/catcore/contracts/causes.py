"""The fixed list of causes for a run that is `failed`, and what follows from each.

The list itself is the `FailureCause` enum of the schema. This module adds
what code needs beside it: the sentence shown for a cause, the exit code a
runner ends with, which causes a runner can report about itself, and which
ones starting the run again can fix.
"""
from __future__ import annotations

import re

SENTENCES: dict[str, str] = {
    "no-output": "The agent ended without writing a result.",
    "model-timeout": "The model service did not answer a request in time.",
    "rate-limit": "The model service refused requests as over its rate limit.",
    "service-error": "The model service returned an error or could not be reached.",
    "quota": "The model service refused requests because its quota is used up.",
    "setup": "The agent could not be started (a missing package or setting).",
    "step-limit": "The agent used all the steps it is allowed without finishing.",
    "outside-job-failed": "The outside service's job ended without a result.",
    "outside-job-still-out": "The outside service had not finished the job when this run's time was up. Nothing "
                             "failed: the job is still there, and a run started again asks after it.",
    "tests-not-passed": "The product does not pass its tests; the run's failure report says which.",
    "tests-unsound": "A test of the product is itself wrong: no product that does what was asked could pass it.",
    "no-pages-read": "None of the pages the Brief named could be read, and the run had nothing else to read. "
                     "The result says of each reference why.",
    "unknown": "The run recorded an error that is not on the list of known causes.",
    "did-not-start": "The launch was recorded and the runner never reported.",
    "killed": "The runner was ended from outside before it finished.",
    "result-rejected": "The result failed a basic check, and failed again after it was sent back.",
    "contained": "The result matched at the hazard checkpoint and was contained.",
    "not-recorded": "The run ended and nothing records why.",
    "as-corrected": "A person corrected the outcome; the correction gives the reason.",
}

# The code a runner's process ends with. 0 is success; 1 and 2 stay what
# Python and its argument parser make them.
EXIT_CODES: dict[str, int] = {
    "no-output": 10,
    "model-timeout": 11,
    "rate-limit": 12,
    "service-error": 13,
    "quota": 14,
    "setup": 15,
    "step-limit": 16,
    "outside-job-failed": 17,
    "tests-not-passed": 18,
    "unknown": 19,
    "tests-unsound": 20,
    "no-pages-read": 21,
    "outside-job-still-out": 22,
}
EXIT_MIN, EXIT_MAX = 10, 29

# What a runner can say about itself. The rest only the blackboard can find.
RUNNER_REPORTABLE: frozenset[str] = frozenset(EXIT_CODES)

# Causes for which the blackboard starts the run again by itself, once.
# The test for a cause is whether a person would be asked to do something a
# machine could: so a fault that may not repeat is on the list, whatever a
# second run costs, and a cause that needs a person's change (a setting, a
# quota, a limit, a result that failed its checks) is not. A product that
# does not pass its tests comes with a report of what would be needed, which
# is for a person, or cat, to read before anything is built again.
# A run whose tests were unsound writes its tests afresh when it is started again.
RETRYABLE: frozenset[str] = frozenset(
    {"model-timeout", "rate-limit", "service-error", "no-output", "did-not-start",
     "outside-job-failed", "outside-job-still-out", "unknown", "not-recorded", "tests-unsound"}
)

# How many runs in all the blackboard will make of one request, counting the
# first, when each ends with this cause. The default of two is the launch
# somebody asked for and one of the blackboard's own.
#
# Above it are the causes that say nothing whatever about the work: the
# launch was recorded and no runner ever spoke, or the run ended and nothing
# records why. A person called to look at one of those can do nothing a
# machine could not, and the design is for low effort for people, not for
# saving a job (kltm, 2026-12-10). Six of cat's first eleven meetings were
# called because a run would not start twice, which spent a person's
# attention on a machine that never booted and stopped the research each
# time (2026-12-20).
#
# A job that is still out at an outside service is the plainest case of it:
# nothing has failed, asking after the job again costs nothing there, and
# the only thing a person could do is say "ask again". A service's queue
# held one job for more than an hour and fifty minutes, two runs gave up
# on it, and it was reported to people as the service's failure
# (2026-12-25). Eight runs of a class's own time is most of two days.
LAUNCHES: dict[str, int] = {"did-not-start": 3, "not-recorded": 3, "outside-job-still-out": 8}
LAUNCHES_DEFAULT = 2

# The causes a run that builds something reports with its product as it stands and its tests:
# the blackboard has the tests run again before it takes either for how the run ended.
OF_ITS_TESTS: frozenset[str] = frozenset({"tests-not-passed", "tests-unsound"})

# The only error sentences a status record may carry: the ones the harness
# itself writes. Anything else is free text and is not accepted.
KNOWN_ERRORS: tuple[re.Pattern[str], ...] = (
    re.compile(r"the run's workflow job ended with: [a-z_-]{1,20}"),
    re.compile(r"the VM run script exited before finishing \(exit code [0-9]{1,3}\)"),
)


def cause_for_exit_code(code: int) -> str | None:
    """The cause a runner's exit code states, or None when it states none."""
    for cause, value in EXIT_CODES.items():
        if value == code:
            return cause
    return None


def is_known_error(text: str) -> bool:
    return any(pattern.fullmatch(text) for pattern in KNOWN_ERRORS)
