# Slice 5: autonomous mode

Started 2026-12-10 (kltm: "Slice 5, please."), the evening slice 4's Builder
was set aside. The plan's row for the slice (its section 9):

> Autonomous mode: RESOURCES as limits, the mode and the meeting states,
> heat and marks, the cycle, Explorer and Antagonist, the status report and
> the meeting, clearance. Operations added: `set_mark`, `set_mode`,
> `request_report`, `interrupt`, `clear_report`, `record_state`,
> `record_synthesis`, `request_repository`. Draft kits. cat's assessments
> made by itself. Procedures: the general mechanism, with the visit
> procedure as the first.

**What the mode is, in the operator's words** (the plan's S5 and the
design's sections 2 and 6 have them in full):

- "In my internal model, cat is either autonomous or event driven." One
  state for the installation. Event-driven handling is always on; autonomous
  is that, and cat also starting work by itself.
- "INTENT is not meant to be a 'slash goal' command." An INTENT is context.
  Nothing in it is completed, and cat is never pointed at it. In autonomous
  mode cat works on people's ideas, and may bring its own, each read against
  the INTENT.
- People's lines come first, and cat's own draw on what those leave, by a
  rule in RESOURCES that is meant to be tuned.
- "A meeting signals a spin down of work and an overall report on progress
  and findings." It suspends only what cat starts by itself: "if a meeting
  is occurring and somebody needs cat to look something up, that can still
  happen." "Clearance can be given by any human in any public method."
- "The blackboard and blackboard agent are fairly passive. Both cat and the
  blackboard should be aware of resource limitations. cat for planning what
  to do, and the blackboard for hard limits."

**The order, and why.** Each stage ends in something that runs and can be
tried by itself, and each stands on the ones before it:

| Stage | What | Shows by itself |
|---|---|---|
| A | The mode: where it is kept on the ledger, who may change it, the two states a meeting adds, and the one rule that follows from it (a go-ahead cat gives by itself is enacted only in autonomous mode with no meeting uncleared) | A person turns the mode on and off, on the ledger or through cat; cat's own go-ahead is refused outside it; a meeting stops it; any person's clearance lifts it |
| B | RESOURCES: read from `lab-intent`, with the limits in a form code reads; the blackboard refuses what goes past them; cat reads them to plan | A launch of cat's own past a limit is refused by name; with no RESOURCES cat is granted nothing, and autonomous mode is not turned on |
| C | Lines, marks, and what is known not to be so: what a record descends from, written by code; `set_mark` (heat with its reason, keep, avoid); `record_state` (refuted, attempted, avoid, unknown) | A person marks a line and cat cannot overwrite the mark; the lines of a ledger can be listed with their heat and where it came from |
| D | The cycle: cat, in autonomous mode, wakes on an event or the clock, is shown the state of the lines as code prepares it, judges, files work, gives its own go-ahead, and leaves a decision record; its own assessment of a result | A stretch in which cat follows up a person's idea by itself, with every decision on the ledger |
| E | Explorer and Antagonist | Each class passes its contract's examples |
| F | Reports and the meeting: the status report; what calls a meeting; the spin-down; the meeting's report with the heat report, the incidents, and cat's own lines apart; clearance; `record_synthesis` | **The slice's first line: one INTENT runs a stretch and ends in a cleared meeting** |
| G | cat's draft kits; a repository asked for after launch (`request_repository`) | A kit cat drafted is used by a launch of its own |
| H | Procedures: the general mechanism, with the visit procedure as the first | **The slice's second line: a procedure a group wrote is used by cat** |

## What the slice must show

| # | Must show | Status |
|---|---|---|
| 1 | One INTENT runs a stretch and ends in a cleared meeting | **Shown in memory** (2026-12-11): with a scripted model (`rules/tests/test_meeting.py`) and with C-BRAIN's real model on a ledger held in memory (`tests/live/try_cycle.py`). Not shown in an organization: that needs a release, a `RESOURCES.md` in `lab-intent`, and kltm's word to turn the mode on |
| 2 | A procedure a group wrote is used by cat | **Shown in memory** (2026-12-11): `rules/tests/test_procedures.py`, with a scripted model. Not shown in an organization |

All eight stages are built; nothing of the slice is released or installed.
What a live show needs, beyond a release: `RESOURCES.md` in the
organization's `lab-intent` (the grant is the group's to write; the
skeleton's `lab-intent/README.md` has one to copy), `cat.channel` in the
settings for cat to report to, and a person turning autonomous mode on.

## The choices this slice makes that the operator has not made

