"""The few lines in an installation's `cat-operations` that handle run
machines, and what must be beside them.

The lines call cat-core's reusable workflow, and pass it the installation's
cloud settings, the sign-in's ids (organization variables), and, by name,
the secrets a machine's run needs: the key of the App a run's token is
minted from, the model's key, and the web search's. The blackboard
dispatches these lines and holds no cloud right itself.

**What the cloud trusts is that workflow, not this repository.** The
blackboard's App can write to every repository of its organization, this
one included, and its key is on the installation's host; a cloud that
trusted this repository's branch would be reachable from the host. So the
repository is set to name its jobs to the cloud by the reusable workflow
they run (`job_workflow_ref`), and the cloud is told to trust the name of
cat-core's machines workflow at one ref. That ref is a branch of cat-core
that moves only when the machines workflow changes, so that a release
does not need a change in the cloud's directory.

The workflow chooses for itself everything that is done with the cloud's
rights: a machine's name and its network's (from the number GitHub gives
this organization), the request's repository (from the run's id), and the
image it runs (cat-core's own). What these lines give it is which run, the
resource group, the machine's size, and which release's image.
"""
from __future__ import annotations

from typing import Any

from catcore.contracts import model

WORKFLOW = ".github/workflows/machines.yml"
#: The branch of cat-core the machines workflow is called at, and the cloud trusts it at.
REF = "machines"
#: What a job of `cat-operations` is named to the cloud by.
SUBJECT_KEYS = ["repo", "job_workflow_ref"]
#: The cloud sign-in's ids, as organization variables. They are not secrets:
#: the sign-in trusts a repository and branch by name, not a holder of these.
SIGN_IN = ("AZURE_CLIENT_ID", "AZURE_TENANT_ID", "AZURE_SUBSCRIPTION_ID")
#: In `cat-operations` alone: the App a run's token is minted from.
APP_ID = "CAT_BLACKBOARD_APP_ID"
APP_KEY = "CAT_BLACKBOARD_APP_KEY"
#: Who says what a job is named, and for whom, as the cloud's directory is told them.
ISSUER = "https://token.actions.githubusercontent.com"
AUDIENCE = "api://AzureADTokenExchange"


def image(settings: model.Settings) -> str:
    core = settings.core
    return f"ghcr.io/{core.owner}/{core.repository}-runner".lower() + f"@{core.image_digest}"


def subject(settings: model.Settings, repository_prefix: str) -> str:
    """The name the cloud must trust: a job of this installation's
    `cat-operations` that runs cat-core's machines workflow at its ref.
    `repository_prefix` is how GitHub names the repository to the cloud
    (with the owner's and the repository's numbers, where it gives them)."""
    core = settings.core
    return (f"{repository_prefix}:job_workflow_ref:{core.owner}/{core.repository}/"
            f".github/workflows/machines.yml@refs/heads/{REF}")


def named_by_the_workflow(named: dict[str, Any]) -> bool:
    """Whether a repository's jobs are named to the cloud as the trust
    needs: by the workflow they run, and by the repository's and its
    owner's numbers, which a repository made later under the same name
    would not have. (`named` is what GitHub says of the repository; a
    GitHub that does not say whether the numbers are used is taken at the
    name it gives.)"""
    return (not named.get("use_default", True) and list(named.get("include_claim_keys") or []) == SUBJECT_KEYS
            and named.get("use_immutable_subject") is not False)


def trust(settings: model.Settings, named: dict[str, Any]) -> dict[str, str]:
    """What the cloud's directory must be told to trust for this
    installation's run machines, from how GitHub names the repository's jobs
    (`cloud_name`). Raises ValueError while the repository's jobs are not
    named by the workflow they run: a name given then would be the wrong one."""
    if not named_by_the_workflow(named):
        raise ValueError("the repository's jobs are not named to the cloud by the workflow they run")
    return {"issuer": ISSUER, "subject": subject(settings, str(named["sub_claim_prefix"])), "audience": AUDIENCE}


def calling_lines(settings: model.Settings) -> str:
    """The workflow file for `cat-operations`. Raises ValueError for
    settings that name no cloud."""
    cloud, core = settings.cloud, settings.core
    if cloud is None:
        raise ValueError("the settings name no cloud")
    lines = f"""\
# Written by `cat-install setup` from the installation's settings; a change
# made here by hand is written over. It handles run machines: the
# blackboard dispatches it, and it signs in to the cloud through GitHub.
name: machines
run-name: ${{{{ inputs.run_id && format('{{0}} {{1}}', inputs.use, inputs.run_id) || inputs.use }}}}
on:
  workflow_dispatch:
    inputs:
      use:
        description: create, look, delete, or list
        required: true
        type: string
      run_id:
        type: string
        default: ""
      search:
        description: yes when the run's class searches the web
        type: string
        default: ""
permissions:
  id-token: write
  contents: read
jobs:
  machines:
    uses: {core.owner}/{core.repository}/.github/workflows/machines.yml@{REF}
    with:
      use: ${{{{ inputs.use }}}}
      run_id: ${{{{ inputs.run_id }}}}
      image: {image(settings)}
      resource_group: {cloud.resource_group}
      machine_size: {cloud.machine_size}
      client_id: ${{{{ vars.{SIGN_IN[0]} }}}}
      tenant_id: ${{{{ vars.{SIGN_IN[1]} }}}}
      subscription_id: ${{{{ vars.{SIGN_IN[2]} }}}}
      app_id: ${{{{ vars.{APP_ID} }}}}
"""
    if settings.model is not None:
        lines += f"""\
      model_provider: {settings.model.provider}
      model_endpoint: {settings.model.endpoint}
      model_deployment: {settings.model.deployment}
      model_api_version: {settings.model.api_version}
"""
    if settings.web_search is not None:
        lines += f"""\
      search_provider: ${{{{ inputs.search == 'yes' && '{settings.web_search.provider}' || '' }}}}
"""
    lines += f"""\
    secrets:
      app_key: ${{{{ secrets.{APP_KEY} }}}}
"""
    if settings.model is not None:
        lines += f"""\
      model_key: ${{{{ secrets.{settings.model.key_secret} }}}}
"""
    if settings.web_search is not None:
        lines += f"""\
      search_key: ${{{{ secrets.{settings.web_search.key_secret} }}}}
"""
    return lines
