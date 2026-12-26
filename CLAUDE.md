# CLAUDE.md: cat-core

The shared code of the CAT System. The design and the build plan are not
here: they are in the `operations` repository of the group that started the
work (`docs/design/cat-system-plan.md` there; its section 9 is the order of
work, and its section 19 says what this code settled). Read the plan's
section for a part before changing that part.

## Conventions

- **One workspace, seven packages** (`contracts`, `model`, `blackboard`,
  `rules`, `runner`, `install`, `cat`), sharing the namespace `catcore` and one
  version (`VERSION` and each `pyproject.toml`). There is no `__init__.py` at `src/catcore/` in any
  package: adding one breaks the namespace.
- **The contracts' source is `contracts/schema/cat_core.yaml`.** Never edit
  `contracts/src/catcore/contracts/generated/`. After changing the schema run
  `uv run make -C contracts gen`: the workspace's own linkml, never one
  found on `PATH` (an older one writes a different pattern check, `match`
  where this one writes `search`, and the tests still pass). A test fails
  when the generated files are stale.
- **A check has a name and a place, and never the value.** Nothing in the
  validator returns, logs, or raises with the text that failed: it may be
  what the check exists to keep out.
- **A new check gets an example that fails it**, in
  `contracts/examples/invalid/`, whose first line names exactly the checks
  the file fails.
