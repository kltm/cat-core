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
"""
from __future__ import annotations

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
run-name: ${{{{ inputs.use }}}} ${{{{ inputs.run_id }}}}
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
      repository:
        type: string
        default: ""
      search:
        description: yes when the run's class searches the web
        type: string
        default: ""
permissions:
  id-token: write
  contents: read
concurrency:
  group: machines-${{{{ inputs.use }}}}-${{{{ inputs.run_id }}}}
jobs:
  machines:
    uses: {core.owner}/{core.repository}/.github/workflows/machines.yml@{REF}
    with:
      use: ${{{{ inputs.use }}}}
      run_id: ${{{{ inputs.run_id }}}}
      repository: ${{{{ inputs.repository }}}}
      image: {image(settings)}
      resource_group: {cloud.resource_group}
      location: {cloud.location}
      network: {cloud.network}
      machine_size: {cloud.machine_size}
      machine_prefix: {cloud.machine_prefix}
      tag: {cloud.tag}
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
