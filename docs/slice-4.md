# Slice 4: the other classes and runtimes, and kits

Started 2026-12-09 (kltm: "start slice 4"), the night C-BRAIN was cut over
to the new cat. The plan's row for the slice (its section 9):

> The remaining classes for event-driven use: Lightweight, Builder with its
> tests and failure report, the external tool's wrapper. The other runtimes:
> the VM, through the workflow in `cat-operations` with its four uses, and
> the outside service, whose class cannot answer a sent-back Result. The
> hazard directive as an always-applied kit, given to runners. S7: the kit
> format, index, and rendering; kits recorded on runs. S6 tooling run from
> `cat-operations`. `update` migrating cat's stores, with the copy taken
> first. The existing dashboard, reading the records.

**Why now, and in what order.** C-BRAIN has one real class, the Researcher,
which reads what it is given and at most five pages it is named. The first
brief given to cat there (request 29) needs more, and kltm has cat hold it
"until more of cat is in place". Of C-BRAIN's eleven runs before the
rewrite, ten went to the outside service. So the order is by what that
installation lacks most, and by what the rest stands on:

| Stage | What | Needs from a person |
|---|---|---|
| A | Kits: the format, validation, the index, rendering at launch, the hazard directive as a kit every run carries, kits recorded on runs; cat choosing kits | Nothing |
| B | The outside service: its class (the external tool's wrapper) and its runtime (a broker job in the request's repository) | Nothing new: the organization holds the service's key as a secret |
| C | Lightweight: a class for small work with a model, on the Actions job | Nothing |
| D | The VM runtime (one workflow in `cat-operations`, four uses) and Builder, with its tests and failure report | The cloud sign-in the organization already has; a run on a machine costs money |
| E | The corpus tooling run from `cat-operations`; `update` carrying cat's stores across a release with a copy taken first; the dashboard reading the records | Nothing |

## What the slice must show

| # | Must show | Status |
|---|---|---|
| 1 | Each class passes its contract's examples on each runtime it supports | Not shown |
| 2 | A VM run is created, looked into, and deleted with no cloud right on the host | Not shown |
| 3 | The installation is updated from the slice 3 release with cat's stores intact | Not shown |
| 4 | A run carries the kits it was launched with, the hazard directive's among them, and its record names them | Shown on C-BRAIN's ledger for a kit a Brief names (request 30). Not shown for the directive's kit: that installation has no hazard directive |

Line 4 is added here: the plan's row names kits among what is built and its
"must show" column does not.

## Stage A, as planned: kits

