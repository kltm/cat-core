# cat-core

The shared code of the CAT System: a group of people, an agent they talk to
in Slack (cat), a service that keeps the group's ledger of requests and
results coherent (the blackboard), and runners that each do one piece of
work.

A group runs the system from a `cat-operations` repository in its own
organization, which names one release of this repository. Nothing here is
specific to a group.

**State: `v1.0.0-rc1`.** Everything the design names is built and runs on
the first installation: the contracts and their validator, the blackboard
service and the state table it enacts, seven runner classes across four
runtimes, cat in Slack with its own store and its own notebook, autonomous
mode, the ledger written as accounts rather than streams of events, and the
installation commands. A group's cat has done real work on a real ledger.

What the `rc` carries: the live pass has not been read through on a
released build, and three things are deliberately outside this release —
the keeper of an installation's spending, which is a separate service
holding the provider's credentials; a control surface for someone with
neither Slack nor host access; and a one-command release path, which is
tooling around the system rather than the system.

`docs/slice-1.md` through `docs/slice-5.md` and `docs/slice-3-d3.md` say
what each piece built, what was shown live, and where the code departs from
the plan.

## Layout

| Directory | Holds | Ships as |
|---|---|---|
| `contracts/` | Every structure that crosses a surface, and one validator | `cat-core-contracts` |
| `model/` | One way of calling a model, for the blackboard, the runners, and cat | `cat-core-model` |
| `blackboard/` | The blackboard's API from a caller's side: the client, and the adapter to the ledger | `cat-core-blackboard` |
| `rules/` | The blackboard service | `cat-core-rules` |
| `cat/` | cat: it talks with people in Slack and asks the blackboard for them | `cat-core-cat` |
| `runner/` | The harness a piece of work runs in | `cat-core-runner`, and the runner image |
| `install/` | `setup` and `check` for an installation | `cat-core-install` |
| `forms/` | The labels and issue forms generated into a ledger repository | |
| `skeleton/` | The starting content of a `cat-operations`, a `runner-templates`, a `lab-intent`, a `cat-notebook`, and a `kits` | |
| `.github/workflows/runner.yml` | The reusable workflow a request's repository calls | |

One version number covers all packages (`VERSION`). The Python packages
share the namespace `catcore`.

## The contracts

The source is one LinkML file, `contracts/schema/cat_core.yaml`. The
Pydantic classes and the JSON Schema are generated from it (`make -C
contracts gen`) and committed.

    from catcore.contracts import validate

    report = validate(text)     # a mapping, or YAML or JSON text
    report.failed               # [Failed(check="result.finding-without-receipt", where="statements[0]")]
    report.not_run              # checks that needed more than the structure

A failed check has a name and a place, and never the value that failed.
`contracts/examples/valid/` holds one structure of each class;
`contracts/examples/invalid/` holds structures that fail, each naming in its
first line the checks it fails. The same validator is a command, which a
runner uses on its draft before it pushes:

    cat-validate result.yaml

## Working on it

    uv sync                     # Python 3.12, all packages, editable
    uv run pytest               # no network
    uv run ruff check .
    make -C contracts gen       # after changing the schema

## Commands

| Command | Does |
|---|---|
| `cat-validate FILE...` | Checks structures against the contracts |
| `cat-blackboard serve` | Runs the service: receives webhooks, checks signatures, lists on start what arrived while stopped |
| `cat-blackboard listed` | Prints what the last start found |
| `cat-blackboard measure` | Prints how long each step took on the ledger's issues, and the Actions time each run used |
| `cat-blackboard try ...` | Makes one call the service relies on, against GitHub: a dispatch, a comment's earlier texts, collapsing a comment, a history rewrite, the quiet mark; or asks the model what a comment in plain words asks for |
| `cat-install app register` | Registers the blackboard's GitHub App, or with `--role cat` cat's, with one confirmation in the browser; writes its id and secrets to new files and prints none |
| `cat-install app redeliver` | Asks GitHub to send again each recent delivery the service did not accept |
| `cat-install update` | Brings an installation to the release its settings name: the organization, and the files and commands for the host. Waits for runs that are out unless told `--no-wait` |
| `cat-install setup` | Creates an installation's repositories, labels, and forms; safe to run twice |
| `cat-install host` | Writes the files a host needs to run the service |
| `cat-install check` | Lists where the organization, the App, and the host differ from the settings |
| `cat-install cloud-trust` | Prints what a cloud's directory must be told to trust for an installation's run machines; changes nothing |
| `cat-runner machine ...` | For the machines workflow: a machine's name, its start data, and the report a use leaves |
| `cat-runner start` | Inside a run: reports that it started |

## Licence

BSD 3-Clause; see `LICENSE`.
