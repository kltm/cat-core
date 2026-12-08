# CLAUDE.md: cat-core

The shared code of the CAT System. The design and the build plan are not
here: they are in the `operations` repository of the group that started the
work (`docs/design/cat-system-plan.md` there; its section 9 is the order of
work, and its section 19 says what this code settled). Read the plan's
section for a part before changing that part.

## Conventions

- **One workspace, four packages** (`contracts`, `rules`, `runner`,
  `install`), sharing the namespace `catcore` and one version (`VERSION` and
  each `pyproject.toml`). There is no `__init__.py` at `src/catcore/` in any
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
- **The service reaches GitHub through `rules/.../ledger.py` only**, and its
  tests use the fake in `rules/tests/fakes.py`. No test uses the network.
- **Nothing is specific to a group.** Names of organizations, hosts, and
  people do not belong in this repository; examples use `example-org`.
- **Credentials are files outside this repository.** The code names the file
  that is missing and never prints a value.

## Before a commit

    uv run ruff check . && uv run pytest

Gate on the exit codes, not on a piped `tail`.

## Where things stand

`docs/slice-1.md`: what the first slice must show, and what has been shown.
