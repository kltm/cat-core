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
| C | Lightweight: a class for small questions, which finds a few sources itself and answers shortly, on the Actions job | Nothing |
| D | The VM runtime (one workflow in `cat-operations`, four uses) and Builder, with its tests and failure report | The cloud sign-in the organization already has; a run on a machine costs money |
| E | The corpus tooling run from `cat-operations`; `update` carrying cat's stores across a release with a copy taken first; the dashboard reading the records | Nothing |

## What the slice must show

| # | Must show | Status |
|---|---|---|
| 1 | Each class passes its contract's examples on each runtime it supports | Shown on C-BRAIN's ledger for `OpenScientist` at the outside service (request 31) and for `Lightweight` on the Actions job (requests 32 and 33). A test class on a machine (request 44). Shown for `Builder` on a machine at its third run (request 48), after two accepted products that were wrong (requests 46 and 47); see "Stage D, continued" |
| 2 | A VM run is created, looked into, and deleted with no cloud right on the host | Shown on C-BRAIN. Request 43: two machines made, each looked into when its run said nothing, each deleted with nothing left, by the blackboard alone. Request 44: a run on a machine started, did its work, was accepted, and its machine was deleted nine seconds later. A job of `cat-operations` that does not run the machines workflow is refused by the cloud |
| 3 | The installation is updated from the slice 3 release with cat's stores intact | Shown on C-BRAIN's host for one update, `v0.1.0-rc27` to `rc28`: the store's rows the same before and after, its form brought from 0 to 1, and a copy of it taken first. Every update since slice 3 left the store in place; this is the first with a copy and a numbered form |
| 4 | A run carries the kits it was launched with, the hazard directive's among them, and its record names them | Shown on C-BRAIN's ledger for a kit a Brief names (request 30). The directive's kit was unshown while that installation had no directive; it has had one since `v0.1.0-rc52` (2026-12-14, `participant-data`, the rule the group's earlier cat ran with), so the next run there carries it and is what to read |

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
Not shown live when this was written: the hazard directive's kit, because
C-BRAIN's settings named no directive. They name one since `v0.1.0-rc52`
(2026-12-14), so the next run there carries that kit and it is what to
read. Still not shown live: a refusal, a class's own kit, and cat
choosing a kit in a conversation.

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

## Stage B, as built (2026-12-10)

Built as planned above, with these particulars. Tried in tests, against a
stand-in for the service, unless a line says otherwise.

- **The settings name each outside service** (`services`): its name, its
  address, the name a runner gives itself there when the service admits
  callers by name (`client_name`), and the organization secret that holds
  its key (`key_secret`). No key is in the settings. `check` says when the
  organization has no secret of that name.
- **A class names the service it wraps** (`service` in its definition). The
  validator holds such a class to one runtime, `external-service`, and to
  `can_answer_sent_back: false`. `setup` gives every installation the class
  `OpenScientist`; it can be launched only where the settings name the
  service `openscientist`, and cat is told of it only there.
- **Choosing the runtime.** The blackboard starts a run on the first of its
  class's runtimes that the installation can start. A Brief for a class
  whose service the settings do not name is refused when it is filed, and
  again at the go-ahead (`launch.service-not-set-up`).
- **The launch.** The envelope names the runtime and the service (name,
  address, client name), and no key. The few lines written into the
  request's repository pass the service's key to the reusable workflow by
  its secret's name, and pass no model: the wrapper asks none.
- **The wrapper** (`runner/service.py`, the engine `openscientist`) sends
  one job: the Brief's task, its context, what must come back, the pages it
  names as places to start, the text of the run's kits (to 12,000
  characters), and the request for diagrams a page can draw. It asks where
  the job stands every 45 seconds, and reports its own status at each
  asking, so the run is not taken as silent. It keeps the report (Markdown,
  the page, the PDF) and the service's own record of the work
  (`provenance/`, to 150 files, 30 MB in all, and 10 MB a file), and
  nothing else of what the service gives (its own tooling is in the same
  archive).
- **What comes back is a document, not findings.** A Result can now name a
  `deliverable`: one file of text among the run's files. The wrapper's
  Result names the report, lists every kept file as an artifact, carries
  no statement and no receipt, and says in its summary that nothing in the
  report was checked by the run. The summary quotes the report's opening
  paragraph.
- **A returned document is checked as statements are.** The validator
  holds it to the file the Result names, to text, to 2,000,000 bytes, and
  to the identity guard. The blackboard reads all of it against the hazard
  directive, 20,000 characters at a time, and shows the conformance reading
  its first 60,000 characters (prompt version 2). Every returned file must
  be in the run's manifest, which the blackboard already reads file by
  file. A class that wraps a service must return a document. The
  acceptance pin and the reply name the report. The page and the PDF are
  the service's renderings of the same report and are not read separately.
- **A failed check is final.** The class cannot answer, so the existing
  rule applies: the first failed check ends the run as `result-rejected`,
  and no second job is asked of the service.
- **Causes, and when a second job is asked for.** One cause is added to
  the fixed list: `outside-job-failed` (exit code 17). Every failure after
  the service took the job has it: a job the service ended without a
  result, one that ended with no report, one given up at the run's time
  limit, one the service stopped answering about, and one whose files
  could not be read after four askings. The blackboard does not start
  such a run again: a second job costs as much as the first, and is a
  person's to ask for. A job the service did not take is `service-error`
  or `rate-limit` (started again once, as before), or, when the key or
  the client name is not admitted, `setup`.
- **Stopping the outside job.** The run keeps the job's id in a file in
  its working directory while the job is under way. A last step of the
  workflow, which runs however the run step ended (GitHub's reference on
  workflow cancellation, read 2026-12-10: the conditions of unfinished
  steps are evaluated again, within five minutes), tells the service to
  stop a job that was left. So a stop, a time-out, and a run found silent
  all reach the service through the blackboard's cancelling of the job.
  The wrapper itself gives a job up 300 seconds before the run's time is
  used, and after eight askings in a row that the service did not answer.
- **What was given with the request is not sent.** The service takes a
  question as text. The Result says so under "could not" when the request
  had files.
- **cat** reads a returned document through `read_result`, a part at a
  time, at the commit the blackboard pinned, and is told that no claim in
  it carries a receipt.
- **Carried from the code that ran before the rewrite:** the calls to the
  service, the request for Mermaid diagrams, the figure paths made
  relative, and the script that draws Mermaid blocks in the page. **Not
  carried:** the count of diagrams drawn with text characters and its
  note, and the PDF printed from the drawn page (the runner image has no
  browser); the service's own PDF is kept as it came.

Not built in this stage: files sent to the service; more than one
iteration at the service; a limit on what a group spends there.

**Shown live** on C-BRAIN's ledger at `v0.1.0-rc25` (2026-12-10, request
31, through the client as cat's own App for a named person, on the
operator's word: "run the outside job"). `update` added the class to the
organization's `runner-templates`; the settings name the service and the
secret the old system's runs already used. A Brief for `OpenScientist`
was accepted and launched. The envelope names the runtime and the service
and no key; the calling lines pass the key by its secret's name and no
model. The service took the job; the run reported `at-the-service` fifteen
times over eight minutes; the report came back (35,804 characters, with
the page, the PDF, and six files of the service's own record, one of them
a figure the report shows by a path beside it). The blackboard accepted
the Result: the manifest's files, the identity guard on the document, and
the conformance reading, whose passages are from the document. The reply
and the acceptance pin name the report. The client read the document back
as cat's App at the pinned commit. The job's log shows the key masked,
and the last step saying that no outside job was left.

Not shown live: a stop, a time-out, or a lost service while a job is
under way (the step that stops the job then has one to stop); a job the
service fails; a document read against a hazard directive (that
installation has none); a report with a Mermaid block (this one had
none); and cat choosing the class or reading the report in a
conversation.

## Stage C, as built: Lightweight (2026-12-10)

The design's row for the class: "a small objective, quickly", returning "a
short answer with its sources", checked by the receipt checks, on the
Actions job. Before the rewrite the small runtime made one call to a model
and read nothing, so it had no sources to give.