- **The service reaches GitHub through the ledger adapter only**
  (`blackboard/.../ledger.py`, which cat's client uses too), and its
  tests use the ledger held in memory in `rules/tests/board.py`. No test
  uses the network. A call added to the adapter is added to that ledger too,
  and is tried once against GitHub (`cat-blackboard try ...`) before it is
  relied on: the fake agrees with the code, not with GitHub.
- **The blackboard's state is read from its own replies, in the order of
  their numbers** (`rules/.../view.py`). Anything new the blackboard writes
  on an issue is an output: it needs a line in `rules/.../repair.py` for
  what happens when someone changes it by hand.
- **A `View` is folded once** (`view._fold`), from either source: the
  comments (`view.read`) or the blackboard's own copy of its replies
  (`view.of_replies`, kept by `rules/.../trail.py` under the service's state
  directory). A field added to `View` is therefore built the same way from
  both, and `trail.differences` compares every field by name, so a new one
  is covered without being named there.
- **A record is read from that copy** (`blackboard._view`), and the comments
  are what it is rebuilt from. The copy holds each reply with the ids of the
  comment it was written as, because the rules reach a comment by id.
  **Every place the blackboard's own replies change writes to the copy**, not
  only `_say`: rule 3's pin-lost rewrite and containment's reposting do too,
  and a new one must. In the journal, `trail-filled-in` is the rebuild of a
  record the copy holds short; `trail-differs` means the two disagree about
  a reply they both hold, which is a defect in the copy and is put back from
  the comment; `trail-comment-gone` means someone deleted a reply's comment,
  which costs the ledger a line and nothing else, because the copy keeps the
  reply.
- **Progress is in the copy and in no comment** (step 5 of the encyclopedia
  plan, `trail.PROGRESS` and `trail.unsaid`): a launch handed to its runtime
  and a run's report that it started. A kind goes in that set only when the
  account says nothing of it, nobody is waiting for the reply, and it begins
  no work nobody asked for; `test_what_leaves_the_comments_is_what_the_
  account_says_nothing_of` holds the first of those. Two consequences to
  keep in mind. **The comments are no longer a whole record**, so nothing
  may fall back to them: a copy lost with its host is rebuilt from them and
  then has the launch's pin written again from the repository and the run's
  start from the status branch (rules 2 and 3), and a number with nothing at
  it no longer means a reply was deleted, which is why rule 2 fills a place
  only where an input was left unanswered. **A caller reads the state from
  the issue's `status:` label** (`Client.read`), because the replies it can
  read say a run was launched and not that it started. And a copy that can
  be neither read nor written raises `trail.NotKept` rather than falling
  back: that fallback is the one way step 5 could cause a second run, since
  the comments would read a launched run as never launched and its go-ahead
  would be enacted again.
- **An account's rendered sentences and cat's are never mixed**
  (`rules/.../account.py`). The blackboard writes what the records fix; a
  choice among true things is cat's and stands under a heading that says so.
  Two of cat's reach a record's account: its reading of the record, where
  the newest replaces the one before (`record_commentary`), and why a cycle
  of autonomous mode chose that line of work (`record_choice`), where every
  cycle is kept beside the others.
- **What code notices about the work is shown to cat; cat ends the stretch**
  (`cycle.noticed`, and `ask_for_a_meeting`). The length run, the queue, no
  line warm, only cat's own lines warm, every warm line waiting on its
  person: each is arithmetic over the records, and each reaches cat as an
  observation in `what_code_noticed`, marked as an observation and not an
  instruction. Cat weighs it and, where it agrees, calls the meeting itself
  and gives the reason in its own words, which is what a person reads. These
  were verdicts until 2026-12-20, each returning before the model was asked:
  a four-day hold aged every line past the heat window, so the first cycle
  after it was cleared found nothing warm and ended the stretch again, over
  the plan cat had just written. **The heat rules are an aid to cat's
  judgement and never a gate** (kltm, same day); a heuristic standing
  between cat and a judgement is the defect, not the weights.
- **Heat is a judgement, written down as a mark** (`blackboard/heat.py`,
  `v1.0.0-rc19`). It is an agent's evaluation of how interesting or
  valuable a line of work is, a person's or cat's, against what the group
  is and is after and the work so far (kltm, 2026-12-21). The mark on a
  line is its heat, from -3 to 3, and nothing reckons it; a line with none
  is `not judged yet`, which is not cold. Until then heat was a sum of
  eight weighted rules over a window of hours, seven of which read who had
  touched the line and when, so it measured recent attention and fell to
  nothing whenever people were quiet. Three things are now kept apart. The
  heat is the mark. **What code noticed** of a line (the same facts, with
  the records that made each so) is shown to the judge with no weight. And
  **how long a line has gone untouched** is said beside the heat and does
  not move it: time may hint at whether to pursue a line and is not how
  interesting it is. cat judges what a line has come to when it has read
  it, and never that it asked: filing a request earns a line nothing. A
  person's mark stands until a person changes it. **A mark used to be an
  amount added to the sum and is now the heat itself**; no heat mark stood
  on the first installation's ledger when the meaning changed. The notices
  about the whole of the work (`cycle._live`) go by whether a line was
  judged worth attention or something happened on it lately, which is
  about the state of the work and is no line's heat. INTENT's front matter
  still gives `heat.window_h`, how far back what is noticed looks; weights
  given there are read and named as unused.
- **The one thing code still ends a stretch for is cat's own repetition**
  (`cycle.must_report`, `nothing-to-take-up`). It makes no judgement about
  the work: it counts cat's. A cycle that starts and writes nothing is
  counted in cat's own state (`mode.State.idle`), and `IDLE_CYCLES` of them
  in a row reports. Before it, cat woke every twenty minutes for an hour and
  a half to decide again that it had no move (2026-12-14). A cycle that
  writes anything sets the count back to nothing. The other three things
  code decides alone are boundaries, not judgements: not autonomous, no
  grant, spending stopped.
- **A person's go-ahead is for the work, not for one run of it, and it does
  not expire with the turn that gave it** (`parts.py` `_their_go_ahead`).
  Being asked to take work on is the go-ahead for it, and the asking is
  still the asking a cycle later: cat may start, and start again, anything a
  person's go-ahead already stands over, held to the grant like any work of
  cat's own. **A request and its parts are one piece of work**, so that word
  reaches the whole from a part and each part from the whole — filing a plan
  in parts is how a person approves it once. What it does not reach is a
  request nobody ever told cat to carry out, where `launch.a-persons-to-start`
  still refuses. Reading `filed_by` by itself had this exactly backwards:
  cat could start anything it had thought of and nothing a person had asked
  for. Ledger #117 sat `briefed` from 2026-12-16 to 2026-12-21 with its
  person's go-ahead on all three of its parts, cat reporting every cycle
  that it was waiting on them, while 99 of 100 granted runs went unused.
  **A guardrail that fires only where assent is certain is inverted, not
  strict.**
- **A report of cat's own holds nothing up** (`mode.py` `after_report`). A
  report is where cat and the group's people take stock, and it is not an
  end in itself (kltm, 2026-12-21). cat holds, starting nothing by itself
  until a person tells it to carry on, in two cases only: a person called
  the meeting, or cat said in calling for the report that it could not go on
  without an answer (`ask_for_a_meeting` with `wait`). Otherwise another
  stretch begins where the last closed, and the reports nobody has answered
  go with it and are shown to cat. Until then every report held: across its
  first ten, cat worked about ten hours and was held about a hundred and
  seventy-five. **The hold had been doing a second job by accident, which
  was keeping cat from saying the same thing twice**, so that is now said
  outright: once it has nothing to take up cat is `resting`, the clock
  alone does not ask the model again, and `must_report` is quiet until cat
  writes something or a person speaks. **Having nothing to take up is not a
  report at all** (`v1.0.0-rc16`): code counts cat's idle cycles, and at
  enough of them cat says one line in the group's channel, with what it
  last decided, and rests. Two of four reports in one day had said only
  that, and each had held cat until a person cleared it. **A rule that
  changes what holds cat releases what the old rule was holding**
  (`mode.released`): a kept state that holds for cat's own report and says
  nothing of why is from before this rule, and is released at the next
  tick, said in the channel, with a cycle woken at once. `rc13` had left
  such a hold standing on the first installation, and the person who spoke
  to cat that evening was told it was still waiting to be cleared. A
  person's word while cat works by itself (`clear_meeting` outside a hold)
  begins a stretch under it, because a direction given in answer to a
  report that held nothing would otherwise reach nobody. **What bounds work
  nobody is reading is the group's own declaration**: `reports_unanswered`
  in RESOURCES is how many of cat's reports may stand with no person having
  answered, and the report that reaches that many holds cat
  (`holds-unanswered`). It is read by cat and not by the blackboard, which
  knows nothing of cat's reports; left out, the grant's window is the bound.
- **A model is asked by the request its settings name** (`ModelSettings.api`,
  `model/.../responses.py`). Left out it is chat-completions, as it always
  was. `responses` is the Responses request, through `langchain-openai`,
  which is the client the runners call through, so this is also the
  system's one model client reaching cat. It exists because some
  deployments refuse a function tool on chat-completions and take one by no
  other request, which kept cat on the one deployment every run shares: a
  run's tokens then refused a person's message. `cat.model` in the settings
  is what gives cat a deployment of its own. The conversation is rebuilt
  from plain parts at each step, with none of the service's item ids,
  because the thread is cat's and not the service's. `model.chat` is the
  client itself, for an agent framework that takes one. `tokens_cached` on
  a step, a turn, and a cycle's log line is how much of what was sent the
  service had kept from an earlier call.
- **A caller of the blackboard keeps its picture of the ledger between
  readings** (`blackboard/client.py` `records`). A record is read again
  only when the ledger's stamp of its last change is not the one it was
  read at. Before `v1.0.0-rc16` cat read every open record and every one
  changed in thirty days, with all its comments, at each cycle and each
  tick of its clock; measured on the first installation's ledger of 152
  records, 229 seconds, and 6 with the picture kept. Three things keep it
  honest: a reading made within `SETTLED_S` of a record's last change is
  not kept, since the ledger stamps to the second; every record is read
  whatever its stamp says each `CHECK_EVERY_S`, and one found changed under
  an unchanged stamp is logged as `picture differed`, which is a fault to
  look into; and an open record with no stamp in the span is read each
  time. The picture holds nothing the ledger does not and is thrown away
  with the process, so it is not a second record of the work.
- **A turn runs in LangChain's agent, which is the loop DeepAgents is built
  on and the one the runners' agents run in** (`cat/.../turn.py`,
  `model/.../chat.py`). cat's own hand-written loop is gone: every cat and
  crow this system comes from ran on that framework, the runners carried it
  across the rewrite, and cat's was dropped without anybody deciding to.
  What is this system's own is around the loop and not in it. **The thread
  is cat's and cat keeps it**: each turn gives the agent the thread as kept
  (`shown`) and writes back each call before it is made and each result as
  it comes, so a turn the service stopped mid-way goes on from what it had
  done. The limits, the asides, the silence a tool can ask for, and the
  fixed line that says a turn stopped are in `run`. `Chat` is any
  `catcore.model.Model` as the chat model a framework takes, which is how
  the installation's client and the tests' scripted one drive the same
  loop. Four things the framework would do otherwise are said outright:
  **a round's tools are called one at a time, in the order the model asked**
  (`max_concurrency`), because they write to a ledger and to cat's state;
  **every tool cat has is known to the agent and only the offered ones are
  shown**, so that a call for one not offered is refused in the tool's own
  words; **the oldest turns are left out as a turn grows**, by the rule
  `shown` holds a thread to; and **the log's trace id is kept in a context**
  (`contracts/log.py`), because the framework calls tools from a thread of
  its own and carries the turn's context into it. `create_deep_agent` is
  not used for cat: it fixes two pieces of scaffolding, its file tools and a
  general-purpose subagent, that describe tools cat must not have.
  DeepAgents' middleware is made to be put on this agent one piece at a
  time, which is how it is to come to cat, each piece measured.
