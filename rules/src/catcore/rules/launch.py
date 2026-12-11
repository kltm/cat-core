"""Starting a workflow in a repository made seconds ago.

GitHub may not know a workflow file for some seconds after the commit that
added it, so a dispatch is repeated, with a wait, until GitHub accepts it.
"""
from __future__ import annotations

import time
from collections.abc import Callable, Sequence

from catcore.contracts import model as contracts

from .ledger import Ledger, NotKnownYet

#: Seconds to wait before each further attempt.
WAITS: tuple[float, ...] = (2, 3, 5, 8, 13, 21, 34)

WORKFLOW_FILE = "run.yml"


def calling_workflow(
    *, owner: str, repository: str, ref: str, image: str, model: contracts.ModelSettings | None = None,
    service_key: str | None = None, search: contracts.WebSearch | None = None,
) -> str:
    """The few lines a request's repository holds: they call cat-core's
    reusable workflow at a pinned commit, which runs the image. Each run is
    named by the id of the run of work it carries, so that the blackboard
    can see whether a recorded launch was already started.

    When the installation has a model, the lines pass its settings, and its
    key by the name of the organization secret that holds it: a secret does
    not reach a called workflow unless the calling lines name it.

    A run whose work is done at an outside service is passed that service's
    key, by its secret's name, and no model: it asks none. A run of a class
    that searches the web is passed the installation's search, with its key
    by its secret's name."""
    lines = f"""\
name: run
run-name: ${{{{ inputs.run_id }}}}
on:
  workflow_dispatch:
    inputs:
      run_id:
        required: true
        type: string
permissions:
  contents: write
jobs:
  run:
    uses: {owner}/{repository}/.github/workflows/runner.yml@{ref}
    with:
      run_id: ${{{{ inputs.run_id }}}}
      image: {image}
"""
    if service_key is not None:
        lines += f"""\
    secrets:
      service_key: ${{{{ secrets.{service_key} }}}}
"""
    elif model is not None:
        lines += f"""\
      model_provider: {model.provider}
      model_endpoint: {model.endpoint}
      model_deployment: {model.deployment}
      model_api_version: {model.api_version}
"""
        if search is not None:
            lines += f"""\
      search_provider: {search.provider}
"""
        lines += f"""\
    secrets:
      model_key: ${{{{ secrets.{model.key_secret} }}}}
"""
        if search is not None:
            lines += f"""\
      search_key: ${{{{ secrets.{search.key_secret} }}}}
"""
    return lines


#: The lines by which a request's repository has a product's tests run again.
REPLAY_FILE = "replay.yml"


def replay_workflow(*, owner: str, repository: str, ref: str, image: str) -> str:
    """The few lines a request's repository holds for a run that builds
    something: they call cat-core's reusable workflow that runs a product's
    tests again. Each run of them is named for the run of work and the
    commit it checks. No secret is named: the job holds no key."""
    return f"""\
name: replay
run-name: replay ${{{{ inputs.run_id }}}} ${{{{ inputs.commit }}}}
on:
  workflow_dispatch:
    inputs:
      run_id:
        required: true
        type: string
      commit:
        required: true
        type: string
permissions:
  contents: read
jobs:
  replay:
    uses: {owner}/{repository}/.github/workflows/replay.yml@{ref}
    with:
      run_id: ${{{{ inputs.run_id }}}}
      commit: ${{{{ inputs.commit }}}}
      image: {image}
"""


def dispatch_when_known(
    ledger: Ledger,
    repository: str,
    workflow: str,
    ref: str,
    inputs: dict[str, str],
    *,
    waits: Sequence[float] = WAITS,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Dispatch, repeating while GitHub does not know the workflow. Returns
    the number of attempts it took; raises NotKnownYet after the last wait."""
    attempt = 1
    while True:
        try:
            ledger.dispatch(repository, workflow, ref, inputs)
            return attempt
        except NotKnownYet:
            if attempt > len(waits):
                raise
            sleep(waits[attempt - 1])
            attempt += 1
