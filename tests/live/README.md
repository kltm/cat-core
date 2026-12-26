# Live checks

The checks that need an organization on GitHub, the blackboard's App, and
the service on a host. They are run by hand; what each showed is written in
`docs/slice-1.md` and `docs/slice-2.md`.

`classes/` holds three runner classes that exist for trying the blackboard and
do no work: `Careless` (its Result is sent back once, and then accepted),
`Stubborn` (sent back once, and then rejected), and `Slow` (it waits, so that
its run can be ended from outside). They are added to an
installation's `runner-templates` for the checks with

    cat-install setup --settings settings.yaml --classes tests/live/classes

`OnAMachine` and `SlowOnAMachine` are the first and the third of these on
a cloud machine, for trying the machine runtime where the installation's
settings name a cloud. Each run of one costs a small machine for some
minutes.

Three tools are kept here so that they are not written again each time:

- `as_cat.py` files a marked test request, its Brief, and its go-ahead
  through the blackboard's API as the installation's own cat, watches it,
  and prints what came back. It reads cat's credential directory, named by
  `CAT_LIVE_CREDENTIALS`, and prints no credential.
- `probe_cat.py` asks a running cat what it accepts (seven askings, none of
  which changes anything) and prints its health.
- `../mutate.py` changes one place of the code at a time and says whether
  the named tests then fail.

## What to run when