- **cat keeps kittens of its own, and is not held by them** (`cat/.../kittens.py`,
  `v1.0.0-rc17`). cat is the live mind that holds the bigger picture; a
  kitten holds one task and is kept clear of the rest. A kitten here is a
  light agent in cat's own process, given one thing to look up or read and
  only the tools of cat's that read (`LOOKS`). cat starts one with
  DeepAgents' asynchronous-subagent middleware, the first of its middleware
  on cat, and ends its turn; the kitten's answer comes back to the thread
  that started it as an item of that thread's own (`_kitten_back`), and cat
  answers from it there. With the installation's real model a question that
  wanted thirteen reads cost cat two steps of about eight thousand tokens,
  where reading in its own turn had cost twenty-seven to a hundred and
  seven thousand. **The middleware speaks the Agent Protocol to a server,
  and the server is cat's own**: `kittens.routes` puts as much of the
  protocol as the middleware calls on cat's service under `/kittens`, which
  is not under `/cat/` and so is not what a host's front door lets in, and
  a caller proves itself by a secret made at start. cat is given an address
  for it only where the service listens on the host's own address. **The
  thread is cat's, so cat carries what the middleware keeps** (`async_tasks`)
  from turn to turn in its own store (`Outcome.carried`). **cat is told of
  its kittens in this system's words** (`prompt.LOOKUPS`), given to the
  middleware in place of its own, which had cat hand a person each task's
  id. A kitten that needs a shell, hours, or a machine is still a run of a
  runner class, asked of the blackboard: the blackboard keeps admission,
  the record, and acceptance. **A kitten that is out when cat's service
  restarts is gone with it, and is told to the thread that asked**
  (`_kittens_lost`, `v1.0.0-rc20`): what each kitten was given is kept
  while it is out, and at start each one still out goes to its thread as a
  lookup that did not finish, so that cat reads or starts it again. A
  kitten's answer is the only thing that brings cat back to that thread,
  and an install restarts the service without waiting for it to be idle.
  `tests/live/try_lookup.py` is the trial with a real model.
- **cat is one mind in two places, and the conversation has the request**
  (`Cat._in_hand`, `v1.0.0-rc22`). A cycle and a turn in a thread run at the
  same time. A request that a turn under way has written to, or that a turn
  wrote to after the cycle read the ledger, is refused to the cycle's
  writing tools by name (`in-hand-in-a-conversation`) and listed in what
  the cycle is shown. It is a guard on cat's own two hands and no judgement
  of the work: the next cycle has read what the conversation left. A cycle
  is also told what woke it (`cycle.woke`, `this_cycle_woke_on`), since a
  lookup coming back and the clock coming round otherwise look the same.