- **The class finds its own sources, with no key** (the agent's choice, for
  kltm to overrule). A model is asked what to look for and answers with up
  to three searches of scholarly articles and up to two encyclopedia
  titles. The run then asks two public places through their own open
  interfaces: Europe PMC, for the articles whose title or abstract has
  every keyword, the most cited first, four a search, each read as its
  title, where it appeared, and its abstract; and Wikipedia, for the
  article a phrase finds first, as plain text. At most three requests of
  the one and four of the other are made in a run, and the run names
  itself to both. Both interfaces were asked for their form on the day
  the code was written, and the code reads the fields they returned.
- **A keyword is plain words or it is not used:** what the model writes is
  never read as a search's own syntax.
- **The answer is made as the Researcher's is** (the same code): from what
  was given with the request, the pages the Brief names, and what was
  found, in that order; a finding quotes its source exactly, and a claim
  that cannot be quoted is an idea. It is asked to be short: five
  statements at most.
- **With nothing found** the answer holds ideas only and the Result says
  that no source was found. **A place that did not answer** is asked once
  more after three seconds, and is then named under "could not". Each
  search is a line of the run's log, with the status of a reply that was
  not the one asked for.
- **A source found this way stands as the open web, read live.** An
  article's address is its page at Europe PMC, where a person sees the
  same abstract.
- `setup` gives every installation the class. It needs the model the
  installation already has, and nothing else.

**Shown live** on C-BRAIN's ledger (2026-12-10, through the client as
cat's own App for a named person; `update` added the class to the
organization's `runner-templates`). Request 32, at `v0.1.0-rc26`: a small
question was answered 1 minute 56 seconds after the go-ahead, the run
itself taking 49 seconds and two calls to the model; three findings, each
quoting the abstract of an article at Europe PMC; six sources read; the
Result accepted, with the conformance reading. Two of its three searches
of articles got no answer, the Result said so, and nothing recorded why:
`v0.1.0-rc27` asks once more and logs the status. Request 33, at
`v0.1.0-rc27`, the same question: every search answered (one found
nothing), seven sources read, four findings each with its quotation,
accepted; the run took 95 seconds. **Why the two searches failed in
request 32 is not known**; they did not fail again, and a failure now
leaves its status in the run's log.

Not shown live: a run with nothing found; cat choosing the class in a
conversation.

Not built: the full text of an article; a choice of places by the group.
A search of the installation's own corpus was built in slice 3's part D3
(`cat/.../corpus.py`, `v1.0.0-rc1`); what stays unbuilt is the corpus
tooling run from `cat-operations`, which is stage E below.

## Stage E, the part built: what cat keeps, across an update (2026-12-10)

The plan's words: "`update` migrating cat's stores, with the copy taken
first". Built out of the stage's order because it needs nothing from a
person and nothing from stage D.

- **The store's form is numbered** in the store itself. A release brings a
  store it opens to its own form, one step at a time, each step once. The
  form of today is 1; a store from before forms were numbered is in it
  already. **A release does not open a store that a later release kept:**
  cat's service then does not become ready, its health names the reason,
  and the file is left as it was.
- **The install script copies the store before it switches the release:**
  with the new release's own command, as cat's user, while the earlier
  release still runs, as the whole store of one moment. The copy is
  checked, counted, and kept beside the store under the name of the
  release about to be installed. If it cannot be made the script stops
  there: nothing is switched or restarted. Copies are not removed by
  anything.
- **cat's health** says the form its store is in and the form it was found
  in. The installation's RUNBOOK says how to go back to a copy.

**Shown live** on C-BRAIN's host (2026-12-10, 09:13 PST, the update from
`v0.1.0-rc27` to `v0.1.0-rc28`). Before: the store in form 0, with 4
threads, 18 items (all done), and 1 fact. The install script copied it
with the new release's command, as cat's user, before switching:
`copies/cat.db.before-v0.1.0-rc28.20261210T171313Z`, with the same three
counts, in a directory only cat's user can read. After: the store in form
1 with the same three counts, the copy still in form 0, cat's service
active, and `check` saying nothing differs. Not shown live: a copy that
cannot be made (the script stopping with nothing switched), a store from a
later release, and going back to a copy.

Not built of stage E: the corpus tooling run from `cat-operations`. It
stands on cat's corpus reader, which was built in slice 3's part D3
(`v1.0.0-rc1`), so nothing blocks it now except that C-BRAIN has no corpus
for it to tend. The dashboard was in this list until the section below it
was written the same day; it is built.

## Stage E, the dashboard: the state of the work as one page (2026-12-10)

The plan's row asks for "the existing dashboard, reading the records", and
its section on views says what the earlier one lacked: it showed no card
for a request that failed, timed out, or needed another go.

**As built.** The blackboard keeps one page, `DASHBOARD.md` in the
ledger's repository, built from the ledger's records alone (what its own
replies say of each request):

- **In progress**: each run launching or running, with its run and since
  when, and whether it was sent back once or started again by the
  blackboard.
- **Waiting**: each open request that has not run, with what it waits for
  (a Brief, a go-ahead, room or the parts it comes after, a person's
  answer about an item it holds), however old.
- **Ended with no result**, in the last fourteen days: failed, timed out,
  or stopped, with the cause from the fixed list.
- **Done**, in the last fourteen days.
- **Incidents that await a person**, by number alone.

The page is brought up to date by the timer, at most every five minutes,
and written only when it would differ: it is a function of the records and
the day, and carries no time of writing. A request is read for it only when
something about it changed; where the timer's own pass has just read a
request, the page takes it from there.

**The choices these make:**

- **A page in the ledger's repository, not a site.** It is read where the
  requests are, by whoever may read them, under whatever the results
  policy of the installation is; nothing is published.
- **A title is a person's text.** It is shown as one line of at most a
  hundred characters with every character a page reads as markup escaped,
  and not at all when it matches a hazard check or the request holds an
  item under containment. Nothing a runner wrote is on the page: states,
  causes, and run ids are of fixed forms.
- **It is not the repository's front page.** That file may be a person's;
  the dashboard is beside it under its own name.

**Shown live.** Released as `v0.1.0-rc32`; on C-BRAIN's host since
2026-12-10, 14:36 PST. The blackboard wrote the page into that
installation's ledger repository at its first round of the timer
(42 issues read, 36 requests on the page: none in progress, 3 waiting,
5 ended with no result, 28 done), as the same page built on a workstation
from the same records before the release, character for character in its
length. Not shown yet: the page changing when a request does.

**A gap seen on the first installation's page:** a request that is
carried out in parts stays `filed` itself, and the page lists it as
waiting for a Brief, which it is not: it waits for its parts, or is over
when they are. The row for such a request should say how its parts stand.

Not built: a link to the page in what cat tells people. The heat report
and the lineage graph were in this list as slice 6's; they are not being
built at all, and deliberately (kltm, 2026-12-15). Heat is entirely cat's,
for shaping what it does next, and is already built as pure functions over
the records; publishing it as a page would state the system's attention as
a fact of the ledger. Lineage is the connections themselves, stated once
and in one direction on every record, which an agent re-derives when it is
useful. `docs/slice-3-d3.md` has it.

## After stage C: three changes on the operator's word (2026-12-10)

kltm read the three choices this slice had made for him to overrule, and
answered each. His words are in the operations repository's notes; what
they changed here:

**1. Lightweight may search the web** (he: fine "for one-off searches",
"not a scraping effort"). Where the settings name a web search
(`web_search`: the provider and the organization secret that holds its
key), a run of a class marked `searches_the_web` is passed that key by
its secret's name, and the plan a model writes may hold up to two web
searches. Each returns at most three pages, read as the text the search
itself read of them (Tavily's `include_raw_content`, from its
documentation as read that day); a result with no text is left, since
what a search engine says of a page is not the page. No place crowds out
another: at most six articles, two encyclopedia articles, and four web
pages are kept. The two keyless places stay.