**A kit is a skill** (the design's open decision 12, settled here as the
agent's choice on kltm's words of 2026-12-04, "more akin to a skill"; to be
overruled by him if wrong). A kit is a directory in the Agent Skills format
(agentskills.io, read 2026-12-09): `<name>/SKILL.md`, whose front matter
has `name` (lower case, digits, and hyphens; the directory's own name) and
`description` (what it is for and when to use it: what cat or a person
chooses it by), and whose body is the expertise; other files may sit beside
it (`references/`, `assets/`, `scripts/`). What this system adds goes in the
format's own `metadata` map, under keys of its own: `cat-core.classes`, the
runner classes the kit is for, separated by spaces.

- **Where kits are:** in the repositories the installation's settings list
  (`kit_repositories`), each kit a directory under `kits/`. A Brief names a
  kit by name, repository, and optionally a commit; with no commit named it
  is the repository's newest when the run is launched.
- **Rendering.** At launch the blackboard copies each kit's files into
  `brief/<run-id>/kits/<name>/` in the request's repository, records in the
  envelope what it rendered (the repository and the commit, and each file's
  path and checksum), and lists the files in the launch pin. A runner reads
  a kit only as its envelope names it. A kit from a repository not on the
  list, one that is not there, one whose `SKILL.md` is not valid, or one
  past the size allowed refuses the Brief, and again the go-ahead.
- **The hazard directive's wording for a runner is a kit of every run**
  (`hazard-directive`), written by the blackboard from the installation's
  directive. A Brief cannot leave it off.
- **A class's own kits** (`default_kits` in its definition) are applied
  unless the Brief leaves one off, with its reason.
- **A run records its kits:** the harness writes into the Result the kits
  its envelope named, and the blackboard refuses a Result that names
  others.
- **The index** is one file at a kit repository's root, `index.json`: each
  kit's name, description, classes, and path. `cat-kits` validates a
  directory of kits and writes the index; cat reads the index in one call
  and falls back to reading the directories when there is none.
- **cat** can look for kits and name them in a Brief, and can leave a
  class's kit off with a reason. A draft kit of cat's own (its notebook)
  and the question it asks before using one are not in this stage.
- **Code a kit points to** (the design's open decision 13): a kit carries
  its own files, which are copied with it. A reference to code in another
  repository is not followed in this stage.

## Stage A, as built (2026-12-09)

Built as planned above, with these particulars. Tried in tests unless a
line says otherwise.

- **Where the code is.** The plan gives kits a package of their own. They
  are three modules instead: the form (`contracts/kits.py`, which reads
  text and nothing else), reading kits from repositories
  (`blackboard/kits.py`, used by the blackboard and by cat), and the rules
  for a run's kits (`rules/kitting.py`). The command is `cat-kits check`
  and `cat-kits index`, for a kit repository's own use.
- **Contracts:** `RenderedKit` (a kit as placed for one run: where it came
  from, and each file with its checksum), `LaunchEnvelope.kits`,
  `KitIndex` with `KitEntry`, and a kit's name held to the format's form
  wherever one is named.
- **A Brief is checked for its kits twice:** when it is filed, and again at
  the go-ahead, since a kit may have changed or gone between the two. The
  refusal names the place (`kits[1]`, or the class that brings the kit)
  and one of: not found, not valid, too large (40 files, 400,000 bytes),
  its repository not listed, named twice, the reserved name, the directive's
  kit left off.
- **A kit named with no repository** is looked for in each listed
  repository in turn. **One named with no commit** is read at the newest
  commit when the run is launched, and the envelope records which that was.
- **At acceptance** a kit's files are among what the launch pinned, so one a
  runner changed is put back. What a launch pinned is now put back as
  bytes: before, a pinned file that was not text would have stopped the
  acceptance (a kept file given with a request could have been one).
- **The runner** reads each kit's files from its own repository against the
  envelope's checksums and ends the run (`setup`) when one is not as named:
  a kit may be the group's rule for what a result must not hold. The reader
  engine is given each kit's name, what it is for, and its text, as an
  instruction to follow and never as a page to quote. The harness writes
  the run's kits into the Result; the blackboard sends back a Result that
  names others.
- **Not passed through the hazard checkpoint:** a kit is the group's own
  reviewed writing, and the directive's kit describes hazardous content by
  its nature.
- **`setup` makes a `kits` repository** with a file on the form and one
  example kit, and never writes over a kit. `check` says when a kit
  repository the settings list in the organization is not there. The
  settings name the repositories (`kit_repositories`); with none named a
  run still carries the directive's kit where there is a directive, and
  cat is not offered `find_kits`.
- **cat:** `find_kits`, and `kits` and `leave_off` on `file_request`,
  `file_part`, and `change_brief`. A kit cat names must be one the
  installation has; one is left off only with its reason. Prompt version
  11.
- **Not tried against GitHub by its own trial:** the adapter's new call,
  which lists a directory at a commit (`cat-blackboard try kit` is written
  and was not run; the trial repository awaits the operator's scan). The
  live check below exercises the same call through the service.

**Shown live** on C-BRAIN's ledger at `v0.1.0-rc24` (2026-12-09, request
30, through the client as cat's own App for a named person). `setup` had
made the organization's `kits` repository, with the example kit, and the
settings list it. cat's reading found the kit; a Brief for the Researcher
named it with no commit; the blackboard placed its `SKILL.md` in the
request's repository at launch, named it in the envelope with the
repository's newest commit, and listed it in the launch pin; the runner's
summary begins with the words the example kit asks for; the Result names
the kit and that commit; the Result was accepted. The listing of a kit's
directory at a commit, the adapter's new call, ran for real in that launch.
Not shown live: the hazard directive's kit (C-BRAIN's settings name no
directive), a refusal, a class's own kit, and cat choosing a kit in a
conversation.

Not built in this stage: a draft kit of cat's own, and the question cat
asks before using one; code in another repository that a kit points to;
the two-run comparison that measures a kit; a workflow in the kit
repository that rebuilds its index.

## Stage B, as planned: the outside service

- **The class** wraps one outside tool: it sends the Brief's task, waits,
  and returns what the tool made as the deliverable, with the tool's own
  account of its sources where it gives one. It cannot answer a Result that
  is sent back: a failed check ends the run as rejected.
- **The runtime** is a job in the request's repository, as the Actions job
  is; the service's key is an organization secret the job is given by name.
  The broker and the page and diagram handling are carried from the code
  that ran before the rewrite.

Stages C to E are planned when their turn comes.
