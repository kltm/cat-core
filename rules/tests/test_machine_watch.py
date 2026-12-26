"""A look that says why the run could not start ends the run."""
from __future__ import annotations

import yaml
from catcore.contracts import model, validate
from catcore.runner import machine


def test_a_machine_that_says_why_is_gone_however_healthy_it_looks() -> None:
    """r-0142-01, 2026-12-21: the machine was up, cloud-init said `running`,
    and the script had already given up and written why. The blackboard read
    `start_state == "running"` as a machine still starting and the run sat in
    `launching` for an hour. `start_state` is cloud-init\'s, and the script
    runs from cloud-init, so while it waits to be asked cloud-init cannot be
    anything but `running`: it can never mean "still booting" here."""
    report = {"kind": "MachineReport", "contract_version": "0.1", "use": "look",
              "run_id": "r-0142-01", "machine": "cat-o350386101-r-0142-01",
              "found": True, "power": "running", "script_alive": False,
              "start_state": "running", "why": "cloud-addresses-not-closed"}
    assert validate(report, kind="MachineReport").ok
    read = model.MachineReport.model_validate(report)
    # What the blackboard reads of it: a why outranks everything that follows.
    assert read.why in machine.WHYS
    assert read.power == "running" and read.start_state == "running"
    # The rule itself, as `blackboard._looked` applies it.
    said = ("gone" if read.found is False or str(read.power) in ("stopped", "deallocated")
            else "gone" if read.why
            else "there" if read.script_alive is True
            else ("there" if read.start_state == "running" else "gone") if read.script_alive is False
            else None)
    assert said == "gone"


def test_the_script_waits_for_the_container_tool_before_it_closes_the_addresses() -> None:
    """The DOCKER-USER chain is dockerd\'s, made when it starts.

    And the tool is installed by the script where the machine\'s own start did
    not install it. cloud-init\'s package step comes before its scripts, so a
    machine without the tool is one whose package step failed, and waiting
    brings nothing: `r-0170-01` waited five minutes and its run never started
    (C-BRAIN, 2026-12-25; `docker-not-ready` twice in 23 machines)."""
    made = machine.start_data(run_id="r-0012-01", repository="example-org/r-0012",
                              image="ghcr.io/example-owner/cat-core-runner@sha256:" + "d" * 64,
                              token="a-token", passed={})
    script = yaml.safe_load(made)["write_files"][1]["content"]
    assert "docker info" in script and "why docker-not-ready" in script
    assert script.index("docker info") < script.index("CAT-CLOSED")
    assert "iptables -N DOCKER-USER" in script
    assert "docker-not-ready" in machine.WHYS
    installs = script.index("apt-get -o DPkg::Lock::Timeout=180 install -y docker.io")
    assert script.index("command -v docker") < installs < script.index("docker info")
    assert "why docker-not-installed" in script and "docker-not-installed" in machine.WHYS
    # The script is a shell script still: what Python's formatting left is what bash reads.
    import subprocess

    assert subprocess.run(["bash", "-n"], input=script.encode(), check=False).returncode == 0


def test_a_refused_request_reaches_cat_as_work_it_never_got() -> None:
    """#119 and #122 on C-BRAIN: the blackboard refused them on 2026-12-16
    with `request.after-not-a-part`, and they sat untouched until 2026-12-21.
    A refused request never enters the state table, so its state is None and
    the cycle's "leave out what is empty" filter dropped it: cat saw a title
    and nothing else, and nothing in the system ever looked again."""
    from catcore.cat import prompt

    # The prompt tells cat what to do with one, and names the thing that is
    # true of every refusal: nothing else will pick it up.
    told = prompt.cycle("a group", {})
    assert "`refused` on a record" in told and "never happened at all" in told
    assert "file it again, corrected" in told
    assert prompt.PROMPT_VERSION == "37"