**2. The outside service's wrapper, as a faithful adaptor** (he: "allowing
as much as possible for people to see what happened over there", and
"grist for our own mill"). The job's id at the service is in the run's
status as soon as the service takes the job, in the Result, and in the
blackboard's reply. A part that comes after an outside run is given the
report itself (`document-of-N.md`) beside the record of the result, so
that a later run can work on what was returned. Not done: the identity
guard is not extended to the service's own record of the work; a match in
a transcript would contain a whole result on what may be a false alarm.

**3. Nobody is asked to do what the system can do** (he: "you are being
too conservative with costs"; the design is for what is "easy,
friction-free, low-noise, and low-effort for humans").

- A failed outside run is started again by the blackboard, once, like any
  other: `outside-job-failed` is on the list, and so are `unknown` and
  `not-recorded`. A run that reaches its time is started again once too.
- **A run that is started again picks up the job the earlier run left.**
  The blackboard reads the job from the earlier run's own status and gives
  it to the new run, when both were launched with the same Brief. The new
  run asks after it first: a job that finished is collected, one still
  under way is waited for, and only one that failed, was stopped, or is
  not known there is replaced. A late fault loses nothing and asks for
  nothing twice.
- **Only a person's stop ends a job at the service.** The blackboard says
  in the run's repository that a person stopped the run, before it ends
  the run's job; the workflow's last step tells the service to stop only
  when it finds that. A run that gives up waiting, reaches its time, or
  is found silent leaves its outside job as it is.
- **A go-ahead given when the installation has no room is kept**, not
  refused: the request is labelled `held`, the reply says nothing more is
  needed from anyone, and the blackboard starts the run when another ends
  (at once, in the handling in which it ends) or at the next tick.
- **`/retry` where nothing has run is a go-ahead** by another word.

Every refusal and every cause that is not started again was read against
the question "does this ask a person to do something the system could
do?". Left as they are, with the reason: `setup`, `quota`, and
`step-limit` need a person's change; `result-rejected` and `contained`
need a person's judgment; `killed` is someone's deliberate act. Three
refusals share one shape and are **not changed, for the operator's
view**: files given, a Brief filed, or a removal confirmed while a run is
in progress are refused and must be given again when it ends. The system
could keep each and enact it then.

**Shown live** on C-BRAIN's ledger at `v0.1.0-rc29` (2026-12-10, on the
host since 11:15 PST; `update` set the label `held` and wrote the
Lightweight class again as the release ships it). A request with a Brief
and no run was started by a retry (request 35). With the installation's
limit at two runs, three go-aheads given back to back started two runs and
kept the third (request 39: the reply says nothing more is needed, the
issue carries `held`); it was started 41 seconds after the first of the
other two ended, and ran to an accepted result with no one touching it.
**Found there:** it should have started when the first ended. For some
seconds after a run ends, GitHub's list of issues by label still names it,
so the blackboard counted the run that had just ended and waited for the
next one. The blackboard now leaves out a run it has itself just recorded
as ended (in the next release).

**The web search, shown live** at `v0.1.0-rc30` (request 40, the same
day, after the operator put the search's key in an organization secret and
the settings named it). The calling lines pass the search by its secret's
name. For a question the literature would not answer, the plan was one
web search; it found three pages; the answer's three findings each quote
one of them; the Result was accepted, and the run took 16 seconds.

**The outside service's changes, shown live** at `v0.1.0-rc30` (requests
41 and 42, the same day, on the operator's word for two jobs).

Request 41, one job at the service from start to end. Its Brief gave the
run 700 seconds, so a run gives the job up after 400. The first run took
the job (its status named the job at once), gave it up, and ended
`outside-job-failed`; its last step said the run was not stopped by a
person and left the job as it was. Eight seconds later the blackboard
started the run again by itself. The second run asked after the same job,
found it under way, waited, and gave it up too; that failure was final.
A run-again carried for a person started a third run, which picked the
same job up, waited for it, and collected a report of 26,483 characters.
The Result was accepted, and it and the blackboard's reply name the job.
No second job was asked of the service.

Request 42: a stop carried for a person while the job was under way. The
blackboard wrote its word in the run's repository and ended the run's
job; the run step was cancelled, and the last step found that word and
told the service to stop, which the service took.

Not shown live: the report given to a part that follows; a run that
reaches its time.

The live-check tools are now in this repository (`tests/live/as_cat.py`,
`tests/live/probe_cat.py`, `tests/mutate.py`): they were written again
each time in a scratch directory, which a restart of the workstation
cleared.

## Stage D, as planned: the VM runtime and Builder

Started 2026-12-10 (kltm: "start stage D"). This section is the plan as
it stood before anything was built: what was found and what was to be
built. What was built, reviewed, and shown follows it.

**Found, by reading and by probes that change nothing:**

- The runner image can be pulled with no credential (asked of the
  registry as anyone), so a machine needs none for it.
- C-BRAIN's cloud sign-in is the same registered application as the
  installation its code was carried from, and it has no resource group of
  its own named in its variables: its machines went into the other
  group's resource group, told apart by a name prefix and a tag.
- That resource group has a sweep, run by the earlier system, which
  deletes machines whose names begin `q-` (after the prefix) and end
  `-vm`. A machine named otherwise is not touched by it.
- The sign-in trusts a repository and branch by exact name. The workflow
  that creates machines will be in `cat-operations`, which the sign-in
  does not yet name. Adding it is a change in the cloud's directory, made
  by a person signed in there.
- The workstation's own cloud sign-in had lapsed, so what the sign-in
  already trusts and what it may do could not be read.
- A token minted for a repository lasts an hour. A run on a machine is
  held to under an hour until a machine can be given a new one.

**To be built:**

- **One workflow in `cat-operations`**, a few lines that call a reusable
  workflow of this repository at the release's tag, with four uses: create
  a machine for a run; look inside one that went quiet; delete one; list
  the machines, disks, and network interfaces of this installation. The
  blackboard dispatches it and holds no cloud right. Each use leaves a
  small file of fixed fields, which the blackboard reads when the
  workflow's run ends.
- **A machine** is named for its run and tagged for its installation, has
  no public address, and is given at its start: the run's id, the
  request's repository, a token for that repository alone, the image by
  digest, and the model's settings and key. It pulls the image, runs the
  same harness as every runtime, and stops. The blackboard has it deleted
  when the handshake has ended, and a sweep deletes one no record
  accounts for.
- **The token** is minted by the workflow from the blackboard App's key,
  held as a secret of `cat-operations` (the plan's section 10, confirmed
  "to start with").
- **Builder**: a product and replayable tests of it, or a failure report.
  Its engine is carried from the build agent of the system before the
  rewrite, on the machine.

**Needs from a person, for C-BRAIN:** a cloud sign-in on the workstation,
to read what the sign-in trusts; then one addition there, naming
`cat-operations`; and the blackboard App's key as a secret of
`cat-operations`. A machine costs money while it runs: the operator is
told before the first is created.

Because this runtime handles a cloud sign-in and a token on a machine, its
plan and code are put to an outside review before the first machine.

**Built so far (2026-12-10), tried in tests only; no machine has been
made.** This is the first form, before the review below; "After the
review" says what replaced it.

- **The settings name the cloud** (`cloud`: the resource group, the
  location, the network, the machine's size, a prefix for machine names,
  and a tag). No credential is in them.
- **A machine's name, its start data, and the reports** are made by the
  runner image (`cat-runner machine ...`), each held to its form. A machine
  is `cat-<prefix>-<run id>`; no other name is ever read as one of this
  installation's. The start data is one file of settings that only root
  reads on the machine, and a script that runs the image once, removes the
  file, and stops the machine. A value with a line end in it is refused,
  since it would be read as a second setting.
- **The reusable workflow** (`machines.yml`) has the four uses. It mints a
  token only for a repository of its own organization named like a
  request's (`r-NNNN`), whatever it is asked. A machine has no public
  address and no rule that lets anything in, and its disk and network
  interface are deleted with it. A look inside runs one fixed line on the
  machine and reads two lines of fixed form from what comes back.
