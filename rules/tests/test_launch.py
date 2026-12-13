from __future__ import annotations

import pytest
import yaml
from catcore.rules.launch import calling_workflow, dispatch_when_known
from catcore.rules.ledger import NotKnownYet

from .fakes import FakeLedger


def test_a_dispatch_is_repeated_until_github_knows_the_workflow() -> None:
    ledger = FakeLedger(unknown_for=2)
    slept: list[float] = []
    attempts = dispatch_when_known(ledger, "example-org/r-1", "run.yml", "main", {"run_id": "r-1-01"},
                                   waits=(2, 3, 5), sleep=slept.append)
    assert attempts == 3 and slept == [2, 3]
    assert ledger.dispatches[-1] == ("example-org/r-1", "run.yml", "main", {"run_id": "r-1-01"})


def test_it_gives_up_after_the_last_wait() -> None:
    ledger = FakeLedger(unknown_for=99)
    slept: list[float] = []
    with pytest.raises(NotKnownYet):
        dispatch_when_known(ledger, "example-org/r-1", "run.yml", "main", {}, waits=(1, 1),
                            sleep=slept.append)
    assert len(ledger.dispatches) == 3 and slept == [1, 1]


def test_the_calling_workflow_names_the_owner_once_and_pins_both() -> None:
    digest = "sha256:" + "d" * 64
    text = calling_workflow(owner="example-owner", repository="cat-core", ref="c" * 40,
                            image=f"ghcr.io/example-owner/cat-core-runner@{digest}")
    doc = yaml.safe_load(text)
    job = doc["jobs"]["run"]
    assert job["uses"] == f"example-owner/cat-core/.github/workflows/runner.yml@{'c' * 40}"
    assert job["with"] == {"run_id": "${{ inputs.run_id }}",
                           "image": f"ghcr.io/example-owner/cat-core-runner@{digest}"}
    # PyYAML reads the key `on` as the boolean True.
    assert "workflow_dispatch" in doc[True]


def test_with_a_model_the_lines_pass_its_settings_and_name_its_secret() -> None:
    from catcore.contracts import model as contracts

    model = contracts.ModelSettings(provider="azure-openai", endpoint="https://example-ai.example.com/",
                                    deployment="a-deployment", api_version="2024-12-01-preview",
                                    key_secret="MODEL_API_KEY")
    doc = yaml.safe_load(calling_workflow(owner="example-owner", repository="cat-core", ref="v1",
                                          image="ghcr.io/example-owner/cat-core-runner@sha256:" + "d" * 64,
                                          model=model))
    job = doc["jobs"]["run"]
    assert job["with"]["model_deployment"] == "a-deployment"
    assert job["secrets"] == {"model_key": "${{ secrets.MODEL_API_KEY }}"}
    # The key itself is nowhere in the file: only the secret's name.
    assert "run-name" in doc