- **How cat speaks is SOUL's, and SOUL is a document** (`v1.0.0-rc27`;
  kltm, 2026-12-22, of a day of cat's messages: "it does not sound like I'm
  working with a lab group member on research, but just a bot 'mindlessly'
  reporting things that were done in a formulaic manner", and "there is too
  much code and not enough SOUL"). The cause was in the instructions: they
  opened "You are cat, the assistant ... Research itself is done by
  runners" and gave a list of what to say whenever a result returned, so
  cat spoke that list. Now the instructions say who cat is (a member of the
  group, working on its research, keeping the whole of it in view) and how
  things are done here, and say that on how cat speaks, what it takes up by
  itself, and what it waits for, SOUL is what it follows. A group's
  `SOUL.md` replaces, whole, the one the system ships
  (`cat/.../soul.md`, given as a document where a group has none). **A rule
  about voice or stance is a line of `soul.md`, never a line of
  `prompt.py`**: what a group may want different without a release does not
  belong in the instructions. **What code composes for a channel is the
  least it can be**: what the message is, cat's own lines for people, and
  what follows; never a cycle's record of itself, and never the same thing
  from two sources. **A stance is tried before it is proposed**:
  `tests/live/try_one_mind.py SETTINGS KEY MODE SOUL_FILE` with the SOUL a
  group has and the one proposed, read side by side.