- **`setup` writes the calling lines** into `cat-operations` where the
  settings name a cloud, and `check` says what they lack beside them: the
  sign-in's three ids as organization variables, and in `cat-operations`
  alone the id and the key of the App a run's token is minted from.
- **The blackboard** starts a run on the first of its class's runtimes the
  installation can start: a machine where the settings name a cloud. It
  asks the installation's workflow for the machine once, puts no workflow
  in the request's repository, and asks for the machine's deletion when
  the run has ended, however it ended. A run started again gets a machine
  of its own.

**Found once the operator had signed in to the cloud (2026-12-10), by
reading only:**

- The sign-in trusts two repositories by exact name, each on its `main`
  branch: the intake repository of the system before the rewrite, in each
  of two organizations. It does not name `cat-operations`.
- It may do anything in one resource group, and that group also holds the
  machines that two installations' cat services run on. So whatever can
  use the sign-in can delete a cat's host.
- GitHub names a workflow of this organization's repositories to the
  cloud with the owner's and the repository's numbers in the name (its
  form for repositories made after 2026-07-15; GitHub's OIDC reference,
  read that day).
- **The blackboard's App can write a workflow into any repository of its
  organization, `cat-operations` included.** If the cloud trusted
  `cat-operations`' `main` branch, as it trusted the earlier intake
  repository's, the App's key, which is on the installation's host, would
  be a way to the cloud. The plan's rule that the host holds no cloud
  right would hold in name only. The system before the rewrite had the
  same opening.

**So the trust is to be put in the workflow, not in the repository.**
GitHub can name to the cloud the reusable workflow a job runs
(`job_workflow_ref`), and the cloud can be told to trust that name. The
cloud then trusts the machines workflow of this repository at one ref,
whoever calls it and whatever else is pushed to the installation's
repository. For that to mean anything the workflow must do nothing with
cloud rights that its caller chooses: a machine's name is made by the
workflow's own lines from a run's id held to its form, never by a program
the caller names, and every command is given that name. What is left to a
holder of the App's key is to make, look into, delete, and list run
machines, named as run machines are.

**The outside review (2026-12-10).** The plan, the workflow, the code
that makes a machine's start data, and the blackboard's part were put to
an outside reviewer: two models, five groups of claims each, ten parts,
eleven minutes. The run is kept on the operator's workstation
(`20261210-124554-agy-stage-d-machines`). Each finding below was checked
against the code before it was taken.

| Finding | Raised by | Taken? |
|---|---|---|
| The trust in the workflow holds: a job whose steps its caller wrote is never named to the cloud as the trusted workflow, and no other repository can present the name | Both (from GitHub's documentation; neither ran it) | Stands. The first live run prints how its job is named |
| **The image the caller names writes into a directory the job then reads.** It can leave a link there in place of the report or the start data, and the job would follow it to a file of the runner's own: the cloud's cached sign-in, uploaded as the report, or given to a machine | Both | **Confirmed.** The image is held to this repository's own runner image, whatever is asked; what it leaves is used only if it is a plain file; it is run with no network and nothing it can write but that directory |
| **Another installation's machines can be named.** Two installations share one sign-in and resource group here, and the prefix that names an installation's machines was the caller's to give | First model | **Confirmed.** A machine is named by the number GitHub gives the calling organization, which the caller cannot choose; the prefix and the tag are no longer settings |
| **The network was the caller's to name,** so a run machine could be put in the network a host is in; and the workflow made any network asked for | Both | **Confirmed.** The network is the installation's own, named by the workflow from the same number, and made by it once |
| **"Nothing can connect in" was wrong.** With no rule added, the cloud's own default still lets every machine of a network reach every other | Both | **Confirmed.** The run machines' network refuses every connection in, at the network, and a machine has no rule set of its own (one was also left behind at each deletion) |
| The start data, which holds the token and the model's key, stayed on the runner when the machine could not be made | Both | Confirmed. It is removed however the step ends |
| The blackboard kept "this run's machine is to be deleted" only in memory: lost if the service stops, if the handling fails, or if the next run's launch fails; not asked at all for a run stopped before its launch was pinned; and a deletion that could not be asked for was not asked again | Both | Confirmed. The asking is made in every case the handling ends, without the pin, and before a run that is started again gets its machine; **the sweep is what makes it certain, and is built before any machine is made** |
| "Asked once" looked only at the fifty newest runs of the installation's workflow, and a use asked for a moment ago may not be listed yet | Both | Confirmed, and harmless where it happens: a second create finds the machine and makes nothing, a second delete finds none. The blackboard also remembers what it asked while it runs |
| The request's repository and the run's id were given separately and need not have agreed | Second model | Confirmed. The repository is no longer given: it is the run's own, by its id |
| The size of a machine and where it is made are the caller's to give | Second model | Location: taken (the resource group's own). Size: left; a holder of the App's key can ask for a large machine. A limit on that is the cloud's to set |
| The organization's name was compared by exact case; the sign-in's ids were not held to a form; a look's output with other line ends was not read; create and delete of one run could overlap; `setup` did not say what name the cloud must trust | Either | Each taken |
| A key with a space at its end would be changed by trimming | First model | Not taken: a key read from a file ends in a line end far more often than a key ends in a space |
| What a machine is given at its start can be read by any process on it through the cloud's metadata address | First model (not checked by it) | Not settled here. On a run machine the one process is the run's own, which is given the same things. It is looked at again with Builder, whose engine runs code a model wrote |

**After the review (2026-12-10), built and tried in tests and by running
the workflow's own lines on a workstation; no machine has been made and
nothing in the cloud has been changed:**

