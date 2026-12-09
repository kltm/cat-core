# Slice 2: the blackboard acts, for one path

What the slice must show is at the end. It is built in stages, each ending
in something that runs.

| Stage | Builds | Ends when | State |
|---|---|---|---|
| A | The state table as data; the typed input and the reply as markers; the blackboard's handling of every input, against a ledger that is faked | A test walks every input in every state and none ends outside the table; the main path runs end to end with no network | Shown: the 56 cells of the table and the five outcomes of a checked Result each have a test, against a ledger held in memory |
| B | The ledger on GitHub; the launch for real (repository, Brief, envelope, workflow, pin); a runner that reads its envelope, writes a Result with receipts from a public page with no model, waits for the verdict, and answers once; acceptance by the checks that need no model; the timer; recovery | Live: a request filed by script produces an accepted Result and a reply a person can follow; a Result that fails a check is sent back once; a run killed from outside gets its outcome; a launch recorded before a stop is completed once | Built, and shown with no network: the blackboard and the runner's harness together, on a ledger in memory, from launch to verdict. The live lines are not yet run |
| C | The coherency rules and the mechanical repairs; the hazard checkpoint, containment, the incident, removal and dismissal | Live: a label set by hand and a reply edited by hand are repaired, with the repair stated; a planted test string is contained and an incident recorded | Not started |
| D | The shared model package; the conformance reading; the Researcher's engine with a model; the log's format | Live: a Researcher run with a model returns claims with receipts that are checked | Not started. Needs a model credential for the blackboard on its host |
| E | The measurements, and whatever of the end conditions is left | Each line of "What the slice must show" is shown | Not started |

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