- **What cat says to people is cat's own words; code gives it facts and
  composes no sentence** (kltm, 2026-12-23, reading a status answer code had
  assembled from four fields of a form: "I'm worried that we still pinning
  things to code that could be addressed in SOUL", and of the fixed
  messages in `cat.py`, "why do we want to have these 13 message templates
  at all?"). A sentence code composes is one no group's SOUL can change.
  So: a person who asks about the work as a whole is answered by the turn
  they asked, which reads the state of the work as data
  (`tools.read_the_work`, `cycle.standing`); and when something happens that
  people may need to hear of - a report was written, cat holds, cat rests,
  spending stopped, an operator acted - cat is told the facts and says what
  it judges they need, or nothing (`Cat._says`, the instructions `SAY`).
  **Nothing checks afterwards that cat said them, and nothing is to be
  added that does**: a hook is "a mechanism-of-last-resort when we need to
  force behavior" (kltm, the same day). The order of resort for a miss is
  the facts cat is given, then SOUL, then a trial; a hook only after a miss
  has been seen and those have failed, for one named fact whose omission
  costs something nothing else catches. Every safeguard here is enforced
  elsewhere whatever cat says. **Two kinds of fixed words remain, each
  because the model cannot or must not speak**: the notice that an incident
  was opened (`INCIDENT`: cat's tools can read an item under containment,
  so no turn of the model's runs at that moment), and the lines of a turn
  that failed or reached its limit (`turn.py`). The headings of a report's
  issue are code's too, as a document's form. Try it before a release with
  `tests/live/try_voice.py` (a question, against an installation's real
  ledger, reading only) and `tests/live/try_says.py` (each thing cat is
  told of).
- **An answer goes where the question was asked, from the turn that was
  asked** (kltm, 2026-12-23: "The response to something that's asked for
  should always be in the same thread as the query--just like a human would
  expect", and "any unasked for or mistimed repetition is distracting,
  especially when it is structured text"). A turn cannot wait, so work that
  outlasts it is done by another pass; what must not happen is that the
  other pass also does the telling. cat's state keeps the thread a report
  was asked for in (`State.asked_in`); the written report comes back to that
  thread as an event, as a run's result does (`Cat._report_returns`), and
  the thread's own turn says it, with the conversation in front of it. The
  asking turn is told that this will happen, so it does not answer in full
  twice. **Anything new that a person asks for in a thread and that
  finishes later returns the same way; a pass that did not hear the
  question does not speak the answer.** In the group's channel, what cat
  posts of its own accord is one paragraph at the top level with the rest
  beneath it as a reply (`Cat._tell`), which cat is told and uses as it
  judges.
- **cat keeps one record of what it has said, done, and read, and every
  call is given the recent part of it** (`cat/.../journal.py`; kltm,
  2026-12-23: "It is important for cat to present a unitary mind and present
  itself as such, no matter what the underpinnings are"). cat is separate
  calls of a model, each given one thread's history; what makes them one
  cat is that each is shown what the others said and did. Code writes the
  record, because nothing in it is a judgement: what was said in the
  channels cat is in, whether or not it was for cat ("you would expect a
  lab member reading everything to remember things"), what cat said, and
  what cat did on the ledger. The last three days are given in full and a
  line for each thing back to thirty ("A few days full, then pointers or
  summaries afterwards for a period seems fine for now"); `recall` finds
  the rest. **Anything new that cat says or does goes into it
  (`journal.keep`), and any new kind of call is given it (`Cat._lately`).**
  cat is told that two calls at once do not see each other, which is
  expected and resolves at the next turn. **What may cross between places
  is code's, and the one split is the direct message** (`journal.place_of`,
  `journal.may_see`): nothing said in a direct message is kept, though what
  cat wrote on the ledger from one is ("a dm does not cross, but results of
  a dm do if they end up in the ledger"). That is not secrecy: "DMs are not
  expected to be 'private', just reducing the noise and clutter of the
  group channels." **A channel is a channel whether or not Slack calls it
  private** (kltm, 2026-12-24: "Private channels are fine to be 'public';
  DMs are where the split is"). The first rule, the agent's, confined a
  private channel's talk to that channel; the first installation's one
  channel was a private one, so its cycles were shown nothing said in it. A message a person deletes or changes in Slack is
  deleted or changed here; a person's words that match the identity guard
  are kept as that they spoke and not as what they said; other people's
  words are let go of after thirty days. The group's hazard directive is
  not applied to what is kept: that would be a model's reading of every
  message in a channel. An operator sees how much is kept with
  `cat-cat operate state` and clears it with `cat-cat operate forget`.
  Try it with `tests/live/try_memory.py`. **cat's own notes are entries of
  this record, and not a file** (`keep_note`, `drop_note`; kltm asked "why a
  file and not some other memory device", and no reason for a file stood):
  a note carries where it was learned, so the crossing rule holds for it
  unchanged, two calls at once cannot write over each other, and one note
  can be let go. A note is in front of every call until it is dropped; none
  is kept from a direct message.
- **cat's store is SQLite kept as a write-ahead log, and that is enough
  for one cat on one host** (kltm asked whether SQLite is right and whether
  it allows writes from several threads, 2026-12-23). Any number of threads
  may write and one write happens at a time: every thread of cat's process
  goes through one connection and one lock, and what is slow (a model call,
  a reading of the ledger) is done outside it. As a write-ahead log a
  reader in another process does not block a write, which the default form
  did (`clock not read`, twice, 2026-12-22). **The store is three files
  while the service runs (`cat.db`, `cat.db-wal`, `cat.db-shm`): it is
  copied with `cat-cat copy-store`, never with `cp` of the one file.** It
  stops being right when more than one process or host writes to it.
- **What cat tells a person it will do, something has to make happen**
  (`v1.0.0-rc32`). Asked to go ahead with whatever a lookup found
  promising, cat found it, was refused the filing as `no-person-asked`
  because the lookup's answer and not a person's message had begun that
  turn, told the person "I've kept it for my next autonomous cycle", and had
  no cycle for nineteen hours: it was resting, the clock does not wake a
  resting cat, and a conversation writes nothing on the ledger that would
  (2026-12-23; found by kltm looking for it on the activity page). Two
  rules from it. **A turn that a lookup's answer begins goes on acting for
  the person it answers** (`Cat._asked_by`): a person's go-ahead is for the
  work and does not end with the turn it was said in. **A turn in a thread
  wakes cat's own cycle** where cat works by itself, resting or not, and
  the cycle is shown what cat said there. When a path lets cat say "I will"
  to a person, check what carries it out if nothing else happens.
- **And what it finds comes back to the thread it was promised in**
  (`v1.0.0-rc34`). Told "I'll audit five studies", a person heard nothing
  more in their thread: a cycle did the audit, a request a cycle files
  named nobody and no place, and the result went to the cycle and into a
  report (kltm, 2026-12-24: "if cat is doing nothing, why did it say…").
  Two ways back, both of which bring the event to the thread so that cat's
  own turn there speaks. **A request a cycle files to do what cat said in a
  thread carries that thread** (`said_in`, the handle of the entry of
  `what_you_said_in_threads`; it stays cat's own request, within its
  grant). **A thread in which cat spoke of a request hears what happens to
  it** (`Cat._follows`, `Cat._following`): asked about a check that was
  already out for another thread, cat said "I'll bring back the source",
  which a trial showed nothing would have done. That turn may judge there
  is nothing to say; code brings the event, and cat decides.
- **A run that stops waiting for an outside service has not been failed by
  it, and is not reported as if it had** (`v1.0.0-rc35`). The first real
  OpenScientist request waited in that service's queue for more than an
  hour and fifty minutes; two runs gave up at fifty-five minutes each, the
  blackboard stopped there, and people were told "the outside service's job
  ended without a result". The job finished later, and a run a person asked
  for collected it in four seconds (kltm, 2026-12-25: "openscientist is
  meant to be a major runner"). Three causes, each put right: the cause is
  now `outside-job-still-out`, which says nothing failed and which the
  blackboard starts again by itself up to eight launches, since asking after
  a job costs nothing there; the shipped class has a time of its own, five
  hours, where it had none; and a class at an outside service keeps its own
  time where a Brief names a shorter one (`resources.time_of`), because
  nothing of ours stops the job and a shorter time only makes a run give
  up (cat had given the run one hour). The run's log now says where the
  job stood at the service each time that changed. **When an outside
  service "does not work", read the run's own log for where its job stood
  before believing the cause on the ledger.**
- **A run that reads its pages and returns nothing was failed by something
  around the work, and its log has to say what** (`v1.0.0-rc36`). Two
  requests for a Researcher gave one result in four runs: `did-not-start`,
  `no-output` twice, and one answer whose work had been stopped by a
  refusal from the model service (C-BRAIN, requests 170 and 172,
  2026-12-25; kltm: "We need to have runners working well and as
  intuitively expected in order for this system to work"). The logs of the
  failed runs held two lines, `started` and `failed`. Six causes, each
  found by asking the thing itself, and each put right:
  - **The caller's `max_tokens` is the room for the answer, and the room to
    reason is beside it.** The composing call asked for 6000 and was given
    6000 for both. Replayed four times on the pages the surviving run kept,
    two calls came back empty with all of it spent on reasoning; with room,
    six of six answered, reasoning for 2000 to 4100 tokens and writing 2800
    to 3700. The model layer adds `ROOM_TO_THINK` to what a caller asks
    for, makes a cut-short call again with twice the room, and never asks a
    deployment for more than it has said it writes (`azure._with_room`).
    This is `rc4`'s finding again, one size up: a floor fixed only the
    callers beneath it.
  - **A log that keeps an error's class alone cannot be acted on.** Each
    step of the work is written to the run's log as it is taken, so a run
    that fails afterwards keeps them; a failure says where it happened; and
    what the model service said goes beside the cause (`model.said_of`:
    status, the service's code, the parameter, the start of the message,
    with any address left out). It goes in logs only: a Result and anything
    shown to a person or a model carry the cause alone.
  - **The agent's file tool must never give the model a file.** The
    framework answers a `read_file` of a PDF or a spreadsheet with the file
    itself; the runs' deployment takes text and pictures as a tool's result
    and refuses the rest (`Invalid value: 'file'`), and since every step
    sends the whole conversation again, the work ends there. That refusal
    has the class of the error that stopped r-0172-02; the run's own
    message was never recorded, so that it was this one is inferred. The
    workshop's backend says such a file is not text (`builder._backend`).
  - **A source is as often a PDF as a page, and a run could read none.**
    A browser with no window takes a PDF as a download; that was read as
    "not reached", and the plain request then refused the file as too large
    or decoded its bytes as text. `engines.fetch` now takes the download and
    reads a PDF or a spreadsheet by what its bytes are. **A site's notice
    that it is checking the client is the site refusing, not a page**: six
    of 22 "pages read" by one run were the same 131 characters. The same
    text under a second address is one page, for the work and for the call
    that composes the answer (`read_all`), and the agent is told so.
    **An address this system hands out has to be one it can read back**: a
    search of articles gives each the address of its record at Europe PMC,
    whose site refuses a browser with no window, so such an address is read
    through the interface the search uses (`finders.article`).
  - **A machine whose start did not install the container tool installs it
    itself.** cloud-init runs its package step before its scripts, so a
    machine without the tool is one where that step failed, and the five
    minutes the script waited brought nothing (two machines of 23 since
    `rc10`). `docker-not-installed` is the name for when its own tries fail.
  - **A run waits on the model service where a person's turn would give
    up** (`engines.RUN_RETRIES`). One run's work takes in about
    300,000 tokens a minute, 1.7 to 3.9 million in all; with a second run
    beside it the work of one ended at the service's limit of tokens a
    minute after two retries.
  **Before believing a cause on the ledger, ask the thing itself:**
  `tests/live/replay_compose.py` composes again from the pages a run kept,
  `try_working.py` with the request's own Brief does its work again with
  each step printed, and `try_fetch.py` reads an address as a run does. And
  try more than once: three tries at one Brief ended three ways.
- **cat is one mind: one memory and one stance, in its threads and in its
  cycles** (`v1.0.0-rc23`; kltm, 2026-12-22: "cat should have unitary mind,
  no?"). What cat says in a thread is shown to its next cycle
  (`Cat._remembers`, `what_you_said_in_threads`); what a cycle did on the
  work of a thread is put in front of cat's next turn there (`Cat._did`,
  `Cat._recalls`, an entry of kind `own`); a turn in a thread is told
  whether cat is working by itself (`prompt.right_now`), which settles
  whether it asks what is next or says what it will do; and a cycle begins
  only when no turn in a thread waits or is under way
  (`Store.take(last)`). **Any new place cat acts or speaks from is given
  both halves of that memory**, and an instruction about what comes next is
  written once for both, by the mode. Two sets of instructions that tell
  one model to do different things with the same event are a fault, however
  reasonable each is alone. `tests/live/try_one_mind.py` is the trial.
- **There is a page of what cat has been doing, and it is read-only**
  (`v1.0.0-rc24`; kltm, 2026-12-22: "a read-only interface to understand
  what cat is doing"). **It is an option** (`cat.dashboard` in the
  settings, `v1.0.0-rc26`; kltm: "This should be an 'optional' feature in
  our ecosystem, but I would expect it to be useful to anybody who was
  using runners/kittens"): off where the settings leave it out, and turned
  off, what was written is taken away (`activity.directory`). Serving it is
  a second choice, made on the host. `blackboard/.../activity.py` renders the ledger's
  records a second time, as data: each run with its class, when it started
  and ended, and the first sentence of what it said of itself; each reply
  of the blackboard's as one act, with who it was for; each record with
  what it came from. `cat/.../activity.py` adds cat's own half from its
  log: its state over time, each cycle, each turn, its lookups. cat's
  service writes both with the page into `dashboard/` beside its store on
  its clock (`Cat._shows_activity`), from the picture of the ledger it
  already keeps, so it costs no reading of its own. **Nothing reads the
  data back, and nothing on the page changes anything**: control stays a
  person's word in a thread and `cat-cat operate`. **Nothing on it is
  written with an intent**: a run's two sentences are the request's title
  and the run's own summary as the blackboard quoted it, both already
  through the hazard checkpoint; a title is withheld where its record is
  contained or it matches the identity guard, and so are cat's own words
  about a cycle. **The page (`cat/.../dashboard/index.html`) loads nothing
  from anywhere**: no library, no font, no address but the ledger's links
  and its own data, and every word from the ledger goes in as text. Keep
  it so: it is to be served to a group's people behind their sign-in.
  `cat-cat dashboard --data ... --to ...` makes one file that carries its
  data. After changing the page, render it and look (`operations/README.md`
  has the commands). **Serving it is a service of its own**
  (`install/.../host.py`, `render_dashboard`; `cat-install host --role
  dashboard`): `oauth2-proxy` at one release, checked against that
  release's checksum, asking for a GitHub sign-in that only a member of the
  installation's organization passes, in front of that one directory, which
  it is given read-only by the unit and sees nothing else of cat's. It
  proxies to nothing. It is no part of an ordinary update, and
  `cat-install check` does not look at it yet.
- **The operator has a hand on cat's own state, on the host**
  (`cat-cat operate`, `Cat._operated`, `v1.0.0-rc22`; kltm, 2026-12-22:
  "operations should always be able to unjam or fix state"). A person
  changes cat's state by telling cat in a thread, and that was the only
  way. `operate state` prints it, with the queue and the lookups that are
  out; `wake`, `carry-on`, and `mode` put an item in cat's queue on the
  cycle's own thread, so it is taken between two cycles, and each is the
  act a person has, by `mode.py`'s own rules. A change of mode or a
  carry-on is said in the group's channel. **Anything that only a named
  person can clear is a defect**: when a new kind of hold is added, the
  operator's way out of it is added with it, and `operations/README.md`
  lists them.
- **Whether cat works by itself is cat's own state, and so is a stretch**
  (kltm, 2026-12-13; the `operations` plan's section 24 quotes him). Nothing
  in the blackboard knows the mode or what a stretch is. It lives in
  `cat/.../mode.py`, in cat's own store under the fact `mode`: the mode, when
  the stretch began, what each cycle decided, and what a person last said to
  do next, which goes when the stretch does. A person changes it by telling
  cat so in a channel thread (`set_mode`, `call_meeting`, `clear_meeting` in
  `cat/.../tools.py`); nothing on the ledger carries it and `DASHBOARD.md`
  does not publish it. What the blackboard needs of cat is only that a launch
  is cat's own, which the actor on the input says, and how much cat started
  inside the grant's window, which it reads from the ledger: the grant's
  counts are over a window that ends now, and how long cat works before
  reporting is `cat.report_every_s` in the settings. What reaches the ledger
  from a cycle is the one sentence saying why it chose a line, on the first
  record of that line. An issue an earlier release opened for the mode or for
  a stretch is recognised and left exactly as it stands: no input is taken on
  it and no rule touches it.
- **A report is an artifact cat creates.** cat opens an issue for it
  (`client.open_report`), writes its body, and carries a `Report` record in
  it; the blackboard labels it `kind:report` (`repair.py` `_cohere_report`)
  and does nothing else — no account, no reply, no closing. A person reads it
  and tells cat what is next; nothing said on a report issue asks the
  blackboard for anything. A person who asks in a thread where the work
  stands is answered there by that turn, and nothing is written for it.
- **What a runner's code decides about what it will accept belongs on its
  class definition**, where the blackboard can refuse a Brief it cannot
  carry out and cat can read the limit before writing one. Every run spent
  for nothing so far has been a limit that lived only inside an engine: a
  class that reads only what it is given, which cost requests 57 to 59
  before it became `needs_pages` (and which `v1.0.0-rc3` then took off
  `Researcher`, since a class with a working phase finds sources for
  itself — the rule held, the particular limit stopped being true); a
  class at a version behind the rule that
  read its new field, which cost 84 and 85 before `check` named it; and the
  eight claims an Antagonist takes up (`inquiry.CLAIMS`), which cost 94 and
  95, where the Brief asked for the ninth to the twentieth and the run never
  had them. The Brief can now name them (`Brief.claims`) and the blackboard
  refuses one naming a claim of a record the run is not given, but the bound
  itself is still a constant in the engine: the next such limit goes on the
  definition instead. **And a check that rejects a Result says which thing
  was wrong**, not the nearest general thing. `off-the-subject` alone reads
  as a Brief that was not explicit enough, so cat wrote a sharper one, which
  no wording could fix (`result.verdict-not-asked-for` now says it).
- **What the blackboard refuses still reaches cat** (`cycle.record`,
  `refused`). A refused request never enters the state table, so its state
  is None and the cycle view's "leave out what is empty" filter drops it:
  before `v1.0.0-rc11` cat saw such a record as a title and nothing else,
  and nothing looked at it again — no run to fail, no state to move, nobody
  waiting. The refusal carries the operation and the checks it failed by
  name, which is enough for cat to correct and file again. **Anything that
  ends outside the state table is outside everything that sweeps it**: a new
  way for a record to end that way needs its own way back to cat.
- **A hazard check is added to `rules/.../hazard.py`** and nowhere else. It
  is given texts and returns names.
- **cat's model never writes a name, a link, or an account.** A tool in
  `cat/.../tools.py` takes from the model what a person said they want, and
  code adds who is asked for, the link to their message, cat's account, and
  the time. A tool that writes on the ledger is refused from a direct
  message, and one that carries a person's word is refused in a turn no
  person started.
- **The group's LAB and INTENT are context for cat, never a task.** They
  are `LAB.md` and `INTENT.md` in the organization's `lab-intent`
  repository (`blackboard/.../documents.py`), given to cat's model on every
  turn with the commit each was read at. Nothing in the code may treat an
  INTENT as something to complete or to start work from.
- **cat finds a request's thread from the ledger,** by the message the
  request names, and only for a request its own account filed. Nothing kept
  on cat's host is needed to find it again.
- **Tests of cat with the blackboard are in `rules/tests/test_with_cat.py`,**
  beside the ledger held in memory. Only `rules/tests` is a package: an
  `__init__.py` in another package's `tests` directory takes its name and
  breaks the imports there.
- **What destroys something is repeatable.** A removal is done over from the
  start by the same input when it was cut short, so each of its steps must
  be safe to do twice.
- **What a machine says of itself is read in a fixed order, and a `why`
  outranks the rest** (`rules/.../blackboard.py` `_looked`). A machine that
  is gone, or stopped, is gone; then a `why` the start script wrote, because
  nothing is coming whatever else the machine looks like; only then the
  script's own liveness, and last `start_state`. **`start_state` is
  cloud-init's and the start script runs from cloud-init**, so while the
  script waits to be asked (`machine.WHYS`) cloud-init cannot be anything
  but `running`: it can never mean "still booting" here. Reading it that way
  hung a run for an hour where the same failure had ended in ten minutes
  (`r-0142-01`, 2026-12-21). The general form, worth holding before any
  change to that script: **keeping a machine alive longer changes what every
  signal about that machine means.**
- **A builder's commands are never run as the harness.** The harness of a
  run that builds something holds the run's token and the model's key.
  Whatever touches the builder's directory (a file put there, read there,
  or taken from there, as much as a command) goes through
  `runner/.../workshop.py`, as the workshop's user and with its
  environment. The harness itself opens no path inside that directory.
- **A product's tests are the harness's copy, and the blackboard's
  replay.** Nothing decides from a copy of the tests that a builder's
  command could have changed, or from what a run says of its own tests.
- **A removal reaches every file a log is kept in, so a log is rotated and
  never compressed.** `log.forget` promises that no line keeps the input of
  an event that named it, and a rotated file holds the same raw inputs the
  current one does. `log.kept_in` names them, the logrotate stanza the host
  script writes says `nocompress`, and a compressed one would be outside
  both. Rotation by renaming loses nothing because the log opens its file
  for each line.
- **Nothing is specific to a group.** Names of organizations, hosts, and
  people do not belong in this repository; examples use `example-org`.
- **Credentials are files outside this repository.** The code names the file
  that is missing and never prints a value.

## Before a commit

    uv run ruff check . && uv run pytest -m "not builder"

Gate on the exit codes, not on a piped `tail`. Both of them: three commits
on 2026-12-15 went out green on `pytest` and red on `ruff`, because only the
second half of that line was ever run.

`-m "not builder"` leaves out the tests that build a real product and run
its tests again. They are the slowest in the suite by a wide margin — the
twelve slowest are all of them, about 190 of 480 seconds — so the gate runs
in about two minutes instead of eight. **Drop the `-m` and run the whole
suite before a release, and whenever the change could touch building**
(`runner/.../builder.py`, `acceptance.py`, `workshop.py`, the harness, or
the blackboard's replay of a product's tests).

**Before adding a method to `Cat`, or a constant to `cat.py`, search for
its name.** The file is one class of some sixteen hundred lines, and a
second definition of a name replaces the first without a word from the
linter: `_notes` (2026-12-23) and `FOLLOWS` (2026-12-24) were each defined
twice, and each was found only because a test happened to use the one that
had been replaced.

## Before a release

- **Check in parts first.** `tests/live/README.md`, "What to run when":
  the unit tests, then `tests/live/probe_adapters.py` against the real
  organization (reading only), then `tests/what_changed.py TAG_A TAG_B`.
  Gather fixes into one release. One run through the whole system at a
  stage's end, not for each fix.
- **`operations/release.sh TAG PREVIOUS_TAG` takes a pushed tag to one
  installation** (`operations/README.md`, "Taking a release to an
  installation"): the tag's image and tests, the settings, the update, each
  service whose code differs from what the host runs, and the check. It
  runs the commands `cat-install update` prints, read from its output, and
  `install/tests/test_release_script.py` holds the two to each other. Until
  2026-12-23 this was a script kept in a scratch directory, lost once and
  recovered from a session's transcript.
- **The branch `machines` is what an installation's cloud trusts.** Its
  one file that matters is `.github/workflows/machines.yml`. It is moved
  only on the operator's word, and only when that workflow changes; a
  release's tag does not move it.
- **Whatever is new in a cloud is read back when it is made.** A default
  of the cloud's may not be what an older installation had.

## Where things stand

`docs/slice-1.md` to `docs/slice-4.md`: what each slice must show, what has
been shown, and the choices the code makes.

`operations/setup-findings.md`: what was mistaken, and what was done by hand,
in setting up and updating the first installation. Add to it when an
installation teaches something.
