# Slice 2: the blackboard acts, for one path

What the slice must show is at the end. It is built in stages, each ending
in something that runs.

| Stage | Builds | Ends when | State |
|---|---|---|---|
| A | The state table as data; the typed input and the reply as markers; the blackboard's handling of every input, against a ledger that is faked | A test walks every input in every state and none ends outside the table; the main path runs end to end with no network | Shown: the 56 cells of the table and the five outcomes of a checked Result each have a test, against a ledger held in memory |
| B | The ledger on GitHub; the launch for real (repository, Brief, envelope, workflow, pin); a runner that reads its envelope, writes a Result with receipts from a public page with no model, waits for the verdict, and answers once; acceptance by the checks that need no model; the timer; recovery | Live: a request filed by script produces an accepted Result and a reply a person can follow; a Result that fails a check is sent back once; a run killed from outside gets its outcome; a launch recorded before a stop is completed once | Shown live, 2026-12-08 (below) |
| C | The coherency rules and the mechanical repairs; the hazard checkpoint, containment, the incident, removal and dismissal | Live: a label set by hand and a reply edited by hand are repaired, with the repair stated; a planted test string is contained and an incident recorded | Shown live, 2026-12-08 (below) |
| D | The shared model package; the conformance reading; the Researcher's engine with a model; the log's format | Live: a Researcher run with a model returns claims with receipts that are checked | Shown live, 2026-12-08 (below) |
| E | The measurements, and whatever of the end conditions is left | Each line of "What the slice must show" is shown | The measuring is built and was run on the live requests (below). Every line is shown live but line 6, which is shown with no network: it needs the service stopped between two of its own writes |

## Stage B, live (2026-12-08; 2026-12-09 UTC)

In the organization of the first group to try the system, on its ledger, at
`v0.1.0-rc2` and then `v0.1.0-rc3`. Each request was a marked test issue
filed by script: an issue, a comment carrying a Brief, and `/go`.

| Request | What was seen |
|---|---|
| 2, class Researcher | Filed, briefed, launch recorded; then, after the fault below and a restart, handed to its runtime, started, and **accepted**: the reply carries the run's summary, the checks passed, and references at the pinned commit, each of which resolves (the Result, the manifest, the verdict, the page as read, the log, the Brief, the envelope, and the tag). The job took 52 seconds |
| 3, class Careless | **Sent back once** for `result.finding-without-receipt`, answered, and **accepted**. The job took 2 minutes 11 seconds |
| 4, class Stubborn | **Sent back once, then recorded as `failed`**, cause `result-rejected`, with the failed check and its place named. Not started again |
| 5, class Slow | Its job was **ended from outside** while it waited. Nine seconds after the job ended the blackboard recorded `failed`, cause `killed`. Not started again |

**A launch recorded and not started was completed once**, without being
planned: on request 2 the service failed between recording the launch and
starting it (the fault below). The corrected service, on start, found the
recorded launch and completed it; one job ran.

**Found live, and fixed**

- A new repository has no workflow runs, and the adapter sliced the empty
  listing, which raised. The launch was recorded and never started, and the
  timer's later attempts failed the same way with nothing written down. The
  listing is walked, and what the timer cannot do is written to the journal.
- A quotation was not yet checked against its source. It is now: the kept
  copy must be the one the receipt names by checksum, and must hold the
  quoted text exactly. (The plan names a library for this check; the check
  needed here is containment in the run's own kept copy, and is a few lines.
  Whether the library replaces it is open.)

