"""Say which parts of an installation a release changes, so that only what
changed is tried and installed.

    python tests/what_changed.py TAG_A TAG_B

It reads the two tags of this clone and changes nothing. A part is changed
when a file of a package it is built from differs between the tags.
"""
import subprocess
import sys

#: Each part, and the directories or files it is built from.
PARTS = {
    "the blackboard's service": ("contracts/", "model/", "blackboard/", "rules/"),
    "cat's service": ("contracts/", "model/", "blackboard/", "cat/"),
    "the runner image": ("contracts/", "model/", "runner/", "uv.lock"),
    "the installer, and what setup writes": ("install/", "skeleton/", "forms/"),
    "the workflow a run's job calls": (".github/workflows/runner.yml",),
    "the machines workflow": (".github/workflows/machines.yml",),
    "the workflow that runs a product's tests again": (".github/workflows/replay.yml",),
}
#: What is not part of anything that runs.
ASIDE = ("/tests/", "docs/", "operations/", "tests/", "README", "CLAUDE.md")


def changed(first: str, second: str) -> list[str]:
    done = subprocess.run(["git", "diff", "--name-only", first, second], check=True, capture_output=True, text=True)
    return [name for name in done.stdout.splitlines()
            if name and not name.startswith(ASIDE[1:]) and ASIDE[0] not in f"/{name}"]


def parts(names: list[str]) -> dict[str, list[str]]:
    return {part: [name for name in names if name.startswith(of)] for part, of in PARTS.items()}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    found = parts(changed(*argv))
    for part, names in found.items():
        print(f"{'changed  ' if names else 'the same '} {part}" + (f" ({len(names)} files)" if names else ""))
    print()
    if not found["cat's service"]:
        print("cat's code is the same: its local trial can be left out.")
    if found["the machines workflow"]:
        print("The machines workflow changed: the branch a cloud trusts is moved only on the operator's word.")
    if not any(found.values()):
        print("Nothing that runs changed: no release is needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