A full release and a run through the whole system for each fix is slow, and
most of what it finds a smaller check finds in seconds (the operator,
2026-12-10: "more partials with integration and end-to-ends at lower
frequencies"). In order of cost:

1. **The unit tests**, which include the machines workflow's own shell
   steps run against a stand-in for the cloud's tool.
2. **`probe_adapters.py SETTINGS BLACKBOARD_CREDENTIALS`**, before a
   release: each reading of the ledger's adapter against the installation's
   own organization, reading only. A stand-in for GitHub cannot show what
   GitHub refuses (its 415 to a download asked for as a file was found only
   after a release).
3. **Whatever is new in the cloud, read back** as soon as it is made (a
   new subnet had no way out, and one read of its settings would have said
   so before two machines found it).
4. **`../what_changed.py TAG_A TAG_B`**, before a release: which services'
   code changed. Fixes are gathered into one release; cat's local trial is
   left out when cat's code is the same, and so is its install.
   `cat-install update` says the same thing of the host's own release, from
   the same list (`catcore.install.parts`). A service left as it is keeps
   the older release, which `check` then reports; that is the trade for not
   installing what did not change.
5. **`try_builder.py`, in the runner image**, when the builder's engine, its
   prompts, or the packages under it change: the tests written from a task,
   the building to them with the installation's real model, and the tests
   run again on the product alone, with no repository and no machine. Its
   head says how it is run. It costs what a short run costs at the model,
   and a few minutes.
   After any accepted product, read its files, and open a page among
   them in a browser (`look_at_page.sh`): the first two products accepted
   on a machine each passed every check and were wrong (one had changed
   how its tests ran, one showed nothing in a browser). The same look at
   what `try_builder.py` leaves would have found both without a machine.
6. **`try_working.py`, in the runner image**, when the working phase
   (`investigate.py`), its prompt, or the tools it is given change: the
   agent that reads, fetches and computes with the installation's real
   model, and then the engine composing the answer from what it read, with
   no repository and no machine. Its head says how it is run, including
   `-v DATA_DIR:/data:ro` to give it a table to work on. It costs what a
   short run costs at the model, and a few minutes.
   Read the last three sections of what it prints: what the agent did, what
   the answer says, and whether any quotation is not in the page the run
   kept. The first two are what no unit test can show — a scripted model
   shows the code holds, and only this shows what the prompt gets a model
   to do. The last is the one thing this phase could break: a receipt is a
   receipt because its quotation is found in a page the harness fetched and
   kept, so a page the agent got any other way must not reach a finding.
   **It is also how a request that went wrong on an installation is tried
   again as it was**: with `-v BRIEF.yaml:/run/brief.yaml:ro` the Brief is
   the request's own, from `brief/RUN_ID/brief.yaml` in its repository, and
   each step is printed as it is taken, so that what stopped the work is on
   the screen with what the model service said of it. A model's work
   differs from run to run: of three tries at one Brief, one ended by
   itself, one on the service's limit of tokens a minute, and one on its
   limit of steps (2026-12-25). One try that goes well shows little.
   Two smaller ones beside it, for the two halves of a run that fails
   after reading its pages:
   - **`try_fetch.py ADDRESS ...`, in the runner image**, when how a page
     is read changes (`engines.fetch` and what it calls, `finders.article`):
     each address read as a run reads it, and how much came back or why not.
     Give it one of each kind a run is sent after: an article's page, a PDF,
     a spreadsheet, a record at Europe PMC, a site that refuses automated
     clients. What a site answers depends on where it is asked from.
   - **`replay_compose.py SETTINGS MODEL_KEY_FILE REQUEST_CLONE RUN_ID [TIMES]`**,
     when the composing call, what it is shown, or the room a call is given
     changes: the answer composed again from the pages a finished run kept,
     several times, fetching nothing. It tells a failure to compose from a
     failure of the work, and since the model's answers differ, one call
     that succeeds is not evidence that the call is sound.
7. **`try_cycle.py SETTINGS MODEL_KEY_FILE [CYCLES]`**, when the cycle of
   autonomous mode, its instructions, or what it is shown changes: cycles
   with the installation's real model on a ledger, a blackboard, and a
   Slack held in memory, seeded with a small group's work. It prints what
   each cycle was shown, each tool the model called with what came back,
   and each decision record. Read all of it: a scripted model shows that
   the code holds, and only this shows what the instructions get a model to
   do. The first trial found cat starting a person's request that was
   waiting for that person's go-ahead, which no unit test had asked about.
8. **`try_directive.py SETTINGS MODEL_KEY_FILE DIRECTIVE [--times N] [TEXT_FILE ...]`**,
   when the reading of a hazard directive changes (`rules/reading.py`), or
   an installation's directive is written or changed: texts read against
   the directive by the installation's real model, as the checkpoint reads
   one, each with the reader's sentence of why where it matched. With no
   file it reads an instance, a discussion of the rule, and a routine note.
   Give it the text of anything the checkpoint contained that should not
   have been, and read why. On 2026-12-22 it showed in a minute what an
   incident had left unknown for eleven hours: a note of cat's saying "the
   person's ... request #156" matched eight times in eight as "a study
   identifier tied to a person". **A directive's wording for the blackboard
   has to say that the ledger's own numbers and the group's own people are
   not what it names.**
9. **`try_one_mind.py SETTINGS MODEL_KEY_FILE [autonomous|event-driven] [SOUL_FILE]`**,
   when a thread's or a cycle's instructions on what comes next change, or
   what either is shown of the other: a person asks for work in a thread,
   the result returns, the cycle it wakes runs, and the person asks where
   things stand, with the installation's real model. Run it in both modes
   and read that the three agree: what cat told the thread, what the cycle
   then did, and what cat said in the thread afterwards. Before
   `v1.0.0-rc23` the thread asked whether to start a follow-up and the
   cycle started one. **It is also how a stance is tried**: give it a
   SOUL_FILE, once the SOUL a group has and once the one proposed, and read
   what cat says in each. Do this before a change to `cat/.../soul.md`, and
   before proposing a SOUL to a group. Read for what a person would hear:
   does it lead with what the result means, does it say only what they
   need, would a colleague have said it.
10. **`try_voice.py CREDENTIALS "QUESTION" [--state FILE] [--soul FILE] [--directive FILE]`**,
   when what a turn in a thread is told changes, or what it is given of the
   work: a person's question answered as it would be on an installation,
   with that installation's real ledger, documents, and model. The turn is
   offered only the tools that read, so nothing is changed anywhere, and
   Slack is in memory. Read what a person would be answered: is the
   important thing first, is it in cat's own voice, is it short enough.
   The first read of a ledger from a workstation takes some minutes; on the
   host cat keeps its picture.
11. **`try_says.py SETTINGS MODEL_KEY_FILE [SOUL_FILE]`**, when what cat is
   told of something that happened changes (`Cat._says`), or the
   instructions for saying it: spending stopped and allowed again, cat
   rests, a person calls for a report and cat holds, an operator acts, a
   run is stopped by somebody else. It prints the facts cat was given and
   what it said. **Nothing checks when cat runs that it said what a person
   needs - that it holds and what clears that, where a report is - so this
   is where it is read.** A miss is put right in the facts cat is given or
   in SOUL, never by a line of code's in the channel. The model's choices
   differ from run to run, and so does which scenes a run reaches.
12. **`try_memory.py SETTINGS MODEL_KEY_FILE [SOUL_FILE]`**, when what cat
   keeps of what it has said, done, and read changes, or what a call is
   given of it, or what may cross between places (`journal.py`): something
   is said in the channel that is not for cat; one person asks cat a
   question; another asks, in another thread, something both bear on; a
   person tells cat something in a direct message and somebody asks about
   it in the channel; the same for a private channel. Read that cat uses
   what it heard, agrees with what it said without saying it all again,
   and says nothing of what it was told where others could not see. The
   crossing rules are code's and have tests; this shows what the model
   does with what it is given.
13. **`try_promise.py SETTINGS MODEL_KEY_FILE [SOUL_FILE]`**, when what a
   cycle is shown of what cat said in threads changes, or how a request
   records where it was asked for, or which threads hear of a result: cat
   works by itself; a person asks in a thread for something to be looked
   into in cat's own time; the work is done by a cycle, or is already out;
   its result returns. It ends by saying whether the person was told in
   the thread they asked in, and exits non-zero where they were not.
14. **One run through the whole system at the end of a stage**: a real
   machine, a conversation in Slack. For a trial that needs a run to be
   there for a while, the class `SlowOnAMachine` (or `Slow`) with
   `--time-s 360` waits ninety seconds and not ten minutes. An
   installation's own limits are never shortened for a trial: that would
   end real runs early.

**What to look at after the release that carries step 5** (progress leaves
the comments). The copy of the replies is now the only place a launch handed
to its runtime and a run's report that it started are kept, so what is worth
reading once, live, is that the two sources still agree where they can and
that nothing was lost in the install:

- `cat-install check` after the install, then one run through: the ledger's
  comments for that request should be the acts and nothing else — filed,
  Brief accepted, go-ahead, result — with no "the runner is being started"
  of its own and no "has reported that it started".
- The journal for `trail-differs`: still none. It now means the copy and a
  comment disagree about a reply they both hold, which is put back from the
  comment; it is no longer a fallback, so it should stay at nothing.
- `trail-comment-gone` is new and means someone deleted a reply's comment.
  The record is unharmed; the ledger has lost a line.
- A record already answered before the install keeps every reply in its copy
  and needs nothing. There is no migration.

**A release that raises a runner class's version is not carried by
`update`.** A class the installation already has is never written over, so
the new definition — and any rule that reads what it says — reaches the
installation only when that class is written: `update --refresh-classes`,
which writes every class as this release ships them, or a push of the one
file. `check` names each class whose version is behind this release's, and
that is the thing to act on; a class whose file differs but whose version
does not is the group's own edit and is left alone. C-BRAIN ran `Researcher`
at version 2 for a day after version 3 added the field behind
`brief.no-pages-named`, and the first autonomous stretch after it spent two
runs discovering that the Brief could not be carried out.


## Turning the spending's stop over by hand

The state the host's keeper of the spending writes is
`/var/lib/cat-spending/spending.yaml`, root's to write and read-only to both
services. Until a keeper is installed, the install writes it wedged to `ok`,
so nothing of it stops anything. To see the refusal and cat's own message on
a host, with autonomous mode on, turn it over and then back:

```bash
# Stop it: cat starts nothing by itself, and says so once in its channel.
sudo tee /var/lib/cat-spending/spending.yaml >/dev/null <<'YAML'
kind: Spending
contract_version: '0.1'
state: stopped
good_until: '2036-01-01T00:00:00Z'
reason: Turned over by hand, to see the refusal.
keeper: by-hand
YAML

# Allow it again (a far good_until, as no keeper is refreshing it).
sudo tee /var/lib/cat-spending/spending.yaml >/dev/null <<'YAML'
kind: Spending
contract_version: '0.1'
state: ok
good_until: '2036-01-01T00:00:00Z'
reason: No keeper of the budget is installed on this host yet.
keeper: by-hand
YAML
```

Neither service is restarted for this: both read the file as they need it. A
`good_until` in the past is the other half worth trying, since that is what a
keeper that has died looks like, and it must stop cat exactly as `stopped`
does. What a person asks of cat goes on throughout; only what cat starts by
itself is held back.

## Where are we, and resetting

Two scripts written on 2026-12-12, after four claims about live state in one
session turned out to be wrong: a grant said to be live that had never been
committed, a direction said to have reached cat that never did, and work said
to be under way that had not started.

**`where_are_we.sh SETTINGS [USER@HOST] [SSH_KEY]`** prints what the
installation is actually running, and reads only: this checkout's commit, tag,
uncommitted and unpushed work; the settings' tag, digest, cycle and limits;
RESOURCES **as the organization has it**, not as a clone has it; the reports
cat has written; what waits on a person; and each service's release, health
and spending state, with cat's newest cycles. Run it before a change and
after one. A claim about live state that this has not printed is a
recollection, not a fact.

**Whether cat is working by itself is not among them, and cannot be.** Since
`v0.1.0-rc51` it is cat's own state: no issue holds it, nothing on the ledger
says what it is, and the dashboard does not publish it (kltm, 2026-12-13:
"why does anything else need to know about what cat is doing, except cat and
people communicating with it?"). To learn it, ask cat in the group's channel,
or read cat's own log for a line whose body is `mode`. That log is the file
at `CAT_LOG` (`/var/log/cat-cat/cat.jsonl` as the install writes it), not the
journal: the unit sends its output to the journal, but cat writes its own
lines to the file, so `journalctl -u cat-cat` holds only systemd's. The state
itself is the fact `mode` in cat's store:

```
sudo sqlite3 -readonly /var/lib/cat-cat/cat.db \
    'select value from facts where name = "mode";'
```

**`reset_a_stretch.sh SETTINGS [--apply]`** clears the ledger of the system's
own test requests: every still open one closed, not merely marked, so it
leaves the dashboard and cat's view. Without `--apply` it says what it would
do and changes nothing. It never touches a person's real requests, cat's
store, or the records of earlier stretches.

Beginning the stretch is a message to cat, not a script: tell cat in the
group's channel to stop working by itself and then to start again. The words
of that second message are the new stretch's direction. Since `v0.1.0-rc41`
the direction cat is shown is the newest thing a person said **in this
stretch** and goes when the stretch does; before that it came from a
clearance alone and outlived its stretch — a one-word "hold" was still being
obeyed two stretches later.
