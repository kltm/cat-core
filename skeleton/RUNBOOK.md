# Runbook

Each step a script cannot do. `cat-install check` verifies every one
afterwards, and names the step when it is not done.

| # | Step | Done by | Verified by |
|---|---|---|---|
| 1 | The organization exists, and the operator is an owner of it | A person, on github.com | `check`: the organization can be read |
| 2 | The blackboard's GitHub App is registered in the organization | `cat-install app register`, which opens the browser for one confirmation | `check`: the App answers with the permissions and events the settings require |
| 3 | The App is installed on all repositories of the organization | A person, at the address `app register` prints | `check`: the installation covers all repositories |
| 4 | The host has a name, and ports 80 and 443 open | A person | `check`: the health address answers over HTTPS |
| 5 | The App's credentials and the settings are on the host, readable by the blackboard's user only | `cat-install host` writes the script; a person runs it | `check`: the service's health answer; the App's last deliveries were accepted |

## When something is contained

The blackboard contains an item it finds hazardous, or that a person
reports, and opens an incident: an issue labelled `kind:incident`. Nothing
is removed until a person answers on that issue.

| A person writes, on a line by itself | Then |
|---|---|
| `/dismiss` | The item is not hazardous. Containment is lifted and the item is handled as if it had just arrived |
| `/remove` | The removal is confirmed. Code clears what it can reach, and the incident lists what is left |

What a removal leaves, which no script can do:

| Left for a person | Done by |
|---|---|
| The earlier title and text of an issue, in its edit history | An organization's admin deletes the issue, where the organization allows it |
| Commits a rewrite replaced, still reachable by their ids | A request to GitHub Support, naming the repository and the commits the incident lists |
| E-mail GitHub already sent to people watching the issue | Each person, in their own mail |
| What a model's provider retains | The provider's own process, where it has one |

Close the incident when those are done. The issue that held the item keeps
its `contained` label until then.

## What cat keeps, across an update

cat keeps its conversations, its queue, and what it has seen in one file on
its host, `/var/lib/cat-cat/cat.db`. An update leaves the file where it is,
and the new release carries it forward.

Before an update switches the release, it copies the file as it then stands
into `/var/lib/cat-cat/copies/`, named for the release about to be
installed and the time. If the copy cannot be made, nothing is switched and
the earlier release keeps running. Copies are not removed by anything: a
person removes old ones.

To go back to a copy, on the host, as a person:

1. `sudo systemctl stop cat-cat`
2. Put the copy in the file's place:
   `sudo install -m 0600 -o cat-cat -g cat-cat /var/lib/cat-cat/copies/<the copy> /var/lib/cat-cat/cat.db`
3. Point `/opt/cat-core/cat/current` at the release the copy was taken
   under, and `sudo systemctl start cat-cat`.

What cat heard between the copy and the update is then not in what it
keeps. A release does not open a file that a later release has kept: its
health then says `StoreIsNewer`, and the file is left as it was.

## Runs on cloud machines

Only for an installation whose settings name a cloud (`cloud`), and only
for runner classes that name a machine among their runtimes. The
blackboard holds no cloud right: it asks this repository's `machines`
workflow, which calls cat-core's own machines workflow, and that one signs
in to the cloud through GitHub.

What a person does once, and no script can:

| Step | Done by | Verified by |
|---|---|---|
| The cloud's directory trusts cat-core's machines workflow as this repository calls it, and nothing else of this organization | A person signed in to the cloud. `cat-install cloud-trust --settings settings.yaml` prints what to trust; for Azure, cat-core's `operations/cloud-trust-azure.sh` shows what is trusted now and adds the entry with `--apply` | One `list` dispatched by hand (below): its job signs in |
| The sign-in's three ids are organization variables (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`) | A person | `check` |
| This repository holds the id of the App a run's token is minted from as the variable `CAT_BLACKBOARD_APP_ID`, and its key as the secret `CAT_BLACKBOARD_APP_KEY` | A person, from the App's own files | `check` |

**What is trusted is one branch of cat-core, `machines`.** A release does
not move it. Whoever moves it changes what runs with the cloud's rights.
An entry in the cloud's directory that trusts a repository of this
organization by its branch, as an earlier system's may, lets whoever can
write to that repository sign in: remove it.

What the system does by itself: it makes a machine for a run (no public
address; a network of the installation's own that refuses every
connection in), has it deleted when the run ends, lists the machines
while any may be left and has each deleted that no run accounts for, and
looks into a machine whose run has said nothing for the settings' silence
limit. A run whose machine is gone or stopped is ended and started again
once.

By hand, from a workstation signed in to GitHub (each makes no machine):

    gh workflow run machines.yml -R ORGANIZATION/cat-operations -f use=list
    gh workflow run machines.yml -R ORGANIZATION/cat-operations -f use=look -f run_id=r-0041-01
    gh workflow run machines.yml -R ORGANIZATION/cat-operations -f use=delete -f run_id=r-0041-01

A machine is named `cat-o<the organization's number>-<the run's id>`. A
machine that has stopped itself is still paid for until it is deleted. The
network and its rule set (`cat-o<number>-runs`) are made once and stay.

## A run that builds something

The class `Builder` builds a small program, a script, or a static page,
on a cloud machine: it can be launched only where the settings name a
cloud. Nothing is to be set up for it beyond the machines.

What the system does by itself: the run writes tests from the Brief and
pushes them before it builds anything; it builds until they pass or its
time is used; the blackboard then has the tests run again, in a job of the
request's repository named `replay <run> <commit>`, which holds no key,
and decides from that job's report. A product is in the request's
repository under `runs/<run>/product/`, its tests under
`runs/<run>/tests/`.

A run that ends `failed` with the cause `tests-not-passed` built something
that does not pass: the reply names the failing tests, and
`runs/<run>/result.yaml` has the run's own report of what it tried and
what would be needed. It is not started again by the system. A person
reads the report and then says `/retry`, or files a new Brief.

A run that ends `failed` with the cause `tests-unsound` had a test that
was itself wrong, as its builder said and a second reading agreed. The
system starts it again once, with new tests; nothing is to be done unless
the second run ends the same way.

A product names the packages it needs in `requirements.txt` (Python) and
`package.json` (npm), each from its public index by name and version, and
nothing else; no package's install script is run. A run that failed with
`tests-not-passed` can be asked of cat, which reads the run's own report.
A product that is a page has a picture of it at `runs/<run>/looks/`.

A builder's commands are written by a model. On the machine they are run
as a user who can read neither the run's token nor the model's key, with
the cloud's addresses for the machine's own data closed, and with the
network otherwise open: a product may call public services.

## The state of the work

The blackboard keeps one page, `DASHBOARD.md` in the ledger's repository:
what is in progress, what waits and for what, what ended with no result
in the last fourteen days and why, what is done, and the incidents that
await a person. It is written from the ledger's records, at most every
five minutes, and only when something changed. Nothing is to be done to
it by hand: an edit is written over.

