"""Say which parts of an installation a release changes, so that only what
changed is tried and installed.

    python tests/what_changed.py TAG_A TAG_B

It reads the two tags of this clone and changes nothing. A part is changed
when a file of a package it is built from differs between the tags. The
list of what each part is built from is `catcore.install.parts`, which
`cat-install update` reads too.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "install" / "src"))

from catcore.install.parts import changed, parts


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    found = parts(changed(*argv))
    for part, names in found.items():
        print(f"{'changed  ' if names else 'the same '} {part}" + (f" ({len(names)} files)" if names else ""))
    print()
    if not found["cat's service"]:
        print("cat's code is the same: its local trial can be left out, and its service can be left as it is.")
    if found["the machines workflow"]:
        print("The machines workflow changed: the branch a cloud trusts is moved only on the operator's word.")
    if not any(found.values()):
        print("Nothing that runs changed: no release is needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