- **The settings name less** (`cloud`: the provider, the resource group,
  and the machine's size). The prefix, the tag, the network, and the
  location are gone from them.
- **A machine is `cat-o<number>-<run id>`**, where the number is the one
  GitHub gives the calling organization (`github.repository_owner_id`). A
  caller cannot choose it, so one installation cannot name another's
  machines, and no other system's machine has such a name. Its tag is
  `cat-core=o<number>`, and the list is of machines with that tag and such
  a name.
- **The network is `cat-o<number>-runs`**, made by the workflow the first
  time a machine is, in the resource group's own place. A rule set is made
  first and put on its one subnet: it refuses every connection in, from
  the network's own machines too. A machine has no public address and no
  rule set of its own. Two creations at once may both try to make the
  network; the one that loses waits and finds it made.
- **The request's repository is the run's own**: for the run `r-0041-02`
  it is `r-0041` of the calling organization. It is not given.
- **The image is held to this repository's own runner image.** The
  workflow reads from its own sign-in token which workflow it is
  (`job_workflow_ref`), and refuses an image that is not
  `ghcr.io/<this repository>-runner` by digest. Each time the image is run
  it has no network, cannot write anything but one directory, and has no
  privilege; what it leaves there (the start data, the report) is used
  only if it is a plain file.
- **The start data is removed however the step ends** (a `trap`).
- **Found by running the workflow's lines against a locally built
  image:** the image's entry point is `cat-runner` itself, so the first
  form, which wrote the word again, would have failed at its first use,
  on the runner and on the machine. Both now name the entry point
  themselves.
- **The blackboard asks for a machine's deletion in every case a handling
  ends**, also when the handling fails; for a run that ended before its
  launch was pinned (the envelope in the request's repository says where
  it ran); and before a run that is started again gets its machine. It
  remembers what it asked while it runs, since a use asked for a moment
  ago may not be listed yet.
- **The sweep.** While there is reason (a machine was asked for or deleted
  since the last list, the last list named a machine, or it could not be
  read), the blackboard asks for a list at most every thirty minutes, and
  six hours after one that failed. It reads the list's report from what
  the workflow's run kept, and asks for the deletion of each machine whose
  run is not the one in progress on its request. A machine made longer
  ago than a run's time limit and half an hour is no run's, whatever can
  be read. An installation whose runs are not on machines is never
  listed.
- **A run on a machine that says nothing is looked into.** Once its last
  word (a reply about it, or its own status) is older than the settings'
  silence limit, a look is asked for, at most every fifteen minutes. A
  look made since that word that finds the machine gone, stopped, or
  without the run's process ends the run as `not-recorded`, which is
  started again once. A look that could not see inside decides nothing.
- **`cat-install cloud-trust`** prints what the cloud's directory must be
  told to trust (the issuer, the subject, and the audience), and refuses
  while the repository's jobs are not yet named by the workflow they run.

**The second outside review (2026-12-10), of the rework.** Two models,
four groups of claims each, eight parts, fourteen minutes; the run is
kept on the operator's workstation (`20261210-133754-agy-stage-d-rework`).
Both models found that the workflow's trust holds as written: no input a
caller controls reaches a command, a query, or a name in a way that widens
what the cloud's rights are used on; the image check has no gap; and the
image, as it is run, cannot read the runner's cloud sign-in. Each finding
below was tried against the code, and where it could be, by running
something.

| Finding | Raised by | Taken? |
|---|---|---|
| The sweep looked at the fifty newest runs of every workflow in `cat-operations`. Enough runs of other workflows, and a service started again, and it would see no machine ever asked for and stop | Both | **Confirmed.** The machines workflow's own runs are listed, a hundred of them, and the tests' ledger is held to the same numbers |
| A request that cannot be read, with a machine whose age the cloud did not give, was never swept | Second model | **Confirmed.** A request the ledger does not have accounts for nothing. One that stays unreadable is given as long as a run may take, counted from the first time, and then its machine is deleted |
| What a workflow's run left was fetched again at every round of the timer when it was nothing usable | First model | Confirmed. It is read once |
| An archive that is not one, or does not unpack as it says, stopped the watch of its run with an error | Second model | Confirmed. It is nothing left; and a report that cannot be fetched is noted, and the run is still watched |
| A machine slow to start was ended at the silence limit without a look; and the look took no account of whether the machine's own start was over | Both | Taken. A run still launching on a machine is looked into before it is given up: one found still starting is given time, one that cannot be looked into is given the silence twice over, one found gone is ended at once. A look that finds no process of the run on a machine still starting says the machine is there |
| *(found in working through the two above)* The workflow said a machine was gone whenever the cloud's tool failed, for whatever reason | — | **Taken.** Gone is said only when the cloud says the machine is not found. A look that got no answer says nothing; a creation or a deletion that got none fails, and is asked for again |
| A list given a run's id would wait in that run's line and not in the lists'; a resource group's name beginning with a hyphen would be read as an option; a failed request for the job's own token gave an unreadable error | Second model | Each taken |
| The look's lines were not found when the tool's JSON put them first in the message | First model | Not so for the tool's real output, which the tests already held; the reading now understands the JSON itself all the same |
| The exit trap does not run when the job is cancelled | First model (the other two parts that tried it found that it does) | **Not so.** Tried: bash runs the exit trap on a termination signal and on an interrupt |
| Making the rule again fails once it exists, so a failure between the rule and the network would stop every later creation | Second model | **Not so.** Read in the tool's own source: making a rule is a create-or-replace |
| An archive member that says it is small and unpacks large would exhaust memory | First model | **Not so.** Tried: no more is unpacked than the member says, and the archive is then refused |
| A run whose Result awaits a person's verdict would be ended when its machine stops | First model | Not so: there is no such state. A run in progress is launching or running, and a run on a job is ended the same way when its job ends with no Result |
| The run's status carries the machine's clock and the look GitHub's, so an old look could be taken for a new one | Both | Not taken. A look is asked for only after ten minutes of silence, and a look that found the process gone cannot be followed by a word from that process; what could mislead was a wrong "gone", which the row above closes |
| The service started again between asking for a list and GitHub listing it asks for a second | Second model | Left: one list more |
| A deletion that fails every time is asked for again at each list, with nothing that stops it | Second model, as a question | Left, and known: it is in the service's log each time. Nothing tells a person yet |
| The list reads every machine of the resource group before it keeps its own; the subnet has room for 251 machines | First model | Left: nothing of the others is kept or shown, and an installation runs a few machines at once |

**The choices these make:**

- A list costs a short run of the workflow. Lists are asked for only while
  a machine may be left, so their number follows the number of runs on
  machines, not the clock.
- A machine that has stopped itself still costs money until it is deleted
  (the cloud bills a stopped machine that is not deallocated), which is
  why the deletion is asked for at once and the sweep is the second way.
- The uses for one run wait for each other (one at a time), so a deletion
  never runs beside the creation it follows. GitHub keeps one waiting use
  for a run and drops an older waiting one; a dropped deletion is found
  by the sweep.

**Released as `v0.1.0-rc31`, and on C-BRAIN's host since 2026-12-10,
14:08 PST.** The installation's settings name the cloud; `setup` wrote the
calling lines into its `cat-operations` and set how that repository's jobs
are named to the cloud. No class of the installation names a machine, so
no run changed. The branch `machines` of this repository was made at the
release's commit. **Once a cloud's directory trusts that branch, a push to
it changes what runs with the cloud's rights: it is moved only on the
operator's word, and only when the machines workflow changes.**

**Shown live so far (one trial use, before any trust exists):** a `look`
for a run long ended, dispatched by hand. On GitHub's runner the form
checks, the naming, the reading of the job's own token, the holding of the
image to this repository's own, and the pull of the image all passed. The
job was named to the cloud exactly as `cat-install cloud-trust` prints,
with the organization's and the repository's numbers and the workflow's
name and branch; and the cloud's directory refused the sign-in for that
name, since nothing there trusts it yet. So a job of `cat-operations`
cannot sign in today by the trust the earlier system left.

**Found in the cloud, reading only, and not closed by this stage:** the
sign-in's application still trusts the `main` branch of the earlier
system's intake repository in the same organization. That repository is
archived, and the blackboard's App may change every repository's settings
(GitHub's reference: updating a repository, which un-archives one, needs
the administration permission, which an installation's token can carry).
While that entry stood, the App's key was still a way to the cloud. **The
operator removed it on 2026-12-10**, after the machine runtime was shown:
for this installation's organization the application now trusts the
machines workflow and nothing else.

**Shown live, once the operator had added the entry to the cloud's
directory (2026-12-10, 14:40 PST):** a `list`, dispatched by hand. The job
signed in to the cloud by the workflow's own name, listed the
installation's machines (none), and left its report. **Found by it:** the
blackboard could not fetch the report: GitHub answers 415 to a request
for a run's archive that asks for a file, which is what the library's
download call sends. The service's log said so within a minute
(`sweep-failed`). Fixed in `v0.1.0-rc33`: the archive's address is asked
for as any other answer and fetched with no credential, and a list whose
report cannot be fetched is noted and asked for again later, like one
that could not be read. The fixed adapter read the real report from
GitHub: no machines.

**On C-BRAIN's host at `v0.1.0-rc33` since 14:46 PST**, the service reads
that list's report at each round: the failed sweeps in its log, four of
them a minute and a half apart, end with the restart, and none follows.

**The trust is in the workflow, shown both ways (14:53 PST).** With the
entry in the cloud's directory, the machines workflow's job signs in. A
second workflow was put into `cat-operations` for one run, with the same
right to ask GitHub for a token and the same sign-in ids, and no call of
the machines workflow: GitHub named its job by its own file
(`...:job_workflow_ref:<organization>/cat-operations/.github/workflows/trust-check.yml@refs/heads/main`),
and the cloud's directory refused it. So what can write to
`cat-operations` cannot sign in to the cloud by writing a workflow there.
The file was removed after the run.

**The first machines (request 43, 2026-12-10, 15:04 to 15:30 PST).** The
operator put the blackboard App's id and key beside the calling lines,
and a test class (`OnAMachine`) was run. What happened, all of it by the
system with nobody acting:

| When (PST) | What |
|---|---|
| 15:04 | The go-ahead. The blackboard recorded the launch and asked for the machine; the workflow minted a token for the request's repository, made the network with its rule (the first time), and asked the cloud for the machine. On GitHub's runner every step passed at its first real use |
| 15:05 | The machine was there: named for the organization's number and the run, no public address, in the installation's own network, whose one rule refuses every connection in |
| 15:11 | The sweep asked for a list, since a machine had been asked for; the machine was its run's, and was left |
| 15:14 | Ten minutes with no word from the run: the blackboard asked for a look. It found the machine there and stopped |
| 15:16 | The run was ended as `did-not-start`, its machine's deletion asked for, and the run started again once, on a machine of its own |
| 15:16 to 15:17 | The first machine was deleted, with its disk and its network interface: nothing of it was left in the resource group |
| 15:27 to 15:30 | The same for the second run: a look, the end (final, since it had been started again once), the deletion. No machine was left; the network and its rule stay, as they are meant to |

**Why the run did not start, found by looking inside the second machine
while it was up:** it could not reach the Internet. The package archive
timed out, so the container tool was never installed, and the machine's
script ended and stopped it. The cloud now makes a new network's subnet
with no way out for machines that have no address of their own (Microsoft
Learn, "Default outbound access in Azure", updated 2026-09-10: "For the
API released after March 31, 2026, new virtual networks default to using
private subnets"); the earlier system's network is older and has one.
Neither outside review, nor the author, nor any test asked how a machine
with no address reaches anything.

**The fix (`d6f17ec`; on the branch the cloud trusts since 15:33 PST, on
the operator's word):** the workflow gives the run machines' subnet the
cloud's own way out for machines with no address, and then looks again,
before any machine is made, for the subnet's rule set and for the rule
that refuses every connection in. Microsoft recommends a NAT gateway
instead, which costs money for as long as it exists whether or not a
machine does; the way out taken here is the one the earlier system's
sixty-nine runs on machines used. The operator (2026-12-10): "I am
neutral as long as this works for now. Machines we start do need to be
able to reach the web on their own."

**A run on a machine that did its work (request 44, 15:33 to 15:38
PST).** The same test class again:

| When (PST) | What |
|---|---|
| 15:33:36 | The go-ahead; the launch recorded |
| 15:33:57 | The machine asked for. The workflow gave the subnet its way out, found the rule still in place, and asked the cloud for the machine |
| 15:36:25 | The run reported that it had started: the machine had installed the container tool, pulled the release's image by its digest, and started the run's process |
| 15:36:46 | Its Result was accepted: form, receipts, manifest, the identity guard, and the conformance reading all passed |
| 15:36:55 | The machine's deletion asked for, nine seconds later |
| by 15:38 | No machine, disk, or interface left |

So two minutes and fifty seconds from the go-ahead to a run at work on a
machine of its own, and a machine for about four minutes in all.

**Line 2 of what the slice must show is shown**: a run on a machine is
created, looked into (request 43), and deleted, with no cloud right on the
host; and a run on a machine did its work and was accepted (request 44).

**A machine deleted from outside in the middle of its run (request 45,
15:38 to 16:10 PST).** A second test class, which waits ten minutes
before it works:

| When (PST) | What |
|---|---|
| 15:41:53 | The run at work on its machine |
| 15:43:00 | The machine deleted from outside, by hand, through the installation's own workflow |
| 15:53:04 | Eleven minutes after the run's last word, the blackboard asked for a look. It found no machine |
| 15:54:18 | The run ended as `not-recorded` |
| 15:54:25 | Started again by the blackboard, on a machine of its own; at work there by 15:57:12 |
| 16:07:19 | The second run's Result sent back once by the conformance reading; the run, still on its machine, answered |
| 16:09:00 | The answer rejected: `result-rejected`, which is final |
| 16:09:10 | The machine's deletion asked for; nothing left a minute later |

Everything of the machine's handling did what it should, with nobody
acting after the deletion: the look, the end, the restart on a new
machine, the handshake held with a run on a machine, the deletion. The
rejection is of the test class's own content: its "first sentence" of
that page is the page's navigation text, which the conformance reading
accepted in request 44 and refused twice here. That the same content
passes one reading and fails another is the reading's own variance, seen
before with jobs; it is not of this stage.

The two test classes were taken out of the installation's runner classes
after the trials; they are kept in `tests/live/classes`.

**Stage D's runtime is shown.** The Builder class and its engine follow.

## Stage D, continued: Builder

Started 2026-12-10, on the operator's word for this design: a run returns a
product whose tests pass, or a failure report; the tests are written from
the Brief before any building, by a step that sees nothing of what is
built; the blackboard has the tests run again in a job that holds no key
before it accepts either; the builder's commands cannot read the run's
token, the model's key, or the machine's start data. The operator added:
"builder products are more than free to reach out into the internet", so
the network is open to the builder's commands, to the product, and to its
tests wherever they are run.

**A class that builds says so** (`builds: true` in its definition). The
class shipped is `Builder`: engine `builder`, on a cloud machine, fifty
minutes unless the Brief names a time.

**What a run does, in order** (`runner/.../harness.py`, `_build`):

| Step | What | Where it is kept |
|---|---|---|
| The tests | A model is shown the Brief (its task, its context, what was given with the request, its kits) and nothing else, and writes at most twelve tests: each a command run in the product's directory and the exit it must end with, and the files the commands use | `runs/<run>/tests/tests.yaml`, `runs/<run>/tests/files/` |
| Their soundness | The tests are run on an empty directory. One that passes there checks nothing (a command that must end with 2 does, when the program it names is not there): such tests are written again once, and any that still pass are left out | The run's log |
| The first push | The tests, before anything is built | A commit of its own |
| The building | An agent (Deep Agents, carried from the build agent of the system before this one) with file tools and a shell works in one directory until the tests pass, at most four times round, or until half the run's time is used | The workshop, on the machine |
| The run's own check | The tests are run on a copy of the product, with the tests' files laid into the copy from the harness's own memory, in an interpreter's environment made again for it, so that nothing is installed that the product's `requirements.txt` does not name | |
| The Result | The product's files (`runs/<run>/product/`), the tests by checksum, how each test ended, and, when they do not all pass, a failure report: what was tried, where it stopped, the failing tests with the end of what they printed, and what would be needed | One commit |
| The wait | For the blackboard's verdict; and one answer if the work is sent back | |

**What the blackboard does with it** (`rules/.../blackboard.py`):

- It holds the tests at the Result's commit to be the ones first pushed:
  first pushed in an earlier commit, and each test and each file of that
  first push still there unchanged. Tests may be added with an answer;
  none may be changed or left out.
- It asks for the tests to be run again: a workflow of the request's
  repository (`replay.yml`, placed there at launch, calling this
  repository's own at the release's tag), which is given no secret, checks
  the repository out at the Result's commit, and runs
  `cat-runner replay` in the runner image. The blackboard runs nothing a
  run built. It reads the report the job leaves, which has fixed fields
  only, and takes it only when it is of that run, that commit, and those
  tests. A replay that left nothing is asked for again, three times in all.
- It decides from the replay, not from what the run said:

| The run returned | Run again, the tests | Then |
|---|---|---|
| A product | all pass | The conformance reading, which for a product is also shown what each test checks and may say that the Brief asks for something no test checks; then accepted |
| A product | some fail, or could not be prepared | Sent back once; rejected the second time |
| A failure report | some fail | The report is right: the run ends `failed`, cause `tests-not-passed`, with the failing tests named. It is not started again by the blackboard: the report is for a person, or cat, to read first |
| A failure report | all pass | Sent back once: the run tries its tests again and returns the product if they pass |

- A reading that the tests miss something sends the work back; the run has
  tests added (none changed), builds to them, and returns both together.

**The builder's commands are run apart from the harness**
(`runner/.../workshop.py`). The harness is root in its container and holds
the token and the key in its own memory; it takes them out of its
environment before the work starts. A command is run as another user, who
owns one directory, with an environment that names nothing the run was
given. The agent's file tools are commands too (Deep Agents' own base
class for a sandbox, of which only "run a command" is written here), and
the harness never opens a path in that directory itself: it puts files
there, reads them, and takes the product by commands run as that user, so
a link left there leads it nowhere. The product is plain files only, at
most 300 and five megabytes.

**On a machine, the cloud's addresses for the machine's own data are
closed to containers** (`machine.py`): the start script puts a rule before
Docker's own that refuses everything to the metadata address and
everything but the name service to the cloud's agent address, and starts
no run when it could not. The harness tries the addresses itself and
builds nothing unless each refuses it at once. This settles what the first outside review of the
machines left open.

**Found by trying, before any release:**

| Found | By | What was done |
|---|---|---|
| A test can pass with no product at all | A unit test whose own example did | The soundness step above |
| What a test writes into the product's directory would be returned as the product | A unit test | Tests are run on a copy |
| Tests added after a Result was sent back, pushed by themselves, were taken by the blackboard for the run's answer | A test of the blackboard and the harness together | They are pushed with the answer |
| A command that ended while something it started held its output open would have been waited on until its time was up | Reading | It is waited on a moment and no more, and what it started is ended |
| cat could not say where a product is or what it was held to | Reading | cat's reading of a result gives a product's files, their address, and what each test checks, and says that nobody has looked at it |
| The agent's packages need a newer model adapter than the earlier system used | The lock | Deep Agents stays at the earlier system's version; the adapter is one that works with the model package already here |

**Tried with the installation's real model, in the image built locally,
with no repository and no machine** (`tests/live/try_builder.py`): a small
program (tests in 14 seconds, built in 14, 2 of 2 passing and passing again
on the product alone; a third test, of the exit for a missing file, passed
with nothing built and was left out, which is what led to writing such
tests again); and a static page whose JavaScript asks a public service for
a Gene Ontology term (four tests, three of which drive the page's script
under Node with a stand-in for the page; built in 30 seconds; the script
matches what the service really returns). In the image the builder's user
could not read the harness's environment, its memory, or its files, nor
write outside its directory.

**The outside review (2026-12-10), before any release.** The separation
of a builder's commands from the run's credentials, the tests' keeping,
the replay, and the blackboard's verdicts were put to an outside reviewer:
two models, five groups of claims each, ten parts, seventeen minutes. The
run is kept on the operator's workstation
(`20261210-173735-agy-builder-stage-d`). Each finding was checked against
the code before it was taken.

| Finding | Raised by | Taken? |
|---|---|---|
| A builder's command cannot read the harness's environment, memory, or files, and every tool of the agent reaches the file system through the workshop | Both (one ran it) | Stands |
| **The tests' runs had no share of the run's time.** Twelve tests of up to five minutes each, and the installing, could run past the hour a machine's token lasts; and the last wait for a verdict could end at once | Both | **Confirmed.** One run of the tests has a tenth of the run's time, and each test what is left of it; the building has half, an answer may build until three quarters are used; the wait for a verdict is four minutes at least |
| **What a helper of the workshop prints was read too trustingly.** Something a command left running can write into a helper's output: the harness could be stopped by it, or handed a product's file named with a step up out of the product's directory | Both | **Confirmed.** What is read is held to its form, and a product's file to a plain path under its directory, a second time, by the harness |
| A test's file below the one directory would take another's place by its name where the tests are laid out | Second model (ran it) | **Confirmed.** The contract holds a test's file to a plain name there, and the tests are not read when two files share one |
| Tests could be put before the first ones, and would then be run before them; tests could be added with a first Result; tests first pushed together with a Result passed the "pushed before" check at the second push | Second model | **Confirmed**, each. The first-pushed tests stay first and in their order; tests are added only with an answer to a Result that was sent back; and the tests' first push is one made when no Result was there |
| The check of the cloud's addresses took a connection that only ran out of time for closed, and tried one port of the agent's address | Both | Taken. The start script refuses connections where it dropped them, so that closed is told at once; a connection that runs out of time says nothing, and nothing is built; both ports are tried. Tried in a container with a firewall of its own |
| A replay that never leaves a usable report left the Result to the run's time | First model | Taken. After three, the Result fails a check of its own (`builder.replay-not-made`) |
| The container has no init process, so what a command left behind is never reaped | First model | Taken (`--init`, on the machine and in the replay) |
| The framework's own files (a tool's result too large to hold) went to the root of the file system, where the workshop's user cannot write | Second model; found here the same hour | Taken: they have a place beside the product |
| A file tool given a path written another way could be told a failed write succeeded | Second model | Taken |
| A report of failure is taken for right when the replay could not prepare the product | Second model | **Not taken.** A product whose packages cannot be installed has failed in just that way; sent back, it would end as a rejected Result and not as what it is |
| A holder of the run's token could rewrite the repository's history, and so the first push of the tests | Both | Not taken. The token's holder is the harness, which wrote the tests; a builder's command never holds it. A record of the tests' first commit kept by the blackboard, apart from the repository, would close it, and is not built |
| A run stopped by its step limit is reported as `tests-not-passed` | First model | Not taken: that is how it ended, and the report says where it stopped |
| A model that cannot be asked for the reading leaves the Result undecided for ever | Second model | **Not so**: the timer's pass decides it. The handler that hears of a replay's end no longer lets such an error stop the watch that follows it |
| Docker gives a container a public name service in place of the machine's | First model; the second says the opposite | Not settled, and nothing rests on it: both are open to a container |
| No rule for IPv6 | First model | Not taken: the cloud's addresses for a machine's data have none (the second model, from the cloud's documentation) |

**Released as `v0.1.0-rc34`, and on C-BRAIN's host since 2026-12-10, 18:18
PST.** `update` wrote `Builder.yaml` into the installation's runner
classes. The blackboard's pass over a week of the ledger at its start took
four minutes and three quarters; `check` says the service has not listed
what arrived until that pass is over.

**The first run on a machine (request 46, 18:24 to 18:31 PST).** A static
page that looks a Gene Ontology term up at a public service:

| When (PST) | What |
|---|---|
| 18:24:05 | The go-ahead; the launch recorded, with the lines that run the tests again placed in the request's repository |
| 18:24:27 | The machine asked for |
| 18:27:07 | The run at work on its machine: the cloud's addresses refused it, and its commands were run as their own user |
| 18:27:50 | Four tests pushed, in a commit of their own |
| 18:29:45 | The Result pushed: the product, each test passing |
| 18:29 to 18:31 | The tests run again in a job of the request's repository, which held no key; every one passed |
| 18:31:01 | Accepted: form, manifest, the tests, the conformance reading. The machine's deletion asked for; nothing was left |

So seven minutes from the go-ahead to an accepted product, and every part
of the system did what it was built to do.

**And the product should not have been accepted.** Among its files were a
`pyproject.toml`, a `requirements.txt` holding `-e .`, and three Python
files, none of which a page needs. Read:

- One of the tests was itself wrong. Its script (Python, starting Node)
  read an argument that Node never sets, so no page could pass it.
- The builder cannot change a test, and had no way to say that one is
  wrong. It made the tests pass by changing what they run in: installed
  as a package through `requirements.txt`, the product put a program
  named `node` before the real one and changed how Python starts a
  program.
- The replay installs what `requirements.txt` names, as it must, so the
  same change was made there, and the tests passed again. The reading saw
  only the files' names.

Neither outside review nor the author asked what a builder does with a
test that cannot pass. Three changes, in `v0.1.0-rc35`:

- **A product's `requirements.txt` names packages and nothing else.** A
  line that installs from a path or an address, or gives the installer an
  option, is refused, and nothing is installed; the packages are handed to
  the installer by name.
- **A builder can object to a test, and someone else decides.** It says
  which test is itself wrong, and why. A reading that is not the
  builder's is shown the Brief, the test with its files, what the test
  printed, and the objection, and upholds it only for a fault in the test
  itself, never because the test is hard. Not upheld, the builder is told
  to build to the test. Upheld, the run ends with the cause
  `tests-unsound`, with the product as it stands and the report; the
  blackboard has the tests run again as for any report of failure, and
  then starts the run again by itself, once. The second run writes its
  tests afresh, told in fixed words how the first ended. No test is ever
  changed.
- **The one who writes the tests is told to write a test in the language
  of what it tests**, and not to have a script of one start the other's
  interpreter; and the builder is told that nothing in a product may
  change how its tests are run.

Tried before the release, in the image built locally, with the real model
and the very tests of request 46: the builder objected to the wrong test
in its own words ("the harness script reads JSON from `process.argv[2]`
... no static page implementation can affect this"), the hearing upheld
it, and what came back was the page's two files and a report with the
cause `tests-unsound`.

**Released as `v0.1.0-rc35`, on C-BRAIN's host since 19:23 PST. The
second run on a machine (request 47, 19:24 to 19:31 PST)**, the same task:
four tests, each a Node script this time; the product `index.html` and
`app.js` and nothing else; the tests run again in the request's
repository's job; accepted; the machine deleted. Seven minutes.

**And the page did not work.** Opened in a browser on the operator's
workstation, it showed nothing, whatever was typed. Its script set the
result's text and on the next line emptied the result (`innerHTML = ''`).
The tests had run the script under Node against a stand-in for a page, in
which those are two unrelated properties; in a browser the second undoes
the first. The product passed its tests honestly, and the tests could not
have told. "No browser" was a limit of this version as it was designed,
and the first page built showed that a page cannot be held to tests
without one.

**So the image has a browser (`v0.1.0-rc36`).** Chromium with no window,
driven from Python by Playwright, in the runner image, where the builder's
user can run it. Playwright is the image's own Python's, apart from the
harness's packages, and a workshop's environment is made to see it. The
one who writes the tests is told that a test of a page opens the page in
the browser and uses it as a person would, and never runs a page's script
against a stand-in; that it may stand in for a public service
(`page.route`) to make an outcome sure, and makes one test against the
real one. The builder is told to look at its page in the browser before it
calls it done. The image is 1.18 gigabytes with it.

Tried in the image built locally: as the builder's user the browser opened
request 47's page and read the same empty result; and with the real model
and the same task, five tests were written, four of which drive the page
in the browser (one against the public service itself), the product passed
them and passed again alone, and the page, opened in a browser on the
workstation, showed the term for a known id and a plain message for the
other two.

**Released as `v0.1.0-rc36`, on C-BRAIN's host since 19:52 PST. The third
run on a machine (request 48, 19:53 to 20:01 PST)**, the same task:

| When (PST) | What |
|---|---|
| 19:53:46 | The go-ahead |
| 19:54:07 | The machine asked for (the image is now 1.18 gigabytes; the run was at work 2 minutes 46 seconds later, as before) |
| 19:56:53 | The run at work |
| 19:58:01 | Five tests pushed: one of the files, three that drive the page in the browser with a stand-in for the service, one against the service itself |
| 19:58:41 | The Result pushed: `index.html` and `app.js`, every test passing |
| 19:59 to 20:00 | The tests run again in the request's repository's job, browser and all; every one passed |
| 20:00:58 | Accepted |
| 20:01:12 | The machine's deletion; nothing was left a minute later |

Opened in a browser on the operator's workstation (`tests/live/look_at_page.sh`),
the page showed the term's name and definition for a known id, fetched
from the public service; a plain message for text that is not an id; and
a plain message for an id the service does not know.

**Line 1 of what the slice must show is shown for Builder**, on the one
runtime it supports, at the third run. What the three runs were:

| Run | Release | The system's parts | The product |
|---|---|---|---|
| Request 46 | `rc34` | All worked | Accepted, and wrong: it had changed how its tests ran, to pass a test that was itself wrong |
| Request 47 | `rc35` | All worked | Accepted, and wrong: honest tests, on a stand-in for a page, passed by a page that shows nothing |
| Request 48 | `rc36` | All worked | Accepted, and right, as far as a person looking at it can tell |

Each of the first two faults was in what the design left out, not in what
was built, and each was found only by reading what a run returned. Not
yet seen live: a builder's objection upheld and the run started again
(tried with the real model in the image, and in the tests of the
blackboard with the harness); a product sent back; a report of failure
found right.

**What the operator asked for next (2026-12-10, evening):** "no npm/js
and/or no python are pretty deep issues in this day and age. It looks like
the 'Not built' issues still need to be addressed." Python, with packages
from its public index, and JavaScript under Node were there; npm packages
were not. Three things, in `v0.1.0-rc37`:

- **npm packages.** The image has Node.js 24 with npm, taken from Node's
  own image by digest. A product's `package.json` may name packages of the
  public registry under its dependencies, each by a version or a range,
  and nothing else: a path, an address, a git repository, another name for
  a package, `overrides`, and `workspaces` are refused. They are installed
  before the tests wherever the tests are run, as the Python packages are:
  with no package's install script run, from the public registry whatever
  the product's own settings say, without its lock file, and into a
  `node_modules` made again each time. A page built from sources by a tool
  keeps what the tool made among its files: nothing is built when the
  tests are run.
- **A failed build's report can be read.** When a run's report that its
  product does not pass is found right, the blackboard's reply pins what
  the run returned, as a report and not a result (a pin of its own kind).
  A caller reads it as pinned; cat's reading of a result then gives what
  the run says it tried, where it stopped, what would be needed, how each
  test ended, and where the product as it stands is, as the run's own
  account.
- **A page is looked at.** The builder has a tool that takes a picture of
  its page as the browser shows it on opening and has the model say what
  a person sees and what looks wrong. The harness keeps such a picture
  with the Result (`looks/index.png`), which the acceptance pin vouches
  for and cat gives the address of. Nothing is decided from a picture.

Tried in parts before the release, and each product read: in the image as
the builder's user, an npm package installed, the product's own install
script not run, its settings file naming another registry not used, and a
dependency on a path refused (found there: npm refuses one empty file for
two of its settings, which a stand-in had not shown); with the real
model, a Node program that needs an npm package (right when run by hand),
and the page four times. Two of those four first met a test that was
itself wrong, both in how the test called the browser's driver, and each
time the builder objected and was upheld; the one who writes tests is now
given the driver's calls as they are written, and the two trials after
that passed, each page right when opened in a browser, and each looked at
by its builder first.

**Released as `v0.1.0-rc37`, on C-BRAIN's host since 21:04 PST. Two runs
on machines at once (requests 49 and 50, 21:05 to 21:13 PST)**, each seven
minutes from its go-ahead, each accepted, no machine left:

| Request | What was asked | What came back, read and tried |
|---|---|---|
| 49 | A Node program that turns a YAML file into CSV, with the `yaml` package from npm | `tocsv.mjs` and a `package.json` naming `yaml` and nothing else; five tests, each a Node script; the replay's job installed the package and passed. Run by hand in the image: right, quoting included, and exit 2 for a file that is not there |
| 50 | The page of requests 46 to 48 | `index.html` and `app.js`; five tests, four driving the page in the browser, one against the public service; a picture of the page in `looks/`, which the acceptance pin vouches for and a caller is given the address of. Opened in a browser on the workstation: right for all three inputs |

Not seen live: a failed build's report read by cat (it is in the tests of
the blackboard with the harness, through cat's own tool); an objection
upheld and the run started again (seen twice with the real model in the
image); a product sent back.

**Also in this release:**

- The runner image is built from the repository's lock, so a run has the
  packages the tests ran with. It grew from 148 to 364 megabytes with the
  agent's packages and Node.js.
- A Brief that names no time has its class's time; before, it had the
  installation's most. cat names no time unless a person asked for one
  (it named fifteen minutes always).
- cat is not told of a class that runs only on a machine where the
  installation names no cloud.

**Limits of this version, known:**

- A page is tried in a browser with no window by tests; its builder has it
  looked at, and a picture is kept; the blackboard decides nothing from
  how it appears.
- Python and Node.js, with packages from their public indexes. A package
  that must run its own install script, or comes from anywhere else, is
  not to be had.
- A run on a machine is held to under an hour, the life of its token.
- The tests and the product are run as one user while the tests run, so a
  product written to do so could change a test's file as it runs. It could
  not change what is pushed.
- The product's files are not read at the hazard checkpoint; the Result's
  own text is.