The plan's row lists the decisions the slice needs. Each is taken here as
the agent's choice, to be overruled by him if wrong; none was put to him as
a question (his word on the level of detail he wants asked: "name the
capability and the standard library").

| Decision | Choice | Why |
|---|---|---|
| The design's 1: one INTENT, or layers | One INTENT for the installation | His: "we are likely to only start with an initial INTENT for testing" |
| The design's 3: who may clear a meeting | Settled by him: any person, by any public means | |
| The design's 4: is a changed direction at clearance an edit to INTENT | No. A clearance carries a go-ahead or a change of direction in the person's own words, which cat reads for the next stretch. INTENT changes only when a person edits it; a report names the version of INTENT it worked under | An INTENT is the group's document, and a clearance is one person's word in a thread |
| The design's 6: who may edit RESOURCES | Whoever may write to `lab-intent`. cat reads it and never writes there (the design's 16: it proposes) | The repository's own permissions are the group's statement of who may grant |
| The design's 7: is an Antagonist required | cat's choice in the cycle, steered by a heat rule (a hot claim with thin support asks for one). A class or a kit may name it later | Nothing yet shows which results need one |
| The design's 17: the limits on cat's draft kits | Kept as they were proposed: text only, and used only by launches cat starts by itself | He flagged them to look at again, after use |
| The plan's D8b: content of a repository asked for after launch | As assumed: the blackboard creates it and copies in the files the caller names | His: "we'll see when we try" |
| What RESOURCES bounds, and what becomes of the settings' limits (the plan: "plain settings until slice 5, then RESOURCES") | RESOURCES bounds only what cat starts by itself. The settings' limits stay, as the installation's own, for everything. With no RESOURCES, cat is granted nothing | The design's section 3: "event-driven mode is as we have now; RESOURCES is not relevant", and "RESOURCES is the authority delegated to cat for an autonomous stretch. The system's fixed limits apply in both modes" |
| The units RESOURCES is written in | What the blackboard dispatches and can count: runs, and the time each may take. Not money or tokens | The design's reading of the budget-enforcer: the blackboard "can count what it dispatches" and "cannot see tokens or money spent inside a run"; a limit in money is a separate enforcer's |
| Where the mode is kept on the ledger (the plan's 4.3: "not stated yet") | One issue the blackboard keeps for the installation, on which each change of mode, each call of a meeting, each report, and each clearance is said and answered | The agent's proposal in the plan; it keeps the mode where everything else is, readable and changeable by a person with no tool |

## Stage A, as planned: the mode

- **One issue holds the mode.** The blackboard opens it the first time the
  mode is asked about, labels it `kind:mode`, and says in it what can be
  asked there and how. The mode is what the blackboard's newest reply on
  that issue says; with no such issue, the mode is event-driven.
- **Four states:** event-driven; autonomous; meeting (called, and the runs
  that are out are waited for); awaiting clearance (the meeting's report is
  recorded, and a person has not yet answered it). The last two are states
  of autonomous mode.
- **What is asked there**, by a typed input, by a command on a line by
  itself, or through cat:

  | Asked | By | Does |
  |---|---|---|
  | `set_mode` (`/autonomous`, `/event-driven`) | A person; cat for a person | Turns autonomous mode on, or off from any state |
  | `interrupt` (`/meeting`) | A person; cat for a person | Autonomous: calls a meeting. Otherwise nothing is changed |
  | `request_report` (`/report`) | A person; cat for a person | Changes nothing: cat is told, and reports |
  | `record_report` | cat | A status report changes nothing. A call of a meeting, in autonomous mode, calls it. The meeting's own report, in a meeting, moves it to awaiting clearance |
  | `clear_report` (`/clear`) | Any person; cat for a person | Awaiting clearance: back to autonomous. The person's words stay in their own comment |

  cat acting by itself may only report. A runner, or another agent, may ask
  none of these.
- **The one rule that follows.** A go-ahead that cat gives by itself (no
  person named) is enacted only in autonomous mode. In a meeting, and while
  a clearance is awaited, it is refused, as it is in event-driven mode. A
  person's go-ahead, given directly or carried by cat, is enacted in every
  state. A stop is never refused. (The one launch of cat's own that a
  meeting allows, a Builder to present what has returned, comes with the
  meeting in stage F.)
- **A person reaches it through cat** in a channel thread: cat carries the
  person's word to the mode's issue, naming them and linking their message,
  as it carries a go-ahead. Not from a direct message.

## Stage A, as built

Built 2026-12-10, not yet released or shown live.

- **Contracts.** `Operation` gains `set_mode`, `interrupt`, `request_report`,
  `record_report`, and `clear_report`; an Ask may carry `mode`, `report_kind`,
  and `meeting_reason`, and a Reply says the mode it leaves. `record_report`
  is not in the plan's list of operations: it is how cat's report reaches the
  ledger, as the comment's own text, with its kind (a status report, the call
  of a meeting with a reason from a fixed list, or the meeting's report). The
  record `Mode` is what the mode's issue carries in its body. An Ask may not
  set the two states a meeting adds, and a mode operation carries nothing of
  another.
- **The mode's issue** (`rules/mode.py`). The blackboard opens it at its
  first round, labelled `kind:mode`, with what can be asked there in its
  body. It is found again by its label and the record in its body, by an
  issue the blackboard itself wrote; the first one stands. Closing it or
  taking its label off is put back, and a reply edited by hand is put back as
  on any issue. A comment the service did not see is taken up by the timer's
  pass.
- **Plain words.** While a clearance is awaited, any comment a person writes
  on the issue is the clearance, and the words stay theirs. At any other time
  plain words are refused once, by name (`mode.nothing-asked`), with what can
  be asked.
- **The rule** is one test in the go-ahead's path: `approve_launch` written
  by cat's account with no person named is refused as `launch.not-autonomous`
  or `launch.meeting-uncleared`. Nothing else about a launch reads the mode.
- **The page of the state of the work** says the mode and links its issue.
- **The caller's side.** `Client.mode_at()`, `mode()`, and one method per
  operation. cat has `read_mode`, `set_mode`, `call_meeting`, and
  `clear_meeting`, each carrying a person's word with their name and the
  link to their message, and refusing a direct message; what a person said
  is next goes into the clearance's comment as cat took it. cat's prompt
  says what the mode is and that cat never changes it by itself. Asking for
  a report through cat, and cat's own reports, come with stage F.
- **Not in this stage:** cat does nothing yet with the mode it reads. No turn
  starts without a person or an event of a request, so no go-ahead of cat's
  own is written, and the rule is shown by tests alone until stage D.
- **Tried against GitHub:** the adapter's reading of issues by label
  (`tests/live/probe_adapters.py`), with a label the ledger has and one it
  does not.

## Stage B, as built

Built 2026-12-10, not yet released or shown live.

> **Changed 2026-12-13, after this slice.** The grant's counts are no longer
> per stretch: `stretch_s` and `runs_per_stretch` became `window_s` and
> `runs_per_window`, reckoned over a window that ends at the moment a run
> would start. A stretch is cat's own concept, and a limit the blackboard
> enforces must not rest on a state only cat holds (kltm: "the control of the
> ledger and runner resources is the blackboard api, of which cat is another
> consumer"). The field names below are this slice's, not the current ones;
> an installation's `RESOURCES.md` must be rewritten for the release that
> carries the change, or the grant reads as not valid and cat is granted
> nothing. `resources-nearly-spent` is no longer given as a reason to report,
> and how long cat works before reporting of its own accord moved to the
> installation's settings as `cat.report_every_s`, where leaving it out means
> a stretch has no length.

- **The file.** `RESOURCES.md` at the top of `lab-intent`, beside `LAB.md`
  and `INTENT.md`. The lines between two `---` at its top are a `Resources`
  record: `stretch_s`, `runs_at_once`, `runs_per_stretch`, `classes`, and
  optionally `run_time_s`. The rest is prose, for people and for cat. The
  skeleton's `lab-intent/README.md` has one to copy. `setup` never writes it.
- **One reader, used twice** (`blackboard/documents.py`, `resources`): the
  grant at the newest commit, or why there is none (`resources.not-written`;
  `resources.not-valid` with what failed). The blackboard and cat's client
  call the same function, so a plan and a limit read the same grant.
- **What the blackboard holds cat to** (`rules/resources.py`), at each run
  cat starts with no person named, by a go-ahead or by running a request
  again: the class is one the grant names; the run's time is within it; the
  stretch has not run its longest; cat has not started as many runs in the
  stretch as granted; and no more of cat's own are out, or kept to be
  started, than granted at once. Each is refused by its own name. A run it
  allows names the commit the grant was read at.
- **A stretch** begins when autonomous mode is turned on or a meeting's
  report is cleared. The blackboard reads that from the mode's issue, and
  counts cat's own runs from the ledger's records since then. It keeps no
  count of its own.
- **A person's run is not counted.** What a person asks for, directly or
  through cat, is neither bounded by the grant nor counted against it.
- **Autonomous mode needs a grant.** Turning it on with no RESOURCES, or one
  that is not valid, is refused with what is missing. A grant taken away
  while the mode is on is met at cat's next run, which is refused by name.
- **A go-ahead of cat's own that is kept** (no room, or a part that comes
  after others) is enacted as one is given: in autonomous mode with no
  meeting uncleared, and within the grant as it then stands. Until then it
  stays kept.
- **cat** is given the grant by `read_mode`, as the blackboard reads it.
- **Known cost:** counting cat's own runs reads each issue changed since the
  stretch began, once for each run cat starts by itself.
- **Not in this stage:** the rule for how much cat's own lines may draw
  beside the lines people started (it needs lines, stage C), and the floor
  and the turn of a waiting line (the cycle, stage D).

## Stage C, as built

Built 2026-12-10, not yet released or shown live.

- **Descent.** A Brief's `descends_from` (in the contract since slice 2, and
  never filled) is now filled by cat's tools, from the records read in the
  thread before the Brief was written: the model has no say in it. The
  blackboard checks each: a record of this ledger (a request, a recorded
  answer, or a record of what is known not to be so), and not the record
  itself. One that already descends from the record is left out, so the
  links never close a circle. What it checked is stated in its reply
  (`descends_from`), which is where every reader takes descent from. A part
  descends from its whole as well.
