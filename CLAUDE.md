# CLAUDE.md: cat-core

The shared code of the CAT System. The design and the build plan are not
here: they are in the `operations` repository of the group that started the
work (`docs/design/cat-system-plan.md` there; its section 9 is the order of
work, and its section 19 says what this code settled). Read the plan's
section for a part before changing that part.

## Conventions

- **One workspace, six packages** (`contracts`, `model`, `blackboard`,
  `rules`, `runner`, `install`), sharing the namespace `catcore` and one
  version (`VERSION` and each `pyproject.toml`). There is no `__init__.py` at `src/catcore/` in any
  package: adding one breaks the namespace.
- **The contracts' source is `contracts/schema/cat_core.yaml`.** Never edit
  `contracts/src/catcore/contracts/generated/`. After changing the schema run
  `make -C contracts gen` (with the workspace's environment on `PATH`); a
  test fails when the generated files are stale.
- **A check has a name and a place, and never the value.** Nothing in the
  validator returns, logs, or raises with the text that failed: it may be
  what the check exists to keep out.
- **A new check gets an example that fails it**, in
  `contracts/examples/invalid/`, whose first line names exactly the checks
  the file fails.
- **The service reaches GitHub through the ledger adapter only**
  (`blackboard/.../ledger.py`, which cat's client uses too), and its
  tests use the ledger held in memory in `rules/tests/board.py`. No test
  uses the network. A call added to the adapter is added to that ledger too,
  and is tried once against GitHub (`cat-blackboard try ...`) before it is
  relied on: the fake agrees with the code, not with GitHub.
- **The blackboard's state is read from its own replies, in the order of
  their numbers** (`rules/.../view.py`). Anything new the blackboard writes
  on an issue is an output: it needs a line in `rules/.../repair.py` for
  what happens when someone changes it by hand.
- **A hazard check is added to `rules/.../hazard.py`** and nowhere else. It
  is given texts and returns names.
- **What destroys something is repeatable.** A removal is done over from the
  start by the same input when it was cut short, so each of its steps must
  be safe to do twice.
- **Nothing is specific to a group.** Names of organizations, hosts, and
  people do not belong in this repository; examples use `example-org`.
- **Credentials are files outside this repository.** The code names the file
  that is missing and never prints a value.

## Before a commit

    uv run ruff check . && uv run pytest

Gate on the exit codes, not on a piped `tail`.

## Where things stand

`docs/slice-1.md`, `docs/slice-2.md`, and `docs/slice-3.md`: what each slice
must show, what has been shown, and the choices the code makes.

`operations/setup-findings.md`: what was mistaken, and what was done by hand,
in setting up and updating the first installation. Add to it when an
installation teaches something.
