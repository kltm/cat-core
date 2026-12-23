# Slice 3: cat on the API, and the blackboard reading plain words

What the slice must show is at the end. It is built in stages, each ending
in something that runs. The plan's sections S2, S3, S5, S9, and S11 are what
it builds from.

| Stage | Builds | Ends when | State |
|---|---|---|---|
| A | The operations a person or cat asks about a result, typed: `record_assessment`, `correct_outcome`, `record_answer`. What people said of earlier runs given to the next run. Coherency rule 4 | With no network: each operation in each state has a test | Shown with no network, and live through stage B's checks (an assessment, a correction, what a later run is told). `record_answer` waits for cat's account |
| B | Plain words: one model call reads a comment or an issue as operations and the reading is stated and enacted; a question when it cannot be read; a plain request to stop always works. The hazard directive: one file with three wordings, and the blackboard's reading of it at the checkpoint. The repairs that need a reading. `add_comment` and the quiet mark for an input that asked for nothing | Live on the ledger: a plain comment is read and enacted, a launch included; one that cannot be read gets a question; a plain "stop" ends a run | Shown live, 2026-12-09 UTC, at `v0.1.0-rc9` (below). The hazard directive's reading is shown with no network only: the installation has no directive yet |
| C | The API from cat's side: the client library (read a request, list events, write each typed input), cat's own identity on the ledger, the log for cat in the shared form, the inventory of credentials, and `update` for settings and forms | The installation is updated from the slice 2 release while a run is out, and that run's Result is accepted | Shown live, 2026-12-09 UTC (below): the update, and cat's side as cat's own account |
| D | cat, with a Slack that is faked and a model that is scripted, in four parts (below): D1 the path from a person's message to a result in context; D2 the decision record, the notebook, the three levels of recording an answer, a request a person filed with no Brief; D3 what is carried: the corpus, the index, and the kit reader, the drive, web search, the browser, timed tasks; D4 the service: the adapter to Slack, the two addresses it listens at, and cat's part of `host` and `check` | With a Slack that is faked and a model that is scripted: a person asks, approves, and gets a result in context | D1 and D4 built and shown with no network (below); they are what the slice's first and fifth lines need live. Reading the group's LAB and INTENT was added to the stage on 2026-12-09 and is built (below). Of D3, web search is built (below), the kit reader came with slice 4 stage A, and Drive reads one document a person names; the corpus reader, the index, the rest of Drive, the browser and timed tasks were taken whole as a slice of their own on 2026-12-15 and are built, released as `v1.0.0-rc1` (`docs/slice-3-d3.md`). Nothing of D3 is outstanding. D2 is built, in pieces and not as a stage: the decision record in slice 5 (and its reason moved into the account by encyclopedia step 7), the notebook at `v0.1.0-rc23`, the three levels of recording an answer (`record_answer`, tried with the installation's model, below), and a request a person filed with no Brief (`prepare_request`). Nothing of it is outstanding |
| E | The same, live | Each line of "What the slice must show" is shown | Shown, 2026-12-09, at `v0.1.0-rc14` (below): lines 1 and 5 through Slack; lines 2, 3, and 6 in stage B's and stage C's checks; line 4 with cat's own account through the client, not yet in a conversation in Slack |

## Stage A, as built (2026-12-09)

Shown against the ledger held in memory. The state table has two more
inputs, `assess` and `correct`, and the test that walks it now covers 72
cells.

- **An assessment** is a typed input on the request's issue: `accepted` or
  `disputed`, with a reason, of the result of one run. It is recorded for a
  request whose run is `done`, and refused otherwise. Each assessor's stands
  beside the others'; a second one from the same assessor replaces their
  first; an assessor takes back their own and nobody else's. A runner's
  account is refused.
- **Who the assessor is** comes from the account. When the account is the
  installation's cat (named in the settings) the input may say which person
  cat asks for, with a link to their message; from any other account that
  field is not read.
- **A person's reason stays in their own comment.** The blackboard's reply
  says who assessed, which way, and which run, and does not repeat the
  reason. The assessment with its reason is also a file in the request's
  repository. When the comment is later removed or deleted, nothing on the
  issue still holds what it said.
- **What people said goes to the next run.** When a request is run again,
  the blackboard commits, beside the Brief, how each earlier run ended and
  each assessment of its result with its reason (read from the comment that
  gave it, as it stands then). The file is pinned with the launch and named
  in the envelope; the harness hands it to the engine, and the `reader`
  engine gives it to the model as context that is not a page.
- **A correction** names the outcome a run should have, with a reason. It
  moves a request between the states in which a run has ended, and is
  refused while a run is in progress, when nothing ran, when it changes
  nothing, and from a runner. To `done` it needs a Result in the repository
  that has the form of one, and the blackboard pins it under the tag
  `corrected/<run>`. A correction to `failed` has the cause `as-corrected`.
  The first record stays on the issue; the reply says it was corrected after
  the fact, by whom.
- **An answer record** is an issue cat opens that carries an `Answer` (the
  question, the answer, its sources, whether it is a gap, the earlier
  records it replaces). The blackboard checks it, labels it `kind:answer`
  (and `corpus:gap`), marks each replaced record `superseded` with a pointer
  to the new one, closes it, and says it is recorded. An answer with no
  source that does not say it is a gap is refused; so is one from an account
  that is not cat's, and one that names as replaced something that is not an
  answer record. Nothing written on an answer record is read as a request,
  and closing or reopening it stops nothing.
- **Coherency rule 4.** A label `accepted`, `disputed`, or `corrected` put on
  a request by hand is not an assessment or a correction: the blackboard
  says so once, and leaves the label.
- **Closing an issue the blackboard never filed does nothing.** Before, it
  was answered as a withdrawn request.

Not built here: the wording a person uses in plain words (stage B), and
cat's own use of these (stage D). Open: a removed comment that carried an
assessment leaves the assessment's file, with its reason, in the request's
repository; removal does not yet clear that file.

## Stage B, as planned

Written before it is built, so that the plan is not only in someone's head.

- **Which inputs are read.** A comment by a person on a request, or on an
  open incident, that carries no typed input and no command. Not a comment
  by cat (cat asks through typed inputs), not one on an answer record, and
  not an issue's own text (an issue is filed as a request, as now).
- **One call.** The model is given the request's state, the author's own
  words, what the comment quotes as quoted material, and the hazard
  directive's wording for the blackboard where the installation has one. It
  answers with a reading (`Interpretation`): the operations asked for in
  order, whether it is sure, what is missing when it is not, and whether the
  text holds what the directive names.
- **Code decides.** Each operation of the reading becomes the same typed
  input a script would write, and goes through the same checks and the same
  state table. The reply says it was read from plain words, and as what.
- **A stop is never held up.** A reading that is not sure, one of whose
  candidates is a stop, is enacted as a stop. A sure reading that is not a
  stop is enacted as what it says.
- **A question,** when the reading is not sure and no candidate is a stop:
  one reply, in fixed wording that names what is missing, and nothing
  enacted. The person answers in a new comment.
- **Removal is never read from plain words.** A plain request to remove is
  answered with how to confirm it (`/remove`).
- **An input that asked for nothing** gets no reply. The blackboard marks
  the comment as read with a reaction, so that it is not read again, and a
  reading is never made twice with two different results.
- **When the model cannot be asked,** nothing is decided: the input waits
  and the timer comes back to it.
- **The hazard directive** is one file in the installation's
  `cat-operations` with three wordings. This stage reads the blackboard's
  wording at the checkpoint (inputs, and a Result with its conformance
  reading); cat's wording is used in stage D, and the runner's becomes a kit
  in slice 4.
- **An issue's text edited:** before a Brief exists, it is the request and
  passes the checkpoint again; after, one reply says that the Brief is what
  a run follows.

## Stage B, as built (2026-12-09)

Built as planned above, and shown against the ledger held in memory with a
scripted model. Two things the fakes cannot vouch for were tried:

- **The reading, against the installation's own model** (`cat-blackboard
  try read`, which writes nothing). Of some twenty comments: "go ahead" on a
  request with a Brief read as a go-ahead; "don't stop, go ahead and launch
  it" as a go-ahead; "please stop", "hold on a second", and "never mind,
  drop this" as a stop; "could you run it again with the newer page?" as a
  retry; a comment saying a finding is wrong as a disputed assessment, and
  one praising the result with a reason as an accepted one; "that run did
  finish; it should not say failed" as a correction to `done`; thanks, a
  question to other people, and "keep it going" during a run as asking for
  nothing; on an incident, "it is a made-up value" as a dismissal, and
  "please delete that comment" as a wish for a removal, which is answered
  with how to confirm one.
- **The quiet mark, against GitHub** (`try mark`): the App put its mark (a
  reaction) on a comment and read it back.

What the trial changed: the first wording had a request to keep a running
run going read as a go-ahead, which would have been refused with a reply;
the reading now takes it as asking for nothing. And the trial's own harness
showed a run in progress whatever state it was told, which made "go ahead"
read as nothing; a check that shows the model something other than what the
service shows it says nothing about the service.

**Live** (2026-12-09 UTC, at `v0.1.0-rc9`, on test requests 14 and 15; each
comment was plain words, with no command and no typed input)

| A person wrote | What the blackboard did | Within |
|---|---|---|
| "Looks right to me, go ahead." on a request with a Brief | Recorded the launch and started the runner; the reply says "Read from plain words, as the go-ahead" | 5 s |
| "Thanks, watching this one." during the run | Put its mark on the comment and said nothing | 12 s or less |
| "Maybe redo it, or mark it as wrong? Not sure which." | "Not clear what is asked. Nothing was done", naming what could not be told | 9 s |
| "This result is not good enough: ..." | Recorded a disputed assessment by that person, without repeating the reason | 18 s |
| "Could you run it again?" | Launched a second run, whose `earlier.yaml` holds the first run's outcome and the dispute with its reason; the run was accepted | 5 s to the launch's record |
| "Please stop this run." while a run was in progress | Cancelled the run; its job ended as cancelled | 5 s |
| "The record is wrong here: ... it should be recorded as failed." | Corrected the outcome from `cancelled` to `failed`, after the fact, naming who corrected it | 13 s |

On its first start the service read the three plain comments that earlier
tests had left on the ledger, each as asking for nothing, and marked them.

Choices beyond the plan:

- **A bare command is not read against the hazard directive:** it holds
  nothing to read. A command with text beside it is.
- **An input the model failed to read three times is asked about,** so that
  it is not tried forever.
- **A comment is read as asking for at most four things.**
- **A plain assessment's reason is the comment's own words,** and reaches a
  later run as they stand then.
- **A reply to a plain input says how it was read,** in one line, and its
  marker carries the reading with the model and the prompt's version.

Not built: the repairs that need a reading (what a person meant by a label
or by rewriting a request). The first build says what it is and how to make
it, by rule 4 and by the reply to an edited request.

## Stage C, as built (2026-12-09)

- **The adapter to the ledger, the reading of a request from its issue, and
  the record of an arrival now live with the API's caller side**
  (`catcore.blackboard`), because cat uses them as the service does. The
  service reaches them by their old names. The host's script installs that
  package too.
- **The client** (`catcore.blackboard.client.Client`) is what cat, or a
  script, asks the blackboard through. It writes each typed input as the
  caller's own account, checked before it is written, so a caller learns of
  a failed check of form at once and writes nothing. It reads a request as
  the blackboard's replies give it; the blackboard's answer to one input,
  by the input's id; what was said on an issue past a point; what was said
  on the whole ledger since a time, for a caller that was not running; and
  the event a webhook brings, which counts only when the blackboard's own
  account wrote the comment. The settings name that account.
- **Text from a model reaches the ledger without `@` and without Slack
  ids.** The client takes them out of every text it writes.
- **One writer for the log.** cat, the blackboard, and a runner write the
  same form with the same code (`catcore.contracts.log.Log`); the
  blackboard's journal is that writer under its old name.
- **`update`** brings an installation to the release its settings name. It
  says which release the host runs (the service now states it) and which
  runs are out; it changes nothing while runs are out unless told
  `--no-wait`; it then does what `setup` does in the organization, writes
  the host's files, and prints the two commands a person runs on the host.
  `check` lists a host that runs another release than the settings name.
- **The inventory of credentials** is a file in the installation's
  `cat-operations` (`credentials.yaml`): each credential by name, what it is
  for, which service holds it, where it is kept, and when it expires. Never
  a value. `setup` writes the first one and never writes over it. `check`
  lists a secret the organization lacks, a file the blackboard's host lacks
  (the service names the files it holds), and a credential that has expired
  or will within 30 days.
- **cat's own App.** `cat-install app register --role cat` registers it:
  read on the organization's repositories, write on issues and comments, and
  the ledger's issue and comment events. It cannot write any repository's
  contents.

**Live** (2026-12-09 UTC)

- **An update while a run was out.** Run `r-0016-01` was launched and had
  reported that it started under `v0.1.0-rc9`. `cat-install update` then
  said that one run was in progress and changed nothing; with `--no-wait`
  it wrote the organization's part (the first inventory of credentials) and
  printed the two commands for the host, which were run as printed. The
  service came back at `v0.1.0-rc10` with the run still out, and nine
  minutes later the run's Result arrived and was accepted. This is the
  slice's sixth line, shown from rc9 to rc10. It is not shown from the
  slice 2 release as the line is worded: going back to that release would
  have it misread the test requests that now carry replies it does not
  know.
- **`check` after it:** nothing differs. It now also compares the release
  the host runs with the settings, and the inventory with what is there
  (the organization's secret, and the three files the blackboard's host
  holds, as the service itself names them).

Found live, and fixed: `check` stopped on the real organization, because
the call that lists the organization's secrets used a name the adapter does
not have. The test used the fake organization, which has no such name to
get wrong.

**Live as cat** (2026-12-09, at `v0.1.0-rc11`, whose settings name cat's
account; a script wrote through the client as cat's own App)

- **A request, a Brief, and a go-ahead for a named person** (request 17).
  Each was enacted. The reply to the go-ahead names cat's account, the
  person it asked for, and the link to that person's message. Run
  `r-0017-01` was accepted.
- **cat's assessment beside a person's.** cat recorded `accepted` with its
  reason; a person then disputed the result in plain words. Both stand on
  the request, each under its own assessor.
- **A retry for a named person, and what the next run was told.** Run
  `r-0017-02` was given `brief/r-0017-02/earlier.yaml`, which holds both
  assessments of the first run with their reasons, and was accepted. This
  is the slice's fourth line from the blackboard's side, with cat's account
  as the differing assessor.
- **An answer record** (18): labelled `kind:answer`, closed, and said to be
  recorded. **A later one that replaces it** (19) and says the corpus had no
  source: labelled `corpus:gap` as well, and the earlier record was labelled
  `superseded` with a reply that points to the later one.
- **What was said since a time** listed all of the above in order, across
  the three issues.
- **`check` after it:** nothing differs. The service had handled every
  delivery it received and lost none.

Found live, and fixed after the release that ran: the reply to a request
that cat files for a person named cat alone. It now names the person and
their message, as a go-ahead does, and only when cat's own account filed
the request.

Seen live, and left as it is: cat's App has a webhook address that nothing
serves until cat exists, so GitHub records each of its deliveries as failed.
Nothing reads those deliveries yet.

## Stage D, part 1, as built (2026-12-09)

The path that stage D's end condition names: a person asks, approves, and
gets a result in context. Shown with a Slack held in memory, a scripted
model, and the blackboard's own code answering on the ledger held in memory
(`rules/tests/test_with_cat.py`).

- **A step with tools, in the shared model package.** A caller gives what
  was said so far and the tools on offer, and gets back text or the calls
  the model wants made. The request to the provider is the chat-completions
  one. A model that takes tools only through the provider's other interface
  is not served yet; that is decided when cat's model is named.
- **One queue, people first, kept across a restart.** A person's message and
  an event from the blackboard wait in the same queue; a message is taken
  first; one item at a time is taken from a thread; the same item delivered
  twice is taken once; what was in hand when the service stopped is taken up
  again when it starts, and what the blackboard said meanwhile is asked for
  then (`list_events`).
- **A turn that was cut off goes on from what it had done.** The thread is
  kept after each tool returns. Taken up again, a message that was already
  answered is not answered twice, and one that was only begun continues
  with the results it already had. A write the service stopped in the
  middle of, before its result was kept, can be made twice; nothing prevents
  that yet.
- **The gate.** cat answers a mention, a direct message, and a message in a
  thread it was called into or started itself. It stays out of a message
  that mentions somebody else and of a thread it was told to leave, until a
  mention calls it back. A message left alone is logged with the reason.
  Before a turn in a thread it reads what was said there that it was not
  given (`Cat._catches_up`, since `v1.0.0-rc21`): what stood above the
  message that called it in, and what people said to each other past it
  since, with the files attached to those messages, which `take_attachment`
  reaches. It reads that thread and nothing else of the channel.
- **What a turn is shown.** A thread is shown within a budget of
  characters: its oldest turns are left out, a whole turn at a time, and the
  newest is kept whatever its size. A turn begins with everything that came
  in since the model last spoke (`turn.shown`, `turn._within`, since
  `v1.0.0-rc22`): a lookup's answer and the event that woke cat for it, or
  what people said to each other above a call, are what one turn answers,
  and the turn's own calls and results never put part of that out of sight.
  Before that each message that came in was a turn by itself, and on
  2026-12-22 a cycle woken by its own lookup lost the lookup's answer after
  three reads, recorded the lookup as still outstanding, and rested for
  eleven hours waiting for it. Of what a turn answers, the oldest is left
  out only when that alone is more than the budget.
- **A turn** has a limit of steps (20), of time (300 seconds), and of steps
  for one question across turns that each stopped (60). At a limit the model
  is asked once more, with no tools, for what it has, and code adds a fixed
  line that says it stopped and how to go on. cat never extends its own
  limit. When the model cannot be asked, code says so in fixed words.
- **A turn ends with text, or with nothing.** What the model says with no
  call is posted. To post nothing it calls a tool, with a reason. There is
  no envelope for the model to get wrong.
- **What the model is shown** is the thread as kept: each person's message
  with its time and their name, cat's own posts, and the calls and results
  of the turn in hand. Results of earlier turns are cut short, and past a
  budget the oldest turns are left out whole.
- **The tools are the blackboard's API and nothing else:** search the
  ledger, read a request, file a request with its Brief, file another Brief,
  carry a go-ahead, a stop, a retry, an assessment, a correction, a hazard
  report, keep an answer record, comment. The model gives the words and the
  number. Code gives who is asked for and the link to their message, cat's
  account, and the time. A refusal reaches the model as the failed checks
  by name; a ledger that cannot be reached, as that fact and no text.
- **cat reads a result as the blackboard pinned it.** Its first judgement
  is from the blackboard's reply. When that is not enough it reads the
  Result itself: the file the acceptance pin names, at the pinned commit,
  and only when its content is what the pin says. It records a view of its
  own only of a result it has read.
- **The three levels of recording an answer** are what the model is told:
  nothing for a small answer or one a record already gives; a comment on
  the record that already answered, when it adds something; a new record
  only for an answer that is new and of substance or that a person
  supplied, marked as a gap when the group keeps no source for it. It
  searches the ledger every time, and what it reads there carries the date
  it was filed. Tried once with the installation's model: a fact a person
  supplied was recorded as a gap, and the same question in another thread
  was answered from that record with no new one.
- **Nothing goes onto the ledger from a direct message,** and nothing is
  carried for a person in a turn that no person started. cat's own
  assessment of a result, offered beside a person's, is the one thing it
  records in a turn an event started.
- **An event finds its thread from the ledger.** A request cat files names
  the person's message; the thread is read from that address, and only on a
  request cat's own account filed. cat keeps no table of requests and
  threads.
- **After a result, a mini-meeting:** the event is put into the thread's
  conversation as data, with what the blackboard said of the result, and a
  turn runs, as it does for a run stopped by someone else. For an incident
  code posts fixed words and no model is asked; the incident's content is
  never repeated.
- **cat's log** is the shared one. A turn writes one line: what started it,
  whether it said something, its steps and tokens, and what it read and
  wrote, by request.

**Tried once with the installation's model** (2026-12-09; the Slack and the
ledger still held in memory, so nothing was written anywhere): the model
searched the ledger, filed the request with a Brief, showed the Brief and
asked for the go-ahead, launched on "yes, go ahead", and after the result
said what was found with the passage quoted behind it, gave its view and
the options, and recorded its own `accepted`; a person's disagreement was
then recorded as that person's, beside it. The first try had no way to
read the result itself, and the model disputed a result because the
blackboard's summary of it was short; reading the pinned Result was added
for that.

Found while testing, and fixed: an event's fixed notice was posted again
when the service stopped between posting and marking the event handled; an
event whose turn was cut off would have been skipped and never finished; and
the check that each test can fail (one line of the code changed at a time)
at first could not fail itself, twice.

Left for a later part: an event on a request that names no thread (one a
person filed on the ledger) is logged and not told to anyone; a post to
Slack that fails is logged and not tried again.

## Stage D, part 4, as built (2026-12-09)

Built before parts 2 and 3, because the slice's first line (a person in a
test Slack asks, approves, and gets a result) needs the path of part 1 and a
service around it, and nothing of parts 2 and 3.

- **cat's service** (`cat-cat serve`) listens at three addresses under
  `/cat/`: GitHub's webhook for cat's own App, Slack's events, and its
  health. Each sender is checked by its signature before anything is read.
  What arrives goes into the queue and is answered at once; two workers
  handle the queue. On start it takes up what was in hand and asks what the
  blackboard said meanwhile; a cat with nothing kept asks from when it
  starts, and tells of nothing from before. Until it can start (the ledger or Slack not
  reached) it refuses what arrives, so that the sender sends it again, and
  its health says why.
- **From GitHub it takes one thing:** a new comment on the ledger that the
  blackboard's own account wrote and that carries a reply. The same comment
  on any other repository is nothing to it.
- **From Slack it takes a person's message:** a mention, or a message in a
  channel or a direct conversation it is in. Slack's signature is checked
  with its time, and a request older than five minutes is refused. A
  mention in a channel arrives twice and is taken once. cat's own posts,
  another program's, and a change to a message start nothing; any other
  kind of message is left alone with a line in the log. Slack's one
  question about the address is answered, once its signature is checked.
- **The adapter to Slack** is four calls through Slack's own client
  library: who cat is, post, a message's lasting address, and a person's
  name.
- **The classes a Brief may name** are read from the group's
  `runner-templates` as cat's own App, with what each is for, and read
  again every ten minutes: the group may change them.
- **cat's settings** are in the installation's settings: its account, and
  optionally the group's name as cat says it, a model of its own, and its
  time zone. Its credentials are seven files in a directory of its own on
  the host, readable by its user only.
- **On the host cat is a second service under a second user,** with its own
  directory of settings, its own log and state, and its own copy of the
  release, so that updating one of the two services does not move what the
  other runs. `cat-install host --role cat` writes its unit, the web
  server's lines, and its install script.
- **The Slack app is created by a person from a manifest** that
  `cat-install slack manifest` writes: six scopes (hear a mention, read the
  messages where cat is, post, read a name) and four events.
- **`check --cat-credentials`** also checks cat's App as cat's (what it may
  do, what it is told of, where its webhook goes) and cat's service (that
  it started, its release, its settings, and the files the inventory says
  it holds). A new installation's inventory of credentials lists cat's five
  beside the blackboard's; two services may each hold a file of one name.
  With cat's Slack token in that directory it also asks Slack whether it
  accepts the token and what the token may do, compared with the manifest.

Tried against GitHub as cat's own App, reading only: the group's classes
with what each is for, an accepted Result at its pin, and a search.

`update` looks at cat's service as it does at the blackboard's (the release
it runs, the settings it holds), writes cat's files with the blackboard's,
and prints cat's two commands when cat is behind (since 2026-12-09, after
three releases in which cat's part was done by hand). Not yet: cat's first
install, which was put together by hand (`operations/setup-findings.md`,
section 2), and the installation's runbook, which says nothing of cat.

## Stage E, so far (2026-12-09)

- **The Slack app** was created by a person from the manifest, in the
  installation's workspace. Slack accepts its token and reports the
  manifest's six scopes and no others.
- **Release `v0.1.0-rc12`.** Before the host was touched, cat was installed
  from the tag on the operator's machine with the host script's own lines,
  started with the real credentials, and asked eight things: its health; to
  each of its two addresses an unsigned request (refused), a wrongly signed
  one (refused), and a rightly signed one (taken; Slack's question about the
  address answered with its challenge); and a rightly signed request an
  hour old (refused).
- **On the host:** the blackboard was updated to the release and listed
  what arrived while it was stopped; cat was installed under its own user
  and started; one block was added to the web server's file, which was
  validated and reloaded. The same eight things were then asked at cat's
  public address, with the same answers. The service that was already on
  the host and the blackboard answered throughout.
- **`check`** with both Apps' directories says nothing differs. For cat's
  App it counts only what GitHub sent since cat's service started: cat asks
  the blackboard, on start, for what was said meanwhile, and fifty
  deliveries from before anything served the address would otherwise have
  been listed until fifty newer ones arrived.
- **The slice's first line, shown live** (request 20 of the first
  installation's ledger, 2026-12-09). A person mentioned cat in a channel
  with a question that named a page. cat searched the ledger, filed the
  request for the person (by name, with the link to their message) with a
  Brief for one runner class, and showed the Brief (26 seconds). The person
  said "yes, go ahead"; cat carried it and said the run was launched (12
  seconds). The run was handed to its runtime, reported that it started,
  and its Result was accepted 65 seconds after the launch was recorded. cat
  heard of it through its own webhook, read the pinned Result, and told the
  thread what was found, with the quoted sentence, how well supported it
  was, and its own view (7 seconds after the blackboard's reply). Two
  minutes from the question to the result in context. Read at the receiving
  end: the thread in Slack, and the ledger's issue.
- **Real senders:** Slack's events were taken, and GitHub made twenty
  deliveries to cat after its start, all accepted.
- **What the run showed wrong in cat,** changed after it and not yet on the
  host:
  - cat told the person to say `/go`, the blackboard's word for it. Slack
    takes a message that begins with "/" as a command of its own. The
    prompt now asks for the go-ahead in plain words.
  - cat named the request by its number with no link. Its tools now give a
    request's address, and the prompt asks for the number as a link.
  - cat gave its own view of the result and did not ask for the person's,
    which its prompt asks for. Not changed: one run.
- **The slice's fifth line, in part.** The blackboard's lines (eight) and
  the runner's (two) carried the request and the run in the log's shared
  fields, and so did cat's turn that the result started. cat's two turns
  that a person started named the request only inside the list of what the
  turn wrote, and no run. cat now writes a line for each input it writes,
  under the request, with the id that the blackboard's reply answers, and
  the event's turn names the run; the id for the steps of one input is kept
  for each thread, since cat has two workers. To be shown at the next
  release.
- **The fifth line, shown whole** (request 21, at `v0.1.0-rc14`). Asked
  for the lines that carry request 21 or its run in the shared fields, the
  three logs give fourteen, in order: cat's line for each of the three
  inputs it wrote (the request, the Brief, the go-ahead), each followed by
  the blackboard's reply naming the same id as what it answers; the
  blackboard's dispatch and its record of the launch; the runner's two
  lines; the blackboard's check of the Result and its reply; and cat's
  turn that the result started, with the run. The runner's lines carry the
  run and not the request; the run's name holds the request's number. In
  the same run cat asked "Should I go ahead and start it?" and named the
  request as a link.
- **Seen twice and changed after:** cat gave its own view of the result and
  did not ask for the person's. Its prompt now has it end with that
  question. Not on the host.
- **A thread was told twice, by the operator's trial.** Before the next
  release went to the host, cat was started on the operator's machine with
  the real credentials and nothing kept. It asked the ledger for the last
  hour, found request 20's result, and told the person's thread again. It
  wrote nothing on the ledger. A cat with nothing kept now asks from when
  it starts. `v0.1.0-rc13` was tagged before this was found and was not
  installed.

## Stage D: the group's LAB and INTENT, as built (2026-12-09)

Not in the stage's first list; the plan has cat read them (its section 5).
Built after the group's first drafts of both were read and split.

- **Two documents, each one thing** (kltm, 2026-12-09). LAB says who the
  group is, what it does, and where its things are. INTENT says what the
  group is trying to do overall, and what it values and weighs. One piece
  of work is neither: it is asked of cat, and cat reads it with both.
- **Where they are:** `LAB.md` and `INTENT.md` at the top of the
  organization's `lab-intent` repository, which the group writes. Neither
  is required. `setup` makes the repository, private, with one file that
  says what belongs there, for an installation whose settings name a cat;
  it never writes either document, and `check` says when the repository
  is not there.
- **cat is given them on every turn,** each between its own marks, with
  the commit it was read at, and no more than 24,000 characters of each (a
  longer one is cut and said to be). They are read at start and again with
  the runner classes, every ten minutes.
- **What cat is told of them:** they are context, for writing a Brief that
  fits the group, for saying how a result bears on what the group is doing,
  and for judging how much attention a thing deserves. An INTENT is never a
  task, and cat starts nothing because of one. A runner reads neither: what
  it needs goes into the Brief in cat's words. A place the group marked as
  not settled (`[@Name: fill in]`) is not known, and cat does not fill it.
- **The log's line for a turn names the version of each** it was given.
  cat's health names each document it holds and the commit it was read at
  (never the text), so a person who edited one can see that cat has it
  without asking cat anything.
- **Tried against GitHub as cat's own App, reading only:** an organization
  with no `lab-intent` gives none and no error; the head commit of a
  repository and a file read at that commit; a file that is not there.

**One installation is one lab** (kltm, 2026-12-09, of C-BRAIN's: "for now and
as designed"). There is one LAB and one INTENT, and nothing chooses between
several.

Not built: a rule in LAB binds nobody (cat reads it as context; what the
system must hold to belongs in the hazard directive or in the limits);
RESOURCES and SOUL; and what a piece of
work asked of cat is on the ledger when it is larger than one run.

## Stage D, part 3: web search, as built (2026-12-09)

The first of what is carried, because without it cat has no way to find the
pages a Brief names for a runner to read.

- **One search service,** asked with the installation's own key. Carried
  from the system this one replaces, without its keyless fallback (a public
  page read with no key, often refused from a host's address) and without
  its second route through one institution's gateway.
- **The key is a sixth file in cat's directory, `web-search-key`, and cat
  runs without it.** With no key the tool is not offered to the model, the
  prompt says nothing of searching, and a call is refused by name. The
  host's install script installs the key when it is brought and never asks
  for it; cat's health lists it among the credentials it holds.
- **On a host since `v0.1.0-rc16`** (2026-12-09), with a key lent for the
  trial. One search run there as cat's own user, under the unit's
  restrictions, gave results; no search has yet been made by cat in a
  conversation.
- **What a search gives is places to look:** a title, an address, and the
  few lines the search engine quotes, at most eight, with the standing
  "open web" and a note that nothing was read or checked. cat is told to
  use it to choose the pages a Brief names, to prefer the publisher's own
  page, a journal, or a database, and never to pass on what a result quotes
  as a checked fact.
- **Four searches a turn.** A search that fails says so by the kind of
  failure; the key and the service's own text are never in it.
- **The turn's line in the log** says what was searched for and how many
  results came back.
- **Tried once against the service itself:** three results for a real
  question, and a wrong key refused as `http-401`.

Not built: cat reading a page itself. A page is read by a runner, which
quotes what it found; cat chooses the pages.

## A document to carry out, part 1: what is given with a request (2026-12-09)

A brief for cat is a request whose text arrives as a document (kltm,
2026-12-09: "build the brief"). What is given with a request is copied
into the request's repository and vouched for from its issue. Part 1 is
that, for a document in a repository of the organization. Built, and tried
only in tests so far unless a line below says otherwise.

- **A request may carry files** (`Request.files`, each a `GivenFile`). The
  one who asks names each exactly: a repository of the organization, a
  commit, a path, a checksum, and optionally where the person had it and at
  what version. More can be given later with the operation `give_files`,
  which takes the place of a kept file of the same name; it is refused
  while a run is in progress.
- **The blackboard reads each file at the commit named,** and refuses the
  whole gift when one is outside the organization, is not there, is not
  what its checksum names, or when together they are more than twenty
  files or more than the set size (`limits.given_max_bytes`; five million
  bytes where the settings do not say; a larger gift is refused unread).
  A request refused for its files is not filed.
- **The checkpoint reads every text given.** The identity guard, and the
  installation's hazard directive when it has one. A match contains the
  issue or comment that gave the file, opens an incident, and copies
  nothing; a person's `/dismiss` has it handled again. A file that is not
  text is kept only when its text is given with it, as another file that
  names it (`text_of`): nothing is kept that the checkpoint did not read.
- **The copies are `request/<name>` in the request's repository,** which is
  therefore made at filing for such a request, not at its first launch.
  The reply (`request-filed`, or `files-kept`) carries a `Kept`: the
  commit, and each file's path, checksum, size, and origin, and its text
  links to each copy at that commit.
- **A launch gives the runner what is kept.** The envelope names each file
  (`given`), the launch pin lists each, and a copy that was changed in the
  repository is put back as it was kept. One that is lost (changed, and
  the commit it was kept at gone) refuses the launch until it is given
  again.
- **A runner reads only what its envelope names.** The harness reads each
  given file from its repository and ends the run (`setup`) when one is not
  the file named. The text of each is a page for the engine, before any
  page the Brief names, referred to as `given:<name>` with the standing
  `given`: a person gave it, which is on none of the four levels. A
  finding quotes it exactly like any page, and the text as read is kept
  with the run.
- **cat:** `read_document` reads a text file in a repository of the
  organization at its newest commit (24,000 characters a reading; never
  from a direct message, never in a turn no person started);
  `file_request` and `give_documents` give a document by the name that
  reading gave, and only as this turn read it. Code fills in the commit,
  the checksum, and the address. Prompt version 6.
- **cat's health** also gives the addresses of the installation's
  repositories (`places`): kltm, 2026-12-09, of the health address as
  something people will want to know about.

Not built, of a document to carry out:

- **A document cat cannot read where it is:** a file attached in Slack
  (cat has no place of its own to commit it to: the notebook), a Google
  Doc (no reading of a drive).
- **A runner reading a given file past a megabyte** has not been tried
  against GitHub (the harness asks for the blob when the contents come
  without it).

**Shown live** on C-BRAIN's ledger at `v0.1.0-rc18` (2026-12-09, request
22, filed through the client as cat's own App for a named person): a test
document of 223 bytes in a repository made for trying things was named
with the request; the blackboard filed it and kept the copy in the
request's repository, byte for byte, with the checksum the request named;
the launch pin lists `request/brief.md` beside the Brief and the envelope,
and the envelope names it; the runner (the first-sentence engine, no
model) read it as `given:brief.md`, quoted its first sentence with the
standing `given`, and the Result was accepted. Not shown live: `give_files`,
a refusal, the checkpoint on a given file, and cat reading a document in a
conversation.

Tried against GitHub as the blackboard's own App, in a repository made for
trying things (`cat-blackboard try given`): one commit holding a text, bytes
that are no text, and a file of 1,280,000 bytes; each read back byte for
byte at that commit, and its size had without reading it; a path and a
repository that are not there said not to be.

## A document to carry out: cat's notebook, and a file attached in Slack (2026-12-09)

cat's App writes no repository. What cat must hand over as a file and is
in no repository, it commits to a repository of its own and names there;
the blackboard reads it like any file of the organization. Built, and tried
only in tests unless a line below says otherwise.

- **`cat-notebook`** is made by `setup`, private, with a file that says
  what cat puts there, for an installation whose settings name a cat.
  `check` says when it is not there.
- **cat writes it with a key that can write that repository and nothing
  else** (a deploy key). `cat-install notebook-key` makes the key on the
  operator's machine, into cat's directory of credentials, readable by its
  owner alone and never shown, and gives its public half the right to
  write; `check` says when the key in the directory is not a key of the
  repository. On the host it is one more optional file of cat's
  (`notebook-key`); cat's health lists it. cat never reads the key: ssh is
  given its path.
- **Where an organization allows no such key, an App writes it.** GitHub
  sets up a new organization with deploy keys turned off, and both
  organizations this was tried against were so (found 2026-12-09, when the
  key made for C-BRAIN's could not be given its right: "Deploy keys are
  disabled for this repository"). GitHub's own advice there is an App. So
  the notebook has a second way: an App that may write contents and nothing
  else, installed on `cat-notebook` alone (`cat-install app register --role
  notebook`), whose id and key cat holds as two more optional files
  (`notebook-app-id`, `notebook-app-key.pem`). cat then commits through
  GitHub's API as that App, with no git and no ssh. `check` says when that
  App is installed on all repositories, may not write contents, or may do
  more. With both an App and a key, the App is used.
- **With a key, the writing is git over ssh,** from a clone under cat's own state
  directory. GitHub's host keys are taken from GitHub's API over TLS before
  the first fetch, and ssh refuses any other host. A commit that arrived
  meanwhile is built on, once. A failure names the step, never a program's
  own words.
- **`take_attachment`** takes one file attached to the message cat is
  answering (never from a direct message, never in a turn no person
  started): a text file as it is, or a PDF with its text beside it as a
  second file, at most four million bytes. The identity guard reads the
  text first, and a match keeps nothing. The file is committed under
  `given/<channel>-<message>/`, and is then given with a request by name,
  like a document cat read; a file and its text go together. The tool is
  offered only where cat has a notebook.
- **Slack:** the app's manifest asks for one more scope, `files:read`, and
  `check` says when cat's token lacks it. cat's token is sent to Slack's own
  file host and to no other address, whatever address Slack's answer names.
  Where Slack does not give the file (no scope, too large) cat is told so.
- **A person's message that has files says so to the model,** by their
  names.

**Shown live, in a conversation** (C-BRAIN's Slack, 2026-12-09, 23:02 PST,
`v0.1.0-rc23`): a person attached a Markdown brief of 6,473 bytes to a
message and asked cat to carry it out. cat took the file (Slack gave it,
with the new scope), committed it to `cat-notebook` as the notebook's App,
searched the ledger, and filed request 29 for that person with the file
given and no Brief; 16 seconds later the blackboard had read the file from
the notebook, passed it through the checkpoint, made `r-0029`, kept the
copy there byte for byte, and filed the request. cat answered in the
thread, 32 seconds after the file reached the notebook. Not yet shown: the
parts cat then proposes being filed and run, a PDF, and a refusal.

Not built: a kind of file other than text and PDF; a file attached to an
earlier message of the thread; a hazard directive read by a model before
cat commits (the blackboard reads it when the file is given, and the copy
in the notebook then stays, which a removal says); notes of cat's own, the
other thing the plan gives the notebook.

## A document to carry out: a Google Doc shared with cat (2026-12-09)

Built with a Drive held in memory. **Tried against Google in part**
(2026-12-09, on C-BRAIN's host, as cat's own service user under the unit's
restrictions, with the account the group's earlier cat read with): Google
accepts the key and names the account, and a file never shared with the
account is answered as not shared. **Not tried: reading a Doc**, its export
to Markdown and to a PDF, which takes a Doc a person has shared.

- **cat reads Drive as one Google account of its own** (a service account).
  That account sees a file only when a person shares the file with it: what
  cat can reach in a group's Drive is what its people chose to show it, one
  file at a time. The account's key is one more optional file of cat's
  (`drive-key.json`), which Google's own library reads; cat's health lists
  it. *(Until 2026-12-15 the scope was `drive.readonly` and cat could read
  and nothing else; writing one file into one named folder was added then —
  see the note at the end of this section.)*
- **`take_google_doc`** takes a file by the address a person gave (never
  from a direct message, never in a turn no person started). A Google Doc
  is taken in two forms, Drive's export to Markdown and a PDF of it; a file
  kept in Drive as it was uploaded is taken as it is. Both go the way of an
  attachment: the identity guard reads the text, the files are committed to
  the notebook, and they are given with a request by name, with the file's
  address and its version in Drive as where it came from.
- **A file not shared with cat's account** is refused with that account's
  address, and cat asks the person to share the file with it as a viewer.
  Drive says the same of a file that is not there, so cat does not say
  which.
- The tool is offered only where cat has both a Google account and a
  notebook. Checked against Google's documentation, not against Google: the
  export of a Doc to `text/markdown` and to `application/pdf`, and the size
  limit of an export (10 MB).

Not built: a Sheet, Slides, or any other of Google's own kinds; a folder;
comments and the history of a Doc; reading a file again when it changes
(the person gives it again).

**Writing to Drive (2026-12-15).** A carry-forward that was missed: the
system before this one could put a file in Drive, and this one could not,
which was never decided (plan 25.1; the operator: "There is no 'Exposure'
wrt the gdrive — that is a feature that can can use to communicate"). Now
`file_to_drive` puts one file in the one folder `cat.drive_folder` names,
and the scope is `drive` rather than `drive.readonly`. Not `drive.file`,
which sees only what the app itself made and would therefore hide every
file a person shared with cat, which is cat's whole reason to be there.

Four things bound it. **One folder**: no folder named, no writing, and
reading is unaffected — that is the off-switch. **Only creating**: there is
no update and no delete anywhere in `drive.py`, so nothing a person put in
the folder can be written over; Drive allows two files of one name, so a
repeated name makes a second file. **A channel thread**: the tool calls
`ctx.person`, which refuses a direct message, so a file cat puts where the
group works was asked for where the group could see it being asked for.
**The mark**: every file cat writes carries `CAT_GENERATED` in its Drive
description, and `search` and `folder` leave such files out unless asked
for them (`own=True`). Without it cat writes a summary, searches Drive
later, finds its own summary, and cites itself as a source — worse here
than in the system before this one, because a group's drive holds the
group's own data and cat's notes would sit among it. A person who takes the
mark out has adopted the file, and cat then reads it as theirs, which is
the right way round.

## A document to carry out: a removal takes the kept copies out (2026-12-09)

Built after parts 1 and 2 below it in time, and tried only in tests.

- **A confirmed removal of the issue or comment that gave files takes
  their copies out of the request's repository's history,** by the same
  rewriting a result's removal uses: which commit replaces which, and what
  is taken out, is written on the incident's issue before the branch moves,
  so a removal cut short is finished by the same input.
- **What went with a file goes with it.** Every run that was given a
  removed file has what it returned taken out too (its sources hold the
  file's text, and its findings quote it), and is marked as a removed
  result is. A kept file goes by its path, in every form it had: a later
  file given under the same name goes with the name, and is given again.
- **The replies stand where they stood.** One that kept a removed file is
  posted again without it and says a file was removed; a pin that listed it
  is posted again without it, at the commit that replaced its own.
- **Not while a run is in progress,** as for a result.
- **Left for a person, and said:** each file where the one who gave it had
  put it, and any copy given on to another request, such as a part
  (`given-files-elsewhere`); the replaced commits, until GitHub Support
  removes them.

## A document to carry out, part 2: a request in parts (2026-12-09)

A piece of work that takes several runs is one request, and each run's
work is a request of its own that names it. The state table is unchanged:
a request still has one run at a time, and a part is stopped, run again,
assessed, and corrected where it is, like any request. Built, and tried
only in tests unless a line below says otherwise.

- **A part names its whole** (`Request.part_of`). It is refused when the
  whole is on another ledger, is not a filed request (an answer record, an
  incident, an issue the blackboard has not answered, the part itself), or
  is itself a part: a part has no parts.
- **The whole's issue is told** when a part is filed (`part-filed`) and
  when one ends (`part-ended`), in a reply that lists every part and its
  state and says how many have ended. Each is said once; a part run again
  or corrected is another ending; a part the blackboard starts again by
  itself has not ended. A note missed because the service stopped is
  written by the next pass over the ledger.
- **The whole stays a request like any other.** Its state says only
  whether a run of its own happened: it may have one (to draw the parts
  together, given their results), or none.
- **A part is given what it needs as files,** in the way part 1 built: a
  file the whole keeps, named in the whole's repository at the commit the
  whole's reply names, and an earlier part's accepted result, named at the
  commit the blackboard vouched for. Each part's runner therefore reads
  copies in its own repository, and nothing of another's.
- **cat:** `file_whole` files a request with its documents and no Brief;
  `file_part` files a part with its Brief, giving it the whole's files by
  name (`documents`) and earlier parts' results by number (`results_of`);
  `read_whole` says where each part stands. A part needs a person's
  go-ahead like any request. Prompt version 7.

**Shown live** on C-BRAIN's ledger at `v0.1.0-rc19` (2026-12-09, requests
23 to 25, filed through the client as cat's own App for a named person):
request 23 was filed with the test document and no Brief, and kept it;
request 24 was filed as a part of it, given the document as request 23
keeps it, and ran to an accepted Result; request 25 was filed as a second
part, given the document and the first part's accepted Result, and its
runner read both (`given:brief.md`, `given:result-of-24.yaml`). Request 23's
issue was told four times, in order: part 24 filed, part 24 ended `done`,
part 25 filed (the list then reading 24 `done`, 25 `filed`), part 25 ended
`done` (2 of 2 ended); each ending was written 8 to 10 seconds after the
part's Result was accepted. Request 23 itself stayed `filed`, with no run.
Not shown live: a refusal of a part, a part that failed or was started
again, the next pass writing a missed note, and cat filing a whole and its
parts in a conversation.

**A part that comes after others** (2026-12-09, later; tried only in tests
unless a line below says otherwise). A person approves a whole plan once,
and no later part needs a person in the turn when it starts:

- **A part names the parts it comes after** (`Request.after`), each a part
  of the same request and already filed, so no part comes after itself.
- **A go-ahead for such a part is kept** when a part before it is not done
  (`launch-held`: recorded, with the parts waited for, and nothing
  launched). The blackboard enacts it when each is `done`, in the name of
  the person who gave it, and no other way: a part that failed, was
  stopped, or timed out is still waited for. A stop, or a new Brief, ends
  the kept go-ahead: the person agreed to the Brief that was there.
- **At its launch the part is given what each part before it returned,**
  the accepted Result as `result-of-<number>.yaml`, kept and pinned like
  any given file. This holds for a go-ahead given after they were done too.
- **As many runs as the settings allow** makes a kept launch wait for a
  later pass. A launch missed because the service stopped is made by the
  next pass.
- **Every launch still has a person's go-ahead on the ledger.** cat files
  the plan's parts and carries the person's go-ahead for each in the turn
  the person gave it (`file_part` with `after`); cat starts nothing later,
  and gives no go-ahead in a turn no person started. Prompt version 8.

**Shown live** on C-BRAIN's ledger at `v0.1.0-rc20` (2026-12-09, requests
26 to 28, through the client as cat's own App for a named person): request
26 the whole; request 27 a first part; request 28 a part that comes after
27. The go-ahead for 28 was given first and was kept (`launch-held`,
waiting for 27); 27 was then given its go-ahead, ran, and was accepted; 25
seconds later the blackboard gave 28 the accepted Result of 27, and 4
seconds after that recorded 28's launch in the name of the person who had
given the go-ahead; 28's runner read the document and `result-of-27.yaml`
and its Result was accepted. Request 26 was told of each filing and ending.
Not shown live: a part that waits on one that failed, a kept go-ahead ended
by a stop or a new Brief, the wait for a free run, and a removal of given
files.

Not built, of a request in parts: an ending of the whole other than a run
of its own or a stop; a whole that says which of its parts wait on which.

## What the slice needs from a person

Stages A to D need nothing more. For stage E:

- **A Slack to test in, and the Slack app.** A person creates the app from
  the manifest `cat-install slack manifest` writes, installs it in the
  workspace, and puts two secrets in files: the signing secret (the app's
  settings, under Basic Information) and the bot's token (under OAuth &
  Permissions, once installed).
- **A word to change the host:** a release, cat's service installed beside
  the blackboard's, and one more block in the web server's file.
- **The hazard directive for the first installation,** in its three
  wordings, when the group wants one in effect. A draft exists.
- **Which model cat asks,** when it is not the installation's own. The
  installation's was tried with cat's tools and works.

## What the slice must show

From the plan's section 9, in the organization:

1. A person in a test Slack asks, approves, and gets a contextualized result.
2. A person's plain comment on the ledger is read and enacted, a launch
   included, and one that cannot be read is answered with a question.
3. A plain request to stop ends a run.
4. A person disputes a result, cat's differing assessment stays beside
   theirs, and the reason reaches the next Brief.
5. One piece of work can be followed in the log across cat, the blackboard,
   and the runner.
6. The installation is updated from the slice 2 release while a run is out
   (with `update` told not to wait for it), and that run's Result is
   accepted.
