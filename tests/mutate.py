"""A check that each test can fail: change one place of the code at a time
and say whether the named tests then fail.

    python tests/mutate.py "<test paths>" <file of changes>

The file of changes is a Python list of (path, old, new), each `old`
standing once in its file. The tests are run first with nothing changed,
and must pass. A run of the tests that does not end within the limit is a
change caught: a change can make a test wait for ever.
"""
import ast
import pathlib
import subprocess
import sys

LIMIT_S = 180


def main(argv: list[str]) -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    tests = argv[0].split()
    changes = ast.literal_eval(pathlib.Path(argv[1]).read_text())
    run = ["uv", "run", "pytest", "-q", "-x", *tests]
    if subprocess.run(run, check=False, cwd=root, capture_output=True, text=True).returncode != 0:
        print("the tests do not pass with nothing changed", file=sys.stderr)
        return 2
    survived = 0
    for path, old, new in changes:
        file = root / path
        kept = file.read_text()
        if kept.count(old) != 1:
            print(f"not once in {path}: {old.strip().splitlines()[0][:70]}", file=sys.stderr)
            return 2
        file.write_text(kept.replace(old, new))
        try:
            done = subprocess.run(run, check=False, cwd=root, capture_output=True, text=True, timeout=LIMIT_S)
            caught = done.returncode != 0
        except subprocess.TimeoutExpired:
            caught = True
        finally:
            file.write_text(kept)
        survived += not caught
        print("caught  " if caught else "SURVIVED", path.rsplit("/", 1)[-1], "|",
              old.strip().splitlines()[0][:80], flush=True)
    print("survived:", survived)
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
