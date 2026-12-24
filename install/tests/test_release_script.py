"""The script that takes a release to an installation runs, on the host,
the commands `cat-install update` prints for a person. It reads them from
that command's output, so the two are checked against each other here."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "operations" / "release.sh"
ENV = {**os.environ, "CAT_OPERATIONS": "/nowhere", "CAT_HOST": "someone@host.example", "CAT_HOST_KEY": "/nowhere/key",
       "CAT_CREDENTIALS": "/nowhere/a", "CAT_CAT_CREDENTIALS": "/nowhere/b"}
PLAN = """3 change(s) in the organization
wrote the host's files to /tmp/out
the blackboard's service: its code is the same between v1 and v2. It can be left as it is; `check` will then say it runs the older release.
the host holds other settings than these
on the host, as a person (this restarts the blackboard's service and nothing else):
  scp -i /k -q /tmp/out/cat-blackboard.service /tmp/out/install-blackboard.sh /s/settings.yaml someone@host.example:cat-blackboard-stage/
  ssh -i /k someone@host.example 'sudo bash ~/cat-blackboard-stage/install-blackboard.sh'
cat runs v1; it holds other settings than these
on the host, as a person (this restarts cat's service and nothing else):
  scp -i /k -q /tmp/out/cat-cat.service /tmp/out/install-cat.sh /s/settings.yaml someone@host.example:cat-cat-stage/
  ssh -i /k someone@host.example 'sudo bash ~/cat-cat-stage/install-cat.sh'
then: cat-install check --settings /s/settings.yaml
"""


def shown(tmp_path: Path, *more: str, plan: str = PLAN) -> str:
    kept = tmp_path / "update.txt"
    kept.write_text(plan)
    done = subprocess.run(["bash", str(SCRIPT), "v2", "v1", "--from-plan", str(kept), *more], env=ENV,
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_it_runs_the_commands_the_installer_printed_and_leaves_alone_what_did_not_change(tmp_path: Path) -> None:
    out = shown(tmp_path)
    assert "the blackboard's service: left running, its code is the same" in out
    assert "install-blackboard.sh" not in out
    lines = out.splitlines()
    at = lines.index("cat's service: would run")
    assert lines[at + 1].startswith("scp -i /k -q /tmp/out/cat-cat.service") and lines[at + 1].endswith(":cat-cat-stage/")
    assert lines[at + 2] == "ssh -i /k someone@host.example 'sudo bash ~/cat-cat-stage/install-cat.sh'"
    # With --both, a service whose code is the same is installed all the same.
    assert "install-blackboard.sh" in shown(tmp_path, "--both")
    # A host that already runs the release is given nothing to run.
    already = "the host already runs this release, with these settings\ncat already runs this release, with these settings\n"
    assert shown(tmp_path, plan=already).count("the host already runs this release") == 2


def test_the_words_it_looks_for_are_the_ones_the_installer_prints() -> None:
    printed = (ROOT / "install" / "src" / "catcore" / "install" / "cli.py").read_text()
    assert 'on the host, as a person (this restarts {what} and nothing else):' in printed
    assert 'its code is the same between' in printed
    script = SCRIPT.read_text()
    assert "on the host, as a person (this restarts $what and nothing else):" in script
    assert "its code is the same between" in script


def test_it_names_no_group_and_says_how_it_is_used() -> None:
    script = SCRIPT.read_text().lower()
    assert "cbrain" not in script and "kltm" not in script
    asked = subprocess.run(["bash", str(SCRIPT)], env=ENV, capture_output=True, text=True, check=False)
    assert asked.returncode == 2 and "CAT_OPERATIONS" in asked.stderr and "--dry-run" in asked.stderr
    assert subprocess.run(["bash", "-n", str(SCRIPT)], check=False).returncode == 0