- **Lines** (`blackboard/lines.py`, pure functions over views, used by the
  blackboard and by cat's client alike). A line is a record with nothing
  before it and all that descends from it; a record that drew on several
  things is in each of their lines. A line is **cat's own** when cat started
  every line the record is in by itself and no person's mark holds for it;
  otherwise it is a person's. Nothing is stored: the graph is made from the
  records when it is asked for.
- **Marks** (`set_mark`): heat, as a number from -3 to 3 that is the line's
  heat as a person or cat judged it (since `v1.0.0-rc19`; before that, an
  amount by which a computed heat was moved), with the reason; keep; avoid,
  with the reason; and clear.
  One mark of heat and one of keep or avoid stand on a record at a time, on
  the record alone or (as a rule) on all that descends from it; for a record
  the nearest counts. A person sets one with a command on a line by itself
  (`/hotter`, `/cooler`, `/keep`, `/avoid`, `/unmark`), the rest of the
  comment being the reason, or through cat. cat may set its own, which never
  replaces a person's, and takes off only its own. A person takes up one of
  cat's own lines by marking it.
- **What is known not to be so** (`record_state`): a closed issue that
  carries a `Known` record (refuted, attempted, avoid, or unknown; the
  claim; its evidence, which is required; what it depends on, required for
  avoid; the records it is about), labelled `kind:state` and `known:…`, and
  found by the ledger's search. It is in the line of what it is about. One
  cat records with no person named is provisional (and labelled so) until a
  person confirms it (`/confirm`); a person withdraws any (`/withdraw`),
  and cat only its own that no person confirmed. Its labels and its being
  closed are put back when changed by hand.
- **RESOURCES gains `own_lines_share`:** the share of a stretch's runs that
  may go to lines cat itself started and no person has taken up. Left out,
  those lines may have what the people's lines leave, which is then cat's
  to plan. The blackboard refuses past it by name.
- **RESOURCES gains `reports_unanswered`** (`v1.0.0-rc14`): how many of
  cat's own reports may stand with no person having answered. Since
  `v1.0.0-rc13` a report of cat's own holds nothing up, so this is what a
  group declares to bound work nobody is reading; the report that reaches
  that many holds cat until a person tells it to carry on. cat reads it;
  the blackboard does not.
- **cat** has `read_lines`, `mark`, `record_known`, and `stand_on_known`,
  each of the last three for a person who said so; reading a request shows
  what it came from and its marks.
- **Choices made here:** heat on a mark was a movement and not a level, so
  that the part code computed from rules (stage D) and a person's or cat's
  adjustment stayed apart. **Since `v1.0.0-rc19` it is the level, and code
  computes none**: heat is a judgement, what code notices is shown beside
  it without weight, and time does not move it. `record_state` on a record
  that exists carries a `standing` (confirmed or withdrawn); the plan
  names no operation for those.
- **Not in this stage:** the heat a line has (computed from rules, in stage
  D); the graph drawn for a report (stage F); a `Known` record lapsing by
  itself when its condition changes.

## Stage D, as built

Built 2026-12-10 and 2026-12-11, not yet released or shown live. The cycle
has run only with a scripted model.

> **Undone 2026-12-13, after this slice.** There is no record of a stretch
> and no decision record on the ledger. kltm: "there is no such thing as a
> 'stretch record'. A 'stretch' is just a period of time before cat makes a
> report … and stops work for humans to catch up. Nothing else." Turning the
> mode on opens no issue; `record_decision` is no longer asked for; cat asks
> with `record_choice` on the first record of each line a cycle chose, and
> keeps the cycle's own facts in its log and its store. The two bullets below
> are this slice's and are no longer how it works; an issue this slice opened
> for a stretch is recognised and left exactly as it stands.

- **A stretch has a record of its own.** When autonomous mode is turned on,
  or a meeting's report is cleared, the blackboard opens an issue for the
  stretch that begins (`kind:stretch`), and its reply on the mode's issue
  names it. It is open while the stretch is under way and through a meeting,
  and closed when the meeting's report is recorded or the mode is turned
  off; that is put back when changed by hand. A report links to it.
- **A decision record for each cycle** (`record_decision`, the contract's
  `Decision`), as cat's comment on the stretch's record, answered by the
  blackboard: from cat only, and only while the stretch is under way. The
  model gives the lines it considered, whether each was given attention, a
  line of why, and a summary. Code writes the rest from what the turn did:
  what was read, what was written, the heat and rules of each line as they
  were reckoned, what cat had drawn against its grant, and the versions of
  INTENT and RESOURCES. A line the model names that is not a line is left
  out. A cycle the model ends without deciding still leaves its record.
- **Heat is reckoned by code** (`blackboard/heat.py`). Eight rules, each a
  fact read from the blackboard's replies, with the records that made it
  apply: a person spoke, a result waits to be read, a person accepted, a
  person disputed, work is out, a run failed, something was refuted, nothing
  new. Each has a weight, which a group tunes in the front matter of its
  INTENT (`heat: {weights: {...}, window_h: ...}`); a rule INTENT names that
  is not one is said and not used. A mark's movement is a part of its own.
  A line is cold when its heat is nought or less, it is not marked to keep,
  and no work on it is out; one marked to avoid is cold on purpose. What cat
  did by itself raises no heat: the rule that a person spoke reads only what
  a person asked.
- **What a cycle is given** (`cat/cycle.py`, `prepare` and `shown`): the
  stretch and which cycle of it this is; the grant and what is left of it;
  what the person who cleared the last meeting said; cat's last decision;
  what happened since the last cycle; and each line with its heat, its
  rules, and its records. People's lines come before cat's own, by heat;
  those marked to avoid come last.
- **The cycle's turn** (`Cat._cycle`): a turn of its own kind, in a thread
  of the store that belongs to no Slack thread. It has its own instructions
  (`prompt.CYCLE`): the INTENT is context and never a goal; people's lines
  first; heat is not truth; start nothing when nothing is worth starting.
  Its tools are those cat may use by itself; one that carries a person's
  word is refused. A request it files names nobody, and says what it builds
  on only of records the turn read (`builds_on`). Nothing is posted.
- **What wakes it:** an event on the ledger that cat did not cause, after
  the thread the event belongs to has heard of it; and the clock, every
  fifteen minutes, with the model asked at most once an hour when nothing is
  new. One cycle runs at a time, after people's messages, and a cycle asked
  for before another began is not run again for what that one saw.
- **cat's own assessment** of a result, its own marks, and its own records
  of what is known not to be so are made in the cycle with the tools of
  stages A to C, each with nobody named.
- **A request a person filed is that person's to start.** cat's own
  go-ahead, and its own running of a request again, are enacted only on a
  request cat filed by itself (`launch.a-persons-to-start` otherwise): a
  run on a person's request has a person's go-ahead, in every mode. cat
  works on a person's idea in a request of its own that builds on theirs,
  and its instructions tell it not to start the same work as a request that
  still waits for its person. This is the agent's choice, made after the
  first trial with a real model, in which cat gave its own go-ahead to a
  person's request that was waiting for one. The operator may want the
  other reading: that in autonomous mode a waiting request of a person's is
  an idea on the ledger like any other, and cat may start it.
- **Tried with a real model** (`tests/live/try_cycle.py`, C-BRAIN's model, a
  ledger in memory, three times on 2026-12-11). Each cycle ended in a
  decision record of the model's. What the trials changed: the rule above;
  that a cycle is not offered a tool to read the lines again, which it is
  given; and three sentences of its instructions (leave a waiting request's
  question to its person; a run that did not answer its Brief is disputed
  and not recorded as something the group knows; one sharper retry, and no
  third). In the last trial cat left the person's waiting request alone,
  built on the result that had returned, disputed a run of its own that did
  not answer its Brief, and retried it once.
- **Choices made here:** where decision records are kept (a record for each
  stretch, so that the mode's issue stays short); the rules and their
  weights; that the model is asked only when something is new or an hour
  has passed.
- **Not in this stage:** what calls a meeting, and the reports (stage F); a
  floor for each line and the turn of a line that has waited, as numbers in
  RESOURCES (the cycle's instructions say it in words); the decision record
  for a turn a person or an event started (slice 3's part D2, still not
  built); telling a person's thread of work cat started by itself on their
  line.

## Stage F, as built

Built 2026-12-11, not yet released or shown live. **The slice's first line
(one INTENT runs a stretch and ends in a cleared meeting) is shown with
everything in memory**, with a scripted model (`rules/tests/test_meeting.py`)
and with C-BRAIN's real model (`tests/live/try_cycle.py`). It is not shown
in an organization.

- **What calls a meeting.** A person, at any time (stage A). Code, at the
  start of a cycle and before the model is asked, from the state of the
  work (`cycle.meeting_reason`) — **this part is no longer true as of
  `v1.0.0-rc7` (2026-12-21)**, where those became observations cat is shown
  (`cycle.noticed`) and cat ends the stretch itself; the only one code still
  ends it for is `nothing-to-take-up`, which counts cat's own repeated
  judgement (`cycle.must_report`). What the paragraph describes is what
  slice 5 built: the longest stretch has run; more is
  waiting in cat's queue than it can take in; everything the grant gives a
  stretch is spent and nothing is out; and, once a stretch is past its first
  cycle and nothing is out, every line is cold, or only cat's own lines are
  warm. The model, in a cycle (`ask_for_a_meeting`), with one of three
  reasons that need judgement: the same failure again, a claim the work
  rested on refuted, the INTENT not speaking to where the work has got. Each
  is recorded by cat's `record_report` with the reason, from the contract's
  fixed list.
- **The meeting.** Nothing more is started. While a run cat started by
  itself is out, cat waits, and the model is not asked; the run's return, or
  the clock, wakes it. Then the report is written.
- **A report** is one comment on the issue that holds the mode. A turn of
  its own writes cat's sections (what was done and found, what failed, what
  cat proposes), from the results it reads; its instructions say to report
  only what the records show and how well supported each thing is. Code
  adds, under its own heading, what the records themselves say: the lines
  with their heat and rules, people's first and cat's own apart; what cat
  started by itself, with how each ended and cat's own assessment; what
  waits for a person (a go-ahead, a provisional record to confirm, a
  disputed result); the marks people set; incidents; what is still running.
  It names the stretch's record, the versions of INTENT and RESOURCES, and
  how much of the grant was drawn.
- **A status report** was the same thing with nothing stopped: asked for on
  the ledger (`/report`) or through cat (`ask_for_report`), in any mode, and
  told in the thread it was asked in. *(Since 2026-12-23 there is none: a
  person who asks about the work is answered by the turn they asked, which
  reads the state of the work as data with `read_the_work`.)*
- **Telling the group.** `settings.cat.channel` names the Slack channel cat
  reports to. There cat said, in fixed words, that a meeting is called and
  why, and that a report is recorded, with a few lines of the model's own.
  *(Since 2026-12-23 the words are cat's own: code tells cat what happened,
  as facts, and cat says what it judges people need.)*
  A reply in the thread of a meeting's report reaches cat with no mention
  needed, and cat carries a clearance from it (`clear_meeting`). With no
  channel, everything is on the ledger alone.
- **Clearance** is stage A's. A new stretch begins with a record of its
  own, and the first cycle after it is shown what the person said.
- **A synthesis** (`record_synthesis`, the contract's `Synthesis`): a closed
  record, cat's, that joins what two or more records found and says where
  they do not agree. It is in the line of each record it joins.
- **Tried with a real model:** two cycles and a meeting a person called. The
  report said which findings rested on one source, reported its own two
  runs that did not answer their Briefs as failures, and proposed options.
  The trial changed two things: a line marked to avoid is not listed as
  waiting for a go-ahead, and reading a record of what is known not to be so
  now gives its claim and evidence.
- **Not in this stage:** the one launch of cat's own that a meeting allows
  (a Builder to present what has returned); a report on a period with no
  person asking; the graph of the lines drawn; the heat report's history
  over time and by rule (a report gives each line's heat and rules as they
  stand when it is written).

## Stage E, as built

Built 2026-12-11, not yet released or shown live.

- **Explorer** (`skeleton/runner-templates/classes/Explorer.yaml`, engine
  `explorer`): candidates worth testing, and no finding. A model says what
  to search for; the run looks at what a few searches find (scholarly
  abstracts, an encyclopedia, the open web where the installation gives its
  runs a search) and at what the Brief names, and proposes at most eight
  candidates, each with what would count for it and what against. A passage
  that prompted one is kept with it, and it stays an idea. The class is
  marked `proposes: true`, and the blackboard then checks its Result for
  that form: nothing given as a finding, and every candidate saying both
  what would support and what would refute it.
- **Antagonist** (`Antagonist.yaml`, engine `antagonist`): a verdict on each
  finding of another request's accepted result. Its Brief names that request
  in `descends_from`; the blackboard gives the run that result as a file, as
  it gives a part what the parts before it returned, and refuses the launch
  when there is none (`launch.nothing-to-attack`). The run reads each
  finding's source again, searches for what speaks against the findings,
  and a model says how each came out: supported, refuted, or set aside,
  with a line of what it checked and the passage that shows it. A claim
  whose source cannot be read again is set aside, never supported; a
  verdict with no passage of its own stands as an idea. The class is marked
  `attacks: true`, and the blackboard checks that each statement gives a
  verdict on a claim of a record the run was given.
- **The contract** gains, on a `Statement`: `would_support`, `would_refute`
  (a candidate), and `about`, `verdict`, `ran` (a verdict, with `ClaimRef`
  and `ClaimVerdict`); on a class definition: `proposes` and `attacks`.
  cat's `read_result` shows all of them, and its instructions say when each
  class is worth starting, in a thread and in a cycle.
- **Tried with the real model and the real searches**
  (`tests/live/try_inquiry.py`): the Explorer returned seven candidates,
  each testable; the Antagonist, given one finding that said what its page
  says and one that said far more, came out supported and refuted, each with
  a quoted passage, and searched for the contrary case. Europe PMC answered
  503 throughout, which the run reported as a search that did not answer.
- **Not in this stage:** a hypothesis as a record of its own with its state
  (the design's; a candidate is a statement of a Result, and what becomes of
  it is a `Known` record or another run's finding); an Antagonist required
  by a class or a kit (cat chooses one); an Antagonist on cat's own decision
  record.

## Stage G, as built

Built 2026-12-11, not yet released or shown live.

- **A repository asked for after a launch** (`request_repository`,
  `rules/repositories.py`). cat asks on the record, with a typed input; a
  runner asks by a file of its own repository under `blackboard/asked/`,
  which is answered once per file. The blackboard makes it, named by one
  scheme (`<org>/r-NNNN-<product|notes>-NN`), writes a README that names the
  record and who asked, and copies in the files the caller named by pointer,
  each read where it is (the plan's **D8b, as assumed**: the blackboard
  creates it and copies in what the caller names). No credential is
  returned, and no agent can make one. The reply names the repository, what
  it holds, and the commit, so every such repository has a record from the
  moment it exists. Refused: before any launch, by anyone but cat or a
  runner, past what RESOURCES grants (`repositories`, nothing granted by
  default), and for a file in neither the record's own repository nor one
  the installation lists as its code. What is copied in goes through the
  hazard checkpoint like anything else.
- **cat's draft kits** (`draft_kit`). cat writes one into its notebook under
  `kits/<name>/SKILL.md`, in the same form as the group's kits, with a line
  in it saying it is a draft. Text only, as the design's decision 17 asks:
  no script, no file but the one. `find_kits` shows them marked
  `your_own_draft`; the blackboard carries one only on a Brief cat wrote
  itself (`brief.kit-is-cats-draft` otherwise), and a person makes it the
  group's by a pull request in the kits repository. Every report lists them
  with where they are.
- **Choices made here:** the naming scheme for a repository; that nothing is
  granted unless RESOURCES says so; that a runner asks by a file under
  `blackboard/asked/`, which is the one place it can write that the
  blackboard already watches.
- **Not in this stage:** how large such a repository may be and how long it
  is kept (the design says both belong in RESOURCES); a runner's own
  reading of what was made (it is on the ledger, which a runner does not
  read); a draft kit a person has promoted being recognised as the same kit.

## Stage H, as built

Built 2026-12-11, not yet released or shown live. **The slice's second line
(a procedure a group wrote is used by cat) is shown with everything in
memory**, with a scripted model. It is not shown in an organization.

- **What a procedure is.** The steps of one piece of a group's business,
  each with what to do, how, who does it, and the pages it rests on; with
  what cat *cannot* do in it, which cat must say plainly. It is for cat, not
  for a runner, and so is not a kit (kltm, 2026-12-06).
- **Three places hold them** (`cat/procedure.py`), a later winning over an
  earlier: the built-in ones that ship with `cat-core`
  (`cat/catcore/cat/procedures/*.yaml`); the group's own, in `procedures/`
  of its `cat-operations`; and cat's drafts, in `procedures/` of its
  notebook, marked as drafts, which a person makes the group's by moving
  the file. A file in a procedure's place that is not one is left out and
  said to be.
- **The first built-in procedure is `lab-visit`**, carried over from the
  present system's visit playbook: the eight steps of hosting a visitor, in
  the order the work takes, with the long access step second and not last.
  It names no pages, since a page that is right for one laboratory is wrong
  for another; a group's own procedure names them.
- **The record of one piece of work** is an issue on the ledger
  (`kind:procedure`), which cat opens with `start_procedure` for the person
  who asked and keeps with `update_procedure` (a step done or undone, a step
  added, a line of the log, the work closed). **The blackboard owns its
  text:** it holds the `Running` record in its replies and writes the issue's
  body from it, so the two cannot differ, and a change by hand is put back.
  cat only says what changed.
- **It holds status only.** A passport or licence number, a date of birth,
  or a home address is refused by cat before anything is written, and again
  at the blackboard's checkpoint, with a name; the record's own text says so.
- **Only cat opens and keeps such a record** (`procedure.not-yours-to-start`,
  `procedure.not-yours-to-change`); a closed one takes no more.
- **Choices made here:** the record is an issue on the ledger, not a
  repository of its own (the plan lists that as later); the blackboard
  writes the body, which no other record needs; a draft procedure's version
  is the word `draft`.
- **Not in this stage:** purging a record after its event (the plan's later
  note; the removal path exists); a procedure's own sources read into the
  corpus; cat starting a procedure by itself in a cycle.

## Making a release and an install quicker (after the slice, 2026-12-11)

kltm, 2026-12-10: "let's work our way back throught the items you're
holding here, maybe starting with trying to speed our development procedd
up." The blackboard's start took about five minutes at every install.
Timed against C-BRAIN's real ledger, read-only:

| Reading | Seconds | What it is for |
|---|---|---|
| `changed_since`, 7 days | 97 | the journal's list of what arrived while stopped (893 changes) |
| `pushed_since`, 7 days | 92 | the same, for pushes (666) |
| `changed_at`, 7 days | 4 | the sweep's own list of issues to look at (50) |
| one issue with its comments | 2.5 | what the sweep then reads, for each |

So two things were done:

- **The list of arrivals is no longer made on the way in.** It cost 190
  seconds for journal lines that say nothing the sweep's own lines do not
  (each input is handled once, and the sweep records what it did). It is
  made only when the service is asked for it (`list_arrivals`), and the
  `recovered` line now says how long the start took.
- **What a pass settled is kept in a file** (`rules/settled.py`,
  `/var/lib/cat-blackboard/settled.json`). An issue a pass found nothing to
  do on was remembered with GitHub's stamp of its last change, in the
  process only, so every restart read all fifty again at about two seconds
  each. Nothing is decided from the file: an issue it does not name is
  simply read again, and a file that cannot be read or written is no reason
  to stop. The unit and the install script make the directory.
- **A service whose code did not change can be left as it is.** The list of
  what each part is built from is now one list (`install/parts.py`), which
  `tests/what_changed.py` and `cat-install update` both read; update says,
  of each service, whether its code differs between the host's release and
  this one. A service left as it is keeps the older release, which `check`
  reports.

Not done: the start-up sweep still reads each issue in turn (one at a time,
about two seconds each), which is what is left of the five minutes on a
ledger with fifty open test requests. Reading them at once would need the
adapter to be driven by more than one thread, which nothing here does yet.

## Money is a keeper's, not cat's (after the slice, 2026-12-11)

kltm, 2026-12-11, having separated the two kinds of balance RESOURCES was
being asked to carry: financial resources, and "control surface resources
that deal with timing, fan-out, and starvation". The first is "about how
much time or money we can spend on something"; the second "about how cat and
the agents 'control' and 'feel'". On where the money belongs: "there are
budget-enforcers in the system (a la our budget-enforcer repo) that can take
care of runaway and not get the actual money into the agent headspace", and
on how its word arrives: "a hook or cron on the machine that has cat that
just runs budget enforcer scripts and keeps the flag(s) fresh there, where
cat (and/or blackboard api, which is also a real gatekeeper) can see it, but
cannot necessarily mess with it... why not a third keeper-of-the-budget".
Agreed with one correction of his own: "a separated financial service, not an
agent".

Why the two could not share RESOURCES' clock. Its counts are per stretch, and
a stretch restarts whenever a person clears a meeting's report
(`view.stretch_began`, and the test that says so). That is right for pacing,
since the meeting is the re-authorization, and it means `runs_per_stretch`
can never bound a day: three meetings in a day is three times the runs. So
money cannot be counted there, and is not in RESOURCES at all.

What was built:

- **A `Spending` record** in the contracts: a state (`ok` or `stopped`), a
  `good_until`, and optionally the keeper's own sentence and its name. No
  amount, and no money, anywhere in it.
- **A file of the host** (`/var/lib/cat-spending/spending.yaml`), which both
  installs create wedged to `ok` with a `good_until` ten years out and leave
  untouched if it is already there, so an update never re-opens a stop. It is
  root's to write and everyone's to read: the directory is in each service's
  `ReadOnlyPaths` and in neither's `ReadWritePaths`, so cat and the
  blackboard read the keeper's word and the kernel stops either from changing
  it. Until a keeper is installed it says so in its own `reason`.
- **A reader** (`blackboard/spending.py`), used by both services as both
  already read RESOURCES for themselves. It fails safe: a file that is
  missing, unreadable, not a valid record, or past its `good_until` stops
  cat. A keeper that dies, a host that loses its network, or a credential
  that lapses therefore stops the spending it was watching, rather than
  leaving it unwatched. An installation whose environment names no file
  (`CAT_BLACKBOARD_SPENDING`, `CAT_SPENDING`) is not watched and behaves as
  before.
- **The blackboard refuses by name.** `_not_granted` reads the spending
  before the grant, because it holds whatever RESOURCES allows, and refuses
  with `resources.spending-stopped`. It is read only there, so a stop holds
  back what cat starts by itself and nothing else: a run a person asks for
  goes on, which is the soft tier. The hard tier stays where
  budget-enforcer already puts it, at the provider, since disabling a key is
  the only thing that reaches a run already out with the organization secret
  in hand.
- **cat is told, and spends nothing finding out.** A cycle that cannot start
  anything is left alone before the model is asked: it costs no model call,
  which matters when what is stopped is model spend. The group is told once
  per change in its channel, never per cycle. What cat is shown says that it
  may start nothing now, what the keeper said, that this is not cat's to put
  right, and that what people ask of it goes on; no amount reaches cat, and
  its instructions say not to reason about cost or to choose smaller work to
  save a run (`prompt.py`, version 18), which is what kltm asked be kept out
  of "the agent headspace".

Tests: `rules/tests/test_spending.py` (the reader's five cases, cat's own
request refused when stopped and when stale, a person's request going on, a
file that goes missing and comes back, and the spending being read before the
grant), `rules/tests/test_cat_spending.py` (a cycle left alone with no model
call, one message per change, no `$` in what cat says, and an unwatched
installation saying nothing), and one in `install/tests/test_install.py` for
the file's mode, the wedged record's validity, and each unit having the
directory read-only and not writable.

Not built, and deliberately: the keeper itself. kltm, on the order of work:
"we should have a dummy service put in place that is just wedged to 'okay'
and we can test manually toggling it. The next build stage would be having
that driven by some budget-enforcer system and RESOURCEs." There is no dummy
service, because the file and its contract are the whole interface: stage two
adds a unit that writes the same file on a timer, and the blackboard cannot
tell the difference. budget-enforcer today covers Vertex and Bedrock, and
this system's spend is Azure for the model and Azure VMs for machines, so an
Azure arm is needed before there is anything to enforce.

## Wanted, not built: a status report with the accounting in it

kltm, 2026-12-11: "we'll probably want to be able to ask for more 'meaty'
status reports at some point, to get an idea of what has been hot, how many
agents (and what kind) have been thrown at problems, etc. Not a meeting and
not asking anything to stop or be synthesized."

The channel for it exists: a report is a short line in Slack and a document
on the ledger, and the document already carries each line with its heat and
the rules that gave it, what cat started in the stretch with each outcome,
what waits on a person, disputed results, marks, draft kits, incidents, and
every cycle's decision. So this needs no new `ReportKind` and no `/report
full`: the semantics are the status report's own (it stops nothing and asks
nothing), and a document on the ledger has no reason to be terse.

Three gaps against what he described:

- **No runner accounting at all.** `runner_class` appears nowhere in
  `cat/cycle.py`. A count by class, for the stretch and per line, with
  outcomes broken out by class, is the one thing named that is simply absent,
  and `facts()` already walks the launch records it would be counted from.
- **No consumption totals.** A run's `Work` carries `model_calls`,
  `tokens_in`, and `tokens_out`, and nothing sums them into a report. This is
  the home for "what did this cost in countable units", with no money in it.
- **Heat's history is already on the ledger and nothing reads it back.** Each
  cycle's decision record stores per-line heat and the rules that applied, so
  "what has been hot" is a read of the stretch's own decision records in
  sequence, not a new record.

It stays code-written, in the records section: a model summarizing its own
activity gives numbers that are a recollection, which is the one thing that
cannot be used to judge whether the system works. When the ledger is long the
per-line rows will need a cutoff, ordered by heat with the full count stated;
the per-class counts and the totals stay cheap.

## Released and installed as v0.1.0-rc38 (2026-12-11)

The release went by the six steps in `operations/setup-findings.md` with no
hand work beyond them. Both of C-BRAIN's services run it, and `check` reports
nothing differing.

- The image's digest was verified at ghcr.io itself
  (`docker-content-digest` for the tag), not only read out of the build's
  log, which is what that step had said to do.
- `update` added `Explorer.yaml` and `Antagonist.yaml` to
  `runner-templates`, since it writes a class that is missing whether or not
  `--refresh-classes` is passed. It was deliberately not passed: C-BRAIN has
  four trial classes this release does not ship, and a refresh would also
  overwrite a class the group had edited.
- The start-up measured **175 seconds** cold, with nothing to do, against
  about five minutes at rc37, and it wrote `settled.json`, so the next
  restart skips the per-issue reads. What is left of the cost is the sweep
  reading each issue in turn.
- The spending's state was written at the install as designed: root-owned,
  mode 0644, `state: ok`, a `good_until` ten years out, and `cat-install` as
  the keeper. Nothing of it stops anything until a keeper is installed or it
  is turned over by hand.
- The blackboard opened the mode's issue on its first pass at the new
  release (C-BRAIN's ledger #51). Autonomous mode is off: a person turns it
  on there.

The group's first grant is in `cbrain-skunkworks/lab-intent/RESOURCES.md`,
deliberately small so that a whole stretch can be read in one sitting: an
hour, one run at a time, two in a stretch, fifteen minutes each,
`[Lightweight]` only, and half the stretch for cat's own lines. Its prose
says why each number is what it is, and what the widened grant will be.

Not verified: `cat.channel`. cat's Slack app has no `channels:read` scope, so
the id was taken from the two channels cat's own store on the host shows it
has talked in, and the one used after the 2026-12-09 cutover was chosen. A
report in the wrong channel is that inference being wrong.

## What the first autonomous stretch on C-BRAIN changed (2026-12-11)

The first stretch ran end to end: four cycles, two runs cat started by
itself, a meeting cat called because the grant was spent, and a report a
person clears. Both of the slice's lines are shown in an organization, not
only in memory. Four things it taught, each fixed here.

**One word of a person's is one confirmation.** kltm: "I'm noting that it
does a double-confirm, which I think is unecessary given the context (and
adds friction and unecessary human attention)." He had been shown a Brief in
prose, said "Please.", and was then shown the same Brief again and asked to
confirm the go-ahead. The second ask came from `_with_a_brief`, whose `next`
told cat to show the Brief and ask whatever had just been said.

`file_request` now takes `go_ahead`, so the person's one word files the work
and starts it. What does not change: the go-ahead is still theirs, named as
theirs on the ledger with their own message, so a reader of the request sees
whose word started it and can follow the link; and the flag is refused in a
cycle (`go-ahead-is-your-own`), where cat gives its own go-ahead and the
blackboard holds it to the grant. The prompt says it in one line: ask once,
not twice, for the same piece of work.

**A cycle's cost is what it is shown.** The first cycle cost 238,699 tokens
of input and 4,187 of output; the second, 68,285. What a cycle is shown is
read again at every step of its turn, and a ledger grows without bound, so a
cycle is now shown the twelve warmest lines (`LINES`) with eight records each
(`RECORDS`), and told how many colder lines were left out and that
`search_ledger` and `read_request` still reach any of them. Nothing is
hidden; it is not all carried at every step.

**A report a person cannot read to the end tells them nothing.** The first
meeting's report listed forty-one lines, of which thirty-eight were the
system's own `[bot] TEST:` requests, every one at heat 5 (a person spoke, a
result nobody assessed), with the two real lines lost among them. A report
now lists ten lines per list (`REPORTED`) and then one line saying how many
colder ones there are and their heat range. The forty-five test requests were
also marked `/avoid`, which is the mechanism the design already had for
this: an avoided line is cold on purpose and gets nothing.

**Health should say what the keeper of the spending says.** cat's
`/cat/health` named every document it held and nothing of the spending, so an
operator could not see a stop without reading the file on the host. It now
carries `may_start`, the check, and the keeper's own sentence.

Two things measured and not changed. The blackboard handles inputs one at a
time, about six seconds each, and each reply it writes is itself a webhook
event: forty-five comments made by hand became some ninety inputs and about
ten minutes of queue. And a stretch ends on the grant being spent long before
its period, which is what `stretch_s` being a backstop means.

## A report a person reads, and why the ledger cannot simply say less

kltm, 2026-12-11, on the first meeting's report: "the report format is not
great: because it is blended with the blackboard commentary, etc., it's not a
great read. As well, the 'From the records' section it already pretty
unreadable and should probably be reduced or folded away. Better would be a
nice executive summary, exploratory artifact, or at least a link to the
meaningful parts of the ledger." And on the ledger itself: "I am beginning to
worry about the ledger being too verbose as an API... Is this verbosity
useful to CAT?"

**The report.** Rewritten. cat's own short line leads it as a block quote;
then its three sections in its own words; then **What changed**, which names
at most six warm lines (`WARMEST`) and says in one sentence how many lines
there are, how many are warm, and that every line with the rules that gave
it its heat is on `DASHBOARD.md`, which the blackboard already keeps current.
The per-line listing is deleted, not capped: a cap had been added earlier the
same day and a shorter unreadable table is still unreadable. What a person
must answer, what cat started, marks, incidents, and draft kits stay, being
short and actionable.

**Is the prose useful to cat?** No. cat reads the hidden markers, not the
sentences; the prose is for people. But the **comments** are not narration,
and this was found by trying to remove one. A run reporting that it has
started answers nobody: no person asked and cat is not waiting, so it looked
free to drop from the ledger and leave in the journal. With the comment gone
the record stayed at `launching` for ever. `view.state` is reconstructed by
parsing the blackboard's reply comments; the `status:*` label is a projection
of that and not its source. So a reply with no comment loses the state it
carries, and the same reasoning kills every cheap way of saying less:
dropping a progress notice, editing one comment in place (its markers are
lost, and `next_seq` derives event ids from them), and combining cat's three
asks into one (the three replies are three states).

The note is now in `_say` itself: every reply is a comment, so fewer comments
means several replies in one comment, never a reply without one.

**What that leaves, measured.** One simple run (#54) carries ten comments,
seven of them the blackboard's. Of those seven, four answer an ask cat is
waiting on and three answer a synthetic id nobody waits on, but all seven
carry a state or a pin. The way to a few comments in a thread is therefore to
let one comment body carry more than one reply marker, and to have the
blackboard write one comment per handling pass rather than one per reply.
That is contained — only `view.reply_of` and `client.py` build replies from a
comment, and of thirty-nine readers of `view.replies` only `tools.py`'s
`the_blackboard_said` would repeat itself — but it changes how every reply in
the system is read, so it is not in this release, which also carries a
hundred-run stretch: a failure then could not be attributed to either. It is
the next change.

## What the second stretch found: cat could not prepare, and could not say so

The stretch of 2026-12-11 23:35 UTC did real work in its first cycle — an
assessment and a synthesis of three results — and then nothing at all, for
forty minutes: one step a cycle, about 13,000 tokens of input every five
minutes, writing nothing. Four questions a person had filed sat `filed` and
untouched. kltm: "can you expand on why cat is paralyzed again?"

Two defects, one cause.

**Cat could not prepare a person's request.** The rule that cat may never
approve one is right, and came from the first real-model trial, where cat
gave its own go-ahead to a request a person had filed and not approved. But
the instruction written beside it went further — "leave its question to
them: do not start the same work under a request of your own" — and so
forbade cat from *writing the Brief*, which approves nothing and is the one
step that would move the request. A request a person files with no Brief was
therefore the one kind of work cat could neither do nor prepare, and filing
work as a person was the surest way to make it unreachable.

`prepare_request` is the fix: in a cycle, cat writes the Brief on a request a
person filed and left without one, and nothing runs. It refuses cat's own
requests and anything already briefed. The blackboard needed no change — it
never had an author check on a Brief, so the prohibition was only ever in the
instructions. Those now say to prepare it, and that the go-ahead is still
theirs alone (prompt 19).

**And it could not report being stuck.** A meeting is called when no line is
warm, or when only cat's own are. The four waiting questions were warm — a
person had spoken on each — so from the inside there was visible work, and
`meeting_reason` returned nothing. Cat could neither act nor hand back, so it
span. `cats_to_act_on` now says a line whose every open record is a person's
request waiting on that person's go-ahead is not work available, and the new
`MeetingReason` value `waiting-on-people` is what cat reports when every warm
line is of that kind.

Both were found by watching a real stretch; no scripted test had asked about
either, and the second is invisible unless a cycle runs repeatedly with
nothing to do.

## The mode moves into cat, and a report becomes cat's own artifact (2026-12-13)

kltm's correction, quoted in the `operations` plan's section 24, settled what
the mode is: "This is purely a state of CAT; why does anything else need to
know about what cat is doing, except cat and people communicating with it?"
and "The control of the ledger and runner resources is the blackboard api, of
which cat is another consumer." The first consequences — window counts,
`cat.report_every_s`, no issue per stretch — were built on 2026-12-13. This
is the rest of it.

**The mode is cat's own state.** `cat/.../mode.py` holds it: a `State` with
the mode, when the stretch began, what a person last said to do next, what
each cycle decided, why cat called a meeting, and the reports written. It
lives in cat's store under the fact `mode`, so it survives a restart and is
read without asking anything. Anything unreadable there, or written by a
release that kept something else, reads as event-driven, which is the state
that does the least.

Gone from the blackboard with it: `mode_number`, `mode`, `_mode_input`,
`_cohere_mode`, the issue it opened on its first pass, the `Mode` label and
record it wrote, the five operations a person asked with (`set_mode`,
`interrupt`, `request_report`, `clear_report`, `record_report`), the
`/autonomous`, `/event-driven`, `/meeting`, `/report` and `/clear` commands,
the mode row of `DASHBOARD.md`, and the two launch refusals that read the
mode (`launch.not-autonomous`, `launch.meeting-uncleared`) — in `_go` and in
`_launch_held`, which had its own copy. The enum values and the reply
renderings stay, because replies already on a ledger must still read back the
same way and the blackboard's own copy of each must match the comment it was
written as. An issue an earlier release opened for the mode is recognised and
left exactly as it stands, like the stretch issues before it.

**A person controls cat by telling cat.** `set_mode`, `call_meeting` and
`clear_meeting` now write cat's state instead of asking the blackboard.
Telling cat to carry on *before* the report is written waves the report
off, which is the other half of kltm's sentence — a stretch causes a report
unless a person calls it first "(or tell it it doesn't need to)".
`set_mode` to autonomous is refused when RESOURCES grants nothing, which is
where that check belongs: a grant of nothing is how a group stops what cat
starts by itself. Asking for the report when one is already being written is
not an error — the person is told where things stand, and cat notes that a
person asked, so it does not also call a meeting of its own accord for the
rest of the stretch.

**A report is an artifact cat creates.** cat opens an issue for it
(`client.open_report`), writes its body, and carries a `Report` record in it.
The blackboard labels it `kind:report` and does nothing else: no account, no
reply, no closing, and nothing said there asks it for anything. That is the
form-versus-content line — labelling is form, which is the blackboard's; the
words are cat's. kltm left "report repo (or issue, TBD?)" open; this is an
issue, per the encyclopedia plan's section 9, and nothing in it depends on
that choice except where `open_report` writes. Nothing closes a report
issue yet, so they accumulate: a report has no state, so it is never a line
of work and never reaches a cycle or the dashboard, and the cost is a
longer issue list. Closing the stretch's reports when a person tells cat to
carry on is the tidy, when it is worth a release.

**What a meeting cat calls does now.** Calling one used to write to the
ledger, which produced an event that woke cat to write the report. With
nothing written there is no such event, and a wake asked for inside the
running cycle is taken as one that cycle has already seen. So the cycle now
calls the meeting and writes the report in the same pass.

**What this gives up.** A person without Slack can no longer reach cat: the
mode issue was the one place on the ledger where a person could ask cat for a
report or tell it to carry on, and there is no longer any such place. That
follows from the correction — the control of cat is for cat and the people
talking to it — and it is worth stating rather than discovering.

## What an idle night changed (2026-12-22, `v1.0.0-rc22`)

cat answered a person's request well in a thread and then did nothing for
eleven hours, in autonomous mode with nothing running. Five things were
found in reading that night back, and each is a rule now.

**A cycle is told what woke it, and keeps what it was woken for.** The
answer of a lookup the cycle had started came back and woke a cycle; three
reads later the answer was out of what the cycle was shown, and its decision
said the lookup was still outstanding. What a turn is shown is in
`slice-3.md` ("What a turn is shown"). `this_cycle_woke_on` now says which
of the clock, the ledger, a lookup, a person, or the operator began it.

**A cycle leaves a request to the conversation that has it.** The turn in
the thread filed the request; the filing woke a cycle; both wrote a Brief,
and the run was launched on the cycle's. A request a turn under way has
written to, or one a turn wrote to after the cycle read the ledger, is
refused to the cycle's writing tools (`Cat._in_hand`).

**A report's first line is true.** `ask_for_a_meeting` lets cat name one of
the things code looks for (`waiting-on-people`, `all-lines-cold`, ...) so
that it can agree with what code noticed. cat named one for an incident,
which code had not noticed and the sentence did not describe. Code's
sentence for a reason is now said only where code saw the thing in that
cycle, or the reason is one of cat's own three; otherwise the words a person
reads are cat's (`State.why`, `cycle.because`).

**The directive's reader says why it matched** (`reading.Held`, the log's
`directive-held`). The incident that night was a false match, and nothing
said what the reader had taken the text for. `tests/live/try_directive.py`
asks it directly; the answer was a request's number beside "the person's",
read as a study identifier tied to a person, eight times in eight.

**The operator can clear whatever holds cat** (`cat-cat operate`,
`operations/README.md`, "When something is stuck"). Until now the mode had
one door, a person's message in a thread.

## cat is one mind (2026-12-22, `v1.0.0-rc23`)

A result that returned was taken up twice, by the thread it belonged to and
by a cycle, and the two took different stances: the thread asked whether to
start a follow-up while the cycle started one. That was first written here
as something for a person to settle. kltm: "how is this not a bug that we
need to fix? cat should have unitary mind, no?" It was a fault, and it was
built in: the thread's instructions said to end with a question when a
result returned, the cycle's said to act, and neither was shown what the
other had said or done.

One mind is one memory and one stance, and a cycle that begins after the
thread has heard.

- **What cat says in a thread is shown to its next cycle**
  (`Cat._remembers`, the store's fact `said-in-threads`,
  `what_you_said_in_threads`): its words, what it wrote there, and the
  requests it was about. Nothing said in a direct message is kept, since a
  cycle's work is the whole group's to read.
- **What a cycle did on the work of a thread is put in front of cat's next
  turn there** (`Cat._did`, the facts `own-work:<thread>`, `Cat._recalls`,
  an entry of kind `own`): each line it gave its attention, with its
  reason, what it wrote on it, and its decision's summary. A request cat
  filed in the cycle is of the line of what it came from. It is shown once.
- **A turn in a thread is told whether cat is working by itself**
  (`prompt.right_now`, the last lines of its instructions), and that
  settles how it ends when a result returns: working by itself, it says
  what it will take up next and that it will be on the ledger; not, it ends
  with a question. It asks a person only for what is theirs to give.
- **A cycle begins only when no turn in a thread waits or is under way**
  (`Store.take(last)`), so the thread an event belongs to hears first and
  the cycle knows all that was said. A person is still answered while a
  cycle runs: nothing holds a thread, and `Cat._in_hand` covers that case.

`tests/live/try_one_mind.py` runs it with a real model in both modes. With
C-BRAIN's, working by itself: the thread said "I'll take up a
source-grounded replacement in my autonomous work"; the cycle's decision
began "Carried out the replacement promised in the conversation"; and asked
in the thread where things stood, cat answered from what the cycle had
done. Not working by itself, it ended "Shall I make that revision and rerun
it?" and no cycle ran.

Not built: a cycle cannot speak in a thread. What it did reaches the thread
at cat's next turn there, when a person speaks or something happens on a
request of that thread.