**Measured, roughly** (five requests; the precise figures are stage E's)

| Step | Time |
|---|---|
| An issue or a comment, to the blackboard's reply | 2 to 4 seconds when the worker is free |
| A launch, from its record to the runner being dispatched | about 26 seconds: the repository is created, one commit made, and the dispatch accepted |
| An input that arrives during another request's launch | waits for it: there is one worker, so up to that long again |
| The dispatch, to the runner's first status | 26 to 50 seconds: the job starts and pulls the image |
| A job ended from outside, to its outcome on the issue | 9 seconds |
| Actions time for one run | 52 seconds for a run accepted at once; about 2 minutes for one sent back, which waits and works twice. GitHub bills each job by the whole minute |

## Stage D, live (2026-12-08; 2026-12-09 UTC)

At `v0.1.0-rc4`, with the installation's own model: the blackboard holds its
own copy of the key in its own file, and a runner's job is given the
organization secret the settings name.

| Request | What was seen |
|---|---|
| 6, class Researcher, engine `reader` | The task asked what three words mean, as one public page states them. The run fetched the page, asked the model once (1,271 tokens in, 734 out, 14 seconds of work), and returned **three findings, each with quotations that are in the page exactly**. The blackboard's checks by code passed, and then its **conformance reading** (same model, prompt version 1): "addresses-the-brief", with the passages it relied on. Accepted; the reply names `conformance` among the checks passed. One minute fifty-one seconds from the issue to the accepted result; the job took 66 seconds |

Not yet seen live: a quotation the model gets wrong and is asked for again;
a reading that fails; a model that cannot be asked. Each has a test with a
scripted model.

**The log.** Every line the blackboard and a runner write is a `LogEntry`
(the names follow OpenTelemetry's model of a log record), written with the
standard library. The blackboard writes a line when an input arrives (with
the raw input), when it checks a Result, when it dispatches, and for each
reply; the lines of one input carry that delivery's id, and a runner's lines
carry its run's id.

## Stage C, as built (2026-12-08)

Shown against the ledger held in memory. The service itself has not run it
against GitHub. Two calls it relies on, which the fake cannot vouch for,
were made against GitHub on 2026-12-08 with `cat-blackboard try`:

- `try hide`: the App collapsed a comment and showed it again, and the
  comment's state read back each time.
- `try rewrite`, in a repository made for trying things: a directory
  committed and built upon was taken out of the history. Each file was
  deleted from the tree by giving it no object id (GitHub's documentation
  says this of a file and does not say it of a directory, so files are
  deleted one by one); the commit on top was made again; the branch was
  moved; the directory was in no commit of the new branch; the commit
  before it was untouched; the old head stayed readable by its id; and
  planning the rewrite a second time found nothing to do.

- A tag was made, read, deleted, and read as gone; the newest and the
  oldest commit to touch a path were read.
- The edit history of a comment was read on the live ledger: GitHub returns
  the whole text of each revision, newest first, and the comment as first
  written is among them with its author as editor. Rule 6 depends on all
  three.
- A whole round of the timer was run over the live ledger with every write
  refused: the new code attempted none. An installation that is updated to
  this stage finds nothing to repair in what the earlier stages wrote.

Not yet made against GitHub by this code: deleting a comment, replacing an
issue's text, deleting a workflow run's logs, and reading the earlier texts
of an issue's body.

**Coherency: what is checked, when, and what is put back**

| Rule | Checked from | Put back |
|---|---|---|
| 1. An issue with a recorded state carries exactly that state's status label | The labels | The label. When GitHub's history names nobody else who changed it, the blackboard's own write was cut short, and it is finished without a word |
| 2. A launched run has its pin on the issue, and an ended run its outcome | The replies' numbers and markers; the request's repository | A deleted reply's place is filled by a reply that says one was deleted. A launch's pin is written again from the commit that added the envelope; an accepted run's pin from its tag; a run's outcome from the verdict kept in the repository, or `failed` with the cause `not-recorded` |
| 3. A pin resolves, or is marked as lost | The pinned commit; the tag | A deleted tag is made again. A reply whose commit is gone is marked, once. Read at most every 15 minutes for an issue |
| 4. A correction and an assessment have an author and a reason | | Not built: the operations that write them come in slice 3 |
| 5. A closed issue has no run in progress | The issue's state | Closing is a stop |
| 6. A reply reads as the blackboard wrote it | GitHub's history of the comment, when its last editor is not the blackboard | The blackboard's own last text. The same for the body of an incident's issue |
| 7. The containment label is on exactly while an incident holds an item of the issue, and a contained comment is collapsed | The label; the comment | Both |

The rules are checked on every event for an issue (an issue or comment
written, edited, or deleted; a label put on or taken off) and for every
issue the timer goes over. Each repair is one reply with a `Repair` in its
marker: the rule, the output, who changed it where GitHub's history says.

- **State never comes from an edited reply.** Before anything reads an
  issue, each of the blackboard's comments whose last editor is someone else
  is replaced, in memory, by the text the blackboard last gave it. The
  repair on GitHub follows; the reading does not wait for it.
- **Replies are read in the order of their numbers,** not of their place on
  the issue. Each reply's event has a number, one more than the highest on
  the issue. A number with no reply below the highest is a reply that was
  deleted. A reply posted again (after a removal) keeps its number and so
  its place.
- **An input whose reply was deleted is not enacted a second time.** Before
  this, an input counted as handled only while a reply named it, so deleting
  the reply to an old `/stop` or `/go` made the next round of the timer
  enact it again, against whatever the state had become. Now, when a reply
  is missing, an input older than the newest reply and with no answer is
  answered by the repair, which says so and tells the person to ask again.
  When the deleted reply was the newest, nothing later depends on it, and
  handling its input again writes it again.
- **Paced.** The same output is put back at most once in 60 seconds, counted
  from the repairs stated on the issue and from what the service itself
  remembers having done. Put back three times within an hour,
  it is raised as one incident for a person (`repeated-change`), which holds
  no content and is closed with `/dismiss`. The plan reads how often an
  output was changed from GitHub's history; this reads the repairs the
  blackboard stated on the issue, which is the same count kept on the ledger
  and not in the service, and reads GitHub's history for who made the
  change.
- **The Brief of the last launch serves when its comment is gone.** A retry
  reads the Brief from the comment that carried it; when that comment was
  deleted, it reads the Brief as pinned at the last launch.

**Hazardous content**

- **The checkpoint** is one module with a list of checks. Every issue and
  every comment not written by the blackboard passes through it before
  anything else is done with it, plain comments included; so does every
  pushed Result; so does what a reply would quote. The one check so far is
  the identity guard. A check returns names, never text.
- **An input that matches is contained and not handled.** Until now a
  request or a Brief with identity data was refused with the check named.
  Now the issue is labelled `contained`, a comment is collapsed (GitHub's
  "hide", as off-topic: it has no classification nearer), an incident is
  opened, and one reply says what was contained and under which check.
- **An incident is an issue of its own on the ledger,** opened by the
  blackboard, labelled `kind:incident`, with an `Incident` in a hidden
  marker: the request it concerns, where the item is, the checks, who
  reported it. It does not hold the content, or a reporting person's words.
- **A person answers on the incident's issue,** with `/dismiss` or
  `/remove` on a line by itself (or the same as a typed input). An account
  that is not a person's is refused, and so is an answer given on the issue
  that holds the item. Closing an incident that has no answer opens it
  again.
- **`/dismiss`**: the incident is closed, the label is taken off when no
  other incident holds an item of that issue, the comment is shown again,
  and the item is handled as if it had just arrived, without the checks that
  were set aside for it. A Result that was contained is checked again; its
  run has ended, so nothing is sent back.
- **`/remove`**, as far as GitHub allows:

  | Item | Cleared by code | Left for a person |
  |---|---|---|
  | A comment | The comment is deleted, and its edit history with it; the lines of the blackboard's log that held it are cleared | The e-mail GitHub already sent to people watching the issue |
  | An issue's title and text | Both are replaced; the log's lines are cleared | The earlier text stays in the issue's history until an organization's admin deletes the issue; the e-mail |
  | A run's result | The repository's branch is rewritten so that no commit on it holds the run's files or the blackboard's verdict on it; tags that named replaced commits are made again; each reply that pinned a replaced commit, or quoted the result, is deleted and posted again in its place; the logs GitHub kept of the run's job are deleted | The replaced commits stay reachable by their ids until GitHub Support removes them; what the model's provider retains |

  A `Removal` in the reply says that something was removed, when, by whom,
  and under which check. While something is left for a person the incident
  stays open and the issue stays labelled; a person closes the incident
  when those steps are done.
- **A rewrite can be finished after a stop.** The new commits are made
  first and nothing is moved. Which commit replaces which is then written
  in a reply on the incident's issue, and only after that is the branch
  moved. A removal done over reads the list from that reply and brings up
  to date whatever still names an old commit. The list is kept on the
  ledger and not in the repository, because a runner can write to its
  repository and cannot write on the ledger.
- **A person reports** with a typed input, `report_hazard`, naming a comment
  on the issue, a run, or nothing (the issue itself). A reply of the
  blackboard's cannot be reported: what it quotes is a run's result, and the
  run is what is reported.

**Not built, or open**

- The reading a hazard directive asks of a model (slice 3), and coherency
  rule 4.
- An incident is not yet told to anyone: nothing reads the ledger's events
  until cat does (slice 3).
- A person who dismisses an identity match in a Brief gets the Brief
  accepted by the blackboard, and the runner's own check of the Brief will
  still fail on it. The set-aside checks are not passed to the run.
- A changed title of an incident's issue is not put back.
- Statuses pushed to the `run-status` branch are not rewritten by a removal:
  they hold no text.

**An independent review, and what came of it** (2026-12-08; two models, the
thirteen claims of this stage in four groups)

Confirmed, and fixed, each with a test:

| Finding | Fix |
|---|---|
| Two repairs made in one pass took the same number | A repair reads the issue again at the moment it writes |
| An input edited by its author after it was answered, whose reply was then deleted, was enacted again | An input is stale by when it was written, not by when it was last edited |
| An accepted run whose reply and tag were both deleted stayed `running`, and the timer would then have recorded it as failed and started it again | The pin is found from the newest commit that wrote the verdict, and the tag is made again |
| A deleted "sent back" reply made the next failed answer count as the first | The reply is written again from the verdict in the repository, and a check reads that verdict too |
| A runner's answer that changed only the manifest or a source was never checked | Any push under the run's directory is a push of its Result; the timer compares the branch's head with the verdict's own commit |
| The timer's round went over issues changed on the ledger only, so a Result pushed for an issue not changed within the hour could be missed | The round also goes over every run in progress |
| A dismissal cut short after its reply on the issue left the comment collapsed, or the Result unchecked, for good | What a dismissal undoes is done before the reply that says so; the rules finish what was cut short |
| An incident answered and not yet closed, with the service stopped between, stayed open | The rules close it |
| A removal deleted each old reply before posting it again, so a stop between the two lost the reply, read a finished request as in progress, and could have started it again | Posted again first, then deleted; done over, the new one is found and only the old one goes |
| A removal done over named fewer things as cleared | What was cleared is read from what now holds |
| The repairs of rule 2 were not paced, and pacing read only the repairs stated on the issue, which whatever deletes replies also deletes | Every repair is paced, and the service also remembers when it last made each (lost on a restart, which is rare) |
| A comment could have an issue filed before the issue's own text passed the checkpoint | The issue passes the checkpoint first |
| A label changed by hand long before could be named for a write of the blackboard's own that was cut short | Only changes since the blackboard's newest reply count; names are matched exactly |
| A text of the blackboard's own was chosen by its place in GitHub's list | Chosen by its time |

Refuted, with what showed it:

- That GitHub's edit history holds differences and not texts, lists the
  oldest first, and leaves out the first text: read on the live ledger (above).
- That moving a branch and deleting a tag fail through the client library:
  both were done against GitHub.
- That a person can forge a reply's number: only the blackboard's own
  comments are read, as the blackboard last wrote them.

Left as they are:

- **Every reply of an issue deleted at once.** Nothing is left to read the
  state from, and the inputs are handled again in their order. The end is
  right for a request with one run and can be wrong for one that was run
  again. Committing each reply's record to the request's repository before
  writing it would close this; it is not built.
- **The newest reply deleted.** Its input is handled again, against the
  state as it is then. For a refusal that depended on something outside the
  issue (as many runs at once as the settings allow) the second handling can
  come out differently: the person asked, and the ask is still on the issue.
- **A Brief edited by its author after it was accepted** is the Brief that
  is launched, checked again at launch. The acceptance reply is about the
  earlier text. Recording the Brief's checksum in the acceptance would let a
  launch refuse a changed one.
- **Text in a quotation or a code block is checked too:** it is content.
- A launch handled twice within seconds could be dispatched twice, because
  GitHub does not list a run at once. Nothing in the service does that.

**Stage C, live** (2026-12-08; 2026-12-09 UTC), at `v0.1.0-rc5`, on test
issues

| What was done by hand, as a person | What the blackboard did | Within |
|---|---|---|
| A status label changed from `failed` to `done` | Put it back, and said so, naming the rule and the account | 8 s, and 12 s for the reply |
| A reply edited, its marker changed to say `done` | Put its own text back exactly, and said so; the state never changed | 6 s, and 10 s |
| A reply deleted | Filled its place with a reply saying one was deleted | 6 s |
| A comment posted with a planted date of birth | Collapsed the comment, labelled the issue, opened an incident that names the check and not the text, and said so | 7 s to the incident, 14 s to the reply |
| `/dismiss` on that incident | Closed it, showed the comment again, took the label off | 15 s |
| A second planted comment, and `/remove` on its incident | Deleted the comment, cleared its lines from the log, left a stub on the issue, and listed what is left for a person; when a person closed the incident, took the label off | 16 s |
| An accepted run reported as hazardous, and `/remove` | Rewrote the request's repository (2 commits replaced; no commit on the branch holds the run's files), deleted the run's tag and its job's logs, posted the "accepted" reply again in its place without the summary, and listed the replaced commits for the request to GitHub Support | 35 s |

A request filed after the update ran from the issue to an accepted result
as before.

**Found live, and fixed**

- **In `v0.1.0-rc6`:** GitHub answers a deletion with an event that carries
  the deleted text, and the service wrote that event to its log seconds
  after the removal had cleared the log. The log now keeps no input of a
  later event that names what it was told to forget, and `cat-blackboard
  forget` clears a line by hand. Shown live afterwards: a third planted
  comment was removed, and no line of the log that names it held its text.
- **In `v0.1.0-rc7`:** the timer's round ran only after a full interval with
  nothing arriving. While the live checks kept events coming, the service's
  count of rounds stayed at zero for five minutes. Runs that report every
  two minutes could have kept it there, and then nothing would have found a
  silent run, a lost webhook, or a repair that was waiting its turn. The
  round now comes by the clock. This fault was in the service from stage B.
- **In `v0.1.0-rc8`:** with the round coming by the clock, how long it took
  showed: timed against the live ledger, about 70 seconds, during which
  nothing else was answered (a request run at rc7 waited 76 seconds for its
  verdict). It read each issue three or four times, re-checked every issue
  changed in the last hour on every round, and its listings made one more
  call to GitHub for each issue listed. Now one handling reads an issue once
  and again only after the blackboard has written; the round leaves alone an
  issue on which nothing was written since a pass that found nothing to do
  (a run in progress is always looked at, and so is an issue with a repair
  waiting its turn or a pin due to be read); and the listings make one call.
  A round with nothing to do takes about 2 seconds. On the host the count of
  rounds then rose once a minute, and a request run at rc8 had its verdict
  in 18 seconds.

**Found by reading, and fixed**

- The timer checked a Result that had been sent back a second time, when
  its round came before the runner had answered: the newest commit was the
  blackboard's own verdict, which no reply named. The run was then recorded
  as rejected while its runner was still working on the answer. Live, the
  runner answered within seconds and the round did not fall between. The
  timer now leaves a Result alone when the verdict in the repository is
  about that same file.
- The stale input described above.

## Stage E: what was measured (2026-12-08)

`cat-blackboard measure` reads the times from the ledger itself: each reply
names the input it answers, and GitHub stamps both, to the second. It needs
nothing on the host. Over the six requests of stages B and D:

| Step, as a person watching the issue saw it | n | Median | Longest |
|---|---|---|---|
| A request, to its filing | 6 | 4 s | 26 min (request 1 was filed while the service enacted nothing) |
| A Brief, to its acceptance | 5 | 9 s | 49 s |
| A go-ahead, to the launch's record | 5 | 16 s | 58 s |
| A launch's record, to the runner being handed over | 5 | 27 s | 6 min 52 s (request 2: the fault of stage B, and the restart) |
| The runner handed over, to its first report | 5 | 24 s | 50 s |
| A pushed Result, to its verdict | 6 | 38 s | 52 s |
| An answer to an incident, to its enactment (after stage C) | 4 | 12 s | 36 s (a result's removal) |

| Run | Ended | Seconds | Whole minutes |
|---|---|---|---|
| `r-0002-01` | success | 52 | 1 |
| `r-0003-01` (sent back once) | success | 131 | 3 |
| `r-0004-01` (sent back, then rejected) | failure | 119 | 2 |
| `r-0005-01` (ended from outside) | cancelled | 43 | 1 |
| `r-0006-01` (with a model) | success | 66 | 2 |

Nine minutes for five runs, counting each run rounded up to a whole minute,
which is how GitHub states that it bills a job. GitHub's own answer for
what it bills came back as zero for every run; why is not known, so the
figure here is the rounded one.

What the figures say:

- **Every step waits on the one worker.** A go-ahead took a median of 16
  seconds to be recorded and a Result 38 seconds to get its verdict, where
  a reply to a lone comment takes 2 to 4. The worker also does the timer's
  round, and a launch holds it for about half a minute. The round was the
  larger part of the wait, and was changed in `v0.1.0-rc8` (above, under
  what was found live). The request run at rc8: 4 seconds to its filing, 27
  for the launch, 22 to the runner's first report, 18 for the verdict. The
  script files the issue, the Brief, and the go-ahead at once, so the second
  and third wait for the first: 11 and 18 seconds.
- **A run's shortest cost is one minute of Actions time,** and a run that
  is sent back costs the wait for the verdict twice.
- The sample is small, and all of it is test requests filed by script.

## Choices the code makes

These are the agent's, made to build the least that meets the end condition.
Where one changes the plan it is recorded there too.

**What is on an issue**

- **A typed input** is a hidden marker at the end of an issue's body or of a
  comment: `<!-- cat:ask {...} -->`, holding an `Ask` (the operation, and the
  `Request` or `Brief` it carries). The text above it is for people. A marker
  inside a quotation or a fenced block is not read.
- **Three commands need no marker:** a line that is `/go`, `/stop`, or
  `/retry`. Closing an issue is a stop.
- **A reply** is a comment by the blackboard's own account that ends with
  `<!-- cat:reply {...} -->`, holding a `Reply`. Its readable part is produced
  by code from the marker and the pinned files, so it can be produced again
  and compared.
- In both markers `<`, `>`, and `&` are written as JSON escapes, so the
  marker's end cannot occur inside it.

**Where the state is**

- The state of a request is read from the blackboard's own replies on its
  issue, newest first: the state, the current run, whether its Result was
  sent back, whether the blackboard already retried it, and which comment
  holds the accepted Brief. The service keeps nothing else.
- The accepted Brief is the one in the comment the "brief accepted" reply
  answers. It is read again and checked again at launch.
- An input is handled once: an input that already has a reply naming it is
  skipped.

**Names**

- A run is `r-<issue number, four digits>-<two digits>`: `r-0012-01`. The
  request's repository is `r-0012`.
- In a request's repository: `brief/<run-id>/brief.yaml` and
  `envelope.yaml`; `runs/<run-id>/result.yaml` and `manifest.yaml`;
  `blackboard/<run-id>/acceptance.yaml`; the status record at
  `status/<run-id>.json` on the branch `run-status`.

**The launch**

- Recorded first, as a reply with the state `launching` and the run's id.
  Then the repository (on a first run), one commit with the Brief, the
  envelope, and the workflow, the dispatch, and a second reply that pins the
  commit. The workflow's run is named by the run's id, so a launch that is
  completed after a stop can see that its run was already started.

**The runner**

- The harness reads its envelope and Brief from its own repository, lets the
  engine work, and pushes the Result, the pages as read, a log, and the
  manifest as one commit, so that the push the blackboard receives holds all
  of them. It then waits for `blackboard/<run-id>/acceptance.yaml` to name
  that commit, and answers once if the Result was sent back.
- **The first engine uses no model.** `first-sentence` reads each page the
  Brief allows and reports its first sentence, quoted exactly, with a
  receipt. It is what stage B runs, so that the whole path is tried before a
  model is in it. `careless` and `slow` are for trying the blackboard: one
  leaves its receipts out until it is sent back, the other waits before it
  works so that a run can be ended from outside.
- A Brief names the pages a run may read in `limits.may_read`.

**The model**

- One package, one interface, one kind of failure whose cause is from the
  fixed list. OpenAI models on Azure are the one provider so far.
- **The conformance reading** is one call, made only when every check by
  code has passed. The model is shown the Brief's task and the Result's
  summary, statements, and quotations, as material; it answers with reasons
  from the fixed list. When it cannot be asked, nothing is decided: the
  Result stays unanswered and the timer takes it up again each minute. A
  model that stays out leaves the run to end without a verdict.
- **The `reader` engine** is given only the pages the Brief names; it does
  not search or follow links. A quotation that is not in its page exactly is
  asked for again, up to three times; a claim that still has none is
  reported as an idea, and the Result says so.

**Runner classes**

- One file for each class in the organization's `runner-templates`
  repository, a `RunnerClassDefinition` (kltm, 2026-12-08). `setup` creates
  the repository with the default classes.

## What the slice must show

From the plan's section 9, in the organization:

1. A request filed by script produces an accepted Result with checked
   receipts, a reply a person can follow, and references that all resolve.
2. A Result that fails a check is sent back once and then recorded as failed
   with its checks named.
3. A run killed from outside gets its outcome from the blackboard.
4. The service stopped between recording a launch and starting it completes
   that launch once.
5. Every cell of the state table and of the two tables under it is exercised
   and none ends outside them.
6. A launch recorded while the service is stopped, followed by a stop, is not
   started.
7. A status label set by hand and a reply edited by hand are repaired, with
   the repair stated.
8. An input carrying a planted test string for the identity guard is
   contained and an incident is recorded.
9. The time each operation takes is measured, and the Actions minutes a run
   uses.
