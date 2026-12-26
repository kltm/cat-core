# What setting up the first installation taught

The first installation was set up beside a group's existing system, in the
group's own organization and on its existing host, over two days in December
2026. The service on the host was installed or updated eleven times in that
time. This is the list of what was assumed and found wrong, and of what was
done by hand because no command did it. Each item says what was done about
it, and where nothing was, what a later setup should have.

It is written from the record of that work (the slices' documents in
`docs/`, and the operator's session notes). Proposals are the agent's and
are marked as proposals.

## 1. Decided before anything was installed

| Assumed | What held |
|---|---|
| A separate test organization is needed while building | The group's own organization was used, on a ledger of its own beside the present system. `setup --note` marks the repositories it creates as on trial |
| The service needs a host and a name of its own | It shares the existing host's name under a path of its own (`/blackboard/`). `host` writes the web server's lines; a person merges them |
| The organization should be tidied first | It was read through the API (repositories, Apps, when anything last ran) and left as it was. The old repositories are archived when the new system takes over, not before: archiving one stops the system that still writes to it |

**Proposal:** a command that reads an organization before `setup` and says
what is there (repositories, Apps, runs in flight), so that this reading is
not done by hand.

## 2. Done by hand, because no command did it

**Once, for the installation**

- **Registering each App needs a person twice:** one confirmation in the
  browser, and an install on all repositories at the address the command
  prints. The second is easy to leave undone: the App exists and nothing
  fails until something tries to act as it. `check --credentials` lists an
  App that is not installed.
- **The web server's stanza was merged by hand:** the file as it was kept
  beside it, the new file validated, and the web server reloaded and not
  restarted, so that the service already on the host was not interrupted.
- **The model's key was carried to the host by hand:** copied without being
  read, compared by checksum on both sides, and the staged copy removed by
  the install script once the installed one matched.
- **The operator's own guard on outgoing writes did not know the
  repositories `setup` had just created,** and refused the first write to
  the new ledger until the operator cleared them. **Proposal:** `setup`
  ends by listing the repositories it created, as the list to clear.
- **A staging directory on the host** was chosen by hand and is now what
  `update` prints.
- **cat's App was registered before cat existed,** because the blackboard
  has to know cat's account to tell what cat asks from what a person asks.
  Its webhook address is served by nothing until cat is installed, so
  GitHub records every delivery to it as failed: about fifty in the first
  ten minutes of use. Nothing reads them yet. **Proposal:** `check` says of
  each App whether its webhook address is served, so that deliveries to an
  address not yet served are told apart from a service that is down.
- **The Slack app's two secrets were asked for by name, and a different
  pair came back:** the bot's token and an app-level token. Slack shows the
  app-level tokens on the same page as the signing secret, and cat uses
  none: it is sent events over HTTPS. The two files were then checked by a
  script written for the occasion (Slack asked whom the token belongs to
  and what it may do). `slack manifest` now names the two values and says
  the third is not used, and `check --cat-credentials` asks Slack about the
  token, compares its scopes with the manifest's, and lists a signing
  secret file that holds a token. That the signing secret is this app's
  own is shown only by Slack's first signed request.
- **The Slack app was named after the code base (`cat-core`), and people
  say `@cat`.** The name was a required argument with nothing to suggest
  one. It is `cat` unless another is given.
- **cat's first install was put together by hand.** `host --role cat`
  writes the unit, the script, and the web server's lines, and nothing says
  what to do with them: a staging directory was made on the host (readable
  by the admin user only), nine files were copied to it (the unit, the
  script, the settings, the App's id, and five secrets, two of the nine
  through links on the operator's machine), their checksums compared, and
  the script run. The web server's block was merged by hand a second time,
  the same way as the blackboard's. cat's five credentials were added to
  the inventory by hand, from the installer's own list. `update` knew
  nothing of cat, and for three releases cat's files were written, copied,
  and installed by hand beside the blackboard's. `update` now looks at
  cat's service, writes its files, and prints its commands when it is
  behind. **Proposal, still open:** `update` or `host` says what a first
  install of cat needs brought to the host, and `setup` adds cat's
  credentials to an inventory that lacks them.
- **cat was started on the operator's machine before the host was
  touched:** the host script's own install lines, run against the tagged
  release in an empty environment, then the service started with the real
  credentials and asked eight things (its health; an unsigned request, a
  wrongly signed one, and a rightly signed one to each of its two
  addresses; a rightly signed request an hour old). The same eight were
  then asked at the public address. Both were scripts written for the
  occasion. **Proposal:** `check` asks the refusals (it needs no secret
  for them), so that a service that accepts an unsigned request is listed.

**For every release** (twelve times)

1. Tag the release, and wait for the runner's image to be built.
2. Read the image's digest out of the build's log.
3. Write the tag and the digest into the installation's settings, and commit
   them.
4. Run `setup` for what the release adds to the organization (labels, the
   runbook).
5. Write the host's files, copy them and the settings to the host, compare
   checksums on both sides, and run the install script as root.
6. Wait for the service to say it has recovered, then run `check`.

`update` now does step 4 and writes and prints step 5. Still by hand: steps
1 to 3, and the copy and the run. **Proposal:** one command that takes a
release's tag, finds its image's digest, writes both into the settings, and
then does what `update` does.

**A file the host did not hold before** (2026-12-09, the key of cat's web
search). `update` writes the host's files and prints the copy, and names no
file that is new and optional: the key was added to the copy command by
hand, and the inventory entry for it was written by hand. The install
script then installed it and removed the copy brought, and `check` found
it held. **Proposal:** `update` is given cat's directory of credentials,
and names each file there that cat's own account of what it holds lacks.

**The group's LAB and INTENT** (2026-12-09). `setup` now makes the
repository and says in it what belongs there. The two documents were put
in by a person, as a commit of their own: no command writes them, by
intent. After that commit nothing said whether the running cat had them:
its log names their versions only for a turn, and a failed reading is the
only other line. cat's health now names each document it holds and the
commit it was read at (`v0.1.0-rc17`). `check` does not compare that
commit with the repository's newest, because cat reads again every ten
minutes and a difference inside that time is expected.

**cat's notebook** (2026-12-09). Three steps after a release that has it,
each safe to run twice: `setup` (makes `cat-notebook`); `cat-install
notebook-key --settings … --cat-credentials DIR` (makes the key in cat's
directory and gives it the right to write); then the key goes to the host
with cat's other files, as any optional file does. The inventory entry for
it is written by hand, as the web search's was. The Slack app's manifest
gained a scope, so the app is saved and installed again in the workspace by
a person; the token keeps its value.

**An organization that allows no deploy keys** (2026-12-09). C-BRAIN's did
not, and neither did the organization the work started in: it is how GitHub
sets up a new organization (its page "Restricting deploy keys in your
organization": "By default, new organizations are configured to disallow
the creation of deploy keys in repositories"). `notebook-key` made the key
file and then failed at giving it its right, with GitHub's own message. The
plan had named a deploy key without this being known. Two ways on from
there, both built: an owner turns deploy keys on for the organization
(Settings, Member privileges, Deploy keys), which changes what every
repository's admin may do; or the notebook is written by an App installed
on that one repository (`app register --role notebook`), which changes no
policy and needs no ssh from the host. **Proposal:** `notebook-key` reads
the organization's setting first and says which way is open, before it
makes a file.

**At need**

- **Going back to an earlier release** was a link moved by hand and a
  restart. It is not a plain undo: see section 4.
- **A line of the service's log was cleared by hand** with the service
  stopped (`cat-blackboard forget`), after a removal left text in it.
- **Classes that exist only for trying the blackboard** were added to the
  group's `runner-templates` with `setup --classes`, and remain there.
- **Test requests were filed by a script kept in a scratch directory,**
  which was cleaned while in use: the next filing posted nothing and a wait
  ran for minutes on a number that did not exist. **Proposal:** the script
  and its texts belong in the repository, beside the test classes.
- **Trying the model from the workstation** needed the installation's model
  key there: a link to it was added to the workstation's directory of the
  blackboard's credentials.
- **cat's side was tried before cat existed** by a script that writes
  through the client as cat's own App: a request, a Brief, a go-ahead for a
  named person, an assessment, a retry, and two answer records. It was
  kept in a scratch directory, as the filing script was.
- **Test issues, test incidents, and a trial repository** were left on the
  ledger and in the organization. Nothing removes them.

## 3. Mistaken, and found only by running it

**In the tooling**

| What was wrong | How it showed | Now |
|---|---|---|
| The classes were generated with another copy of the generator found first on the path | A test said the generated files were stale | The generator is run from the workspace's own environment |
| Two lists of checksums made on two machines were compared in two sort orders | The comparison said files differed that did not | One sort order on both sides (`LC_ALL=C`) |
| `check` counted every failed attempt at a delivery among the last twenty | It reported deliveries from before the service existed, for as long as they stayed listed | A delivery is counted once, as accepted when any attempt was; `app redeliver` asks for the rest again |
| `check` stopped with an error on the real organization | The call that lists the organization's secrets used a name the adapter does not have; its test used a fake organization | Fixed |
| `update` treated a host that ran the right release as up to date | A change of settings alone was not carried to the host | The service states a checksum of its settings, and `update` and `check` compare it |
| `setup` writes the settings into the organization in its own layout | A settings file edited by hand was rewritten, with the same content | Left as it is: the settings given to `setup` are the settings |
| A commit went out with a lint failure | Lint was not part of the gate | The gate is lint and tests, by their exit codes |
| Checks sent to the host as one quoted line broke on their own quotes | A shell error and no check | A script on standard input |

**About GitHub: assumed, and wrong or not written down**

- The sender of a `workflow_run` event is whoever started the run, so the
  end of a run the service dispatched looks like the service's own event.
- GitHub's GraphQL interface leaves `[bot]` off an App's login; its other
  interface and its webhooks put it on.
- A workflow committed seconds earlier is not yet known to GitHub: a
  dispatch has to be tried again after a wait.
- The client library raises when an empty listing is sliced. A new
  repository has no workflow runs.
- A comment's edit history is every text it has had, the first included,
  each whole, newest first.
- The documentation says a file is deleted from a tree by giving it no
  object id. It does not say so of a directory, so files are deleted one by
  one.
- GitHub answers the deletion of a comment with an event that carries the
  deleted text.
- Asking an entry of a listing for a field the listing did not return makes
  one more call for each entry; so does asking for a repository's handle
  each time it is needed.
- Replacing one label with another is two changes, with a moment between
  them in which the issue has neither.
- GitHub's figure for what it bills a run came back as zero for every run.
  The cause is not known.
- A run's conclusion can read as empty in the moment after the run ends.

**In the service, seen only on a live installation**

- The first launch was recorded and never started, and the timer's later
  attempts failed the same way with nothing written down. What the timer
  cannot do is now written to the log.
- The timer's round ran only after a full interval with nothing arriving,
  so steady events would have kept it from ever running.
- A round took about 70 seconds, during which nothing else was answered. It
  now takes about 2 with nothing to do.
- A removal cleared the service's log, and the event GitHub sent for the
  removal wrote the removed text into it again.
- The first start of a release that reads something new reads everything
  already on the ledger: three old comments were read by the model on the
  start of the release that began reading plain words.
- Recovery on start takes about a minute and a half with a week to look
  back over, and the service answers nothing new until it is done. A first
  read of its health came before that and looked like a failure.
- The reply to a request that cat filed for a person named cat alone. The
  test of cat's path filed its request with no person named, so it could
  not have shown this.

**In cat, on its first day live**

- **A trial of cat on the operator's machine told a person's thread a
  second time.** Started with the real credentials and nothing kept, it
  asked the ledger for the last hour, found a result that the running cat
  had told the thread eleven minutes before, and told it again. Before the
  first release that was tried this way, the operator had looked that the
  ledger had been quiet for that hour; before the second, not. A cat with
  nothing kept now tells of nothing from before it started: what happened
  before then is not its to tell, on a first install as much as in a
  trial. **Proposal:** a start that reaches GitHub, Slack, and the model
  and ends without working the queue, so that no trial can act.
- cat told the person to say `/go`, the blackboard's word for a go-ahead.
  Slack takes a message that begins with "/" as a command of its own.
- cat's log named a request only inside the list of what a turn wrote,
  while the blackboard's and the runner's lines carry it in a field of
  its own; and its two workers shared one id for "the steps of one
  input".

**In cat, found before it ran anywhere**

- A scripted model shows the code and nothing of a model. Tried once with
  the installation's real model, cat disputed a result it had no way to
  read: it had only the blackboard's one-line summary. Reading the pinned
  Result was added.
- The inventory of credentials refused two files of one name, and cat and
  the blackboard each hold an `app-key.pem`. The check now takes the holder
  into account.
- A notice posted for an event was posted again when the service stopped
  between posting it and marking the event handled.

## 4. Going back is not a plain undo

A release that writes a new kind of reply leaves replies on the ledger that
the release before it does not know, and that release refuses a reply with a
field it does not know. Gone back to, it would read those requests wrongly
and "repair" them. Twice in the first installation a release could no longer
be gone back past for the requests touched since. The contracts' version did
not change in that time.

**Proposal:** either a reader passes over what it does not know in a reply,
or every release that adds to a reply changes the contracts' version and a
reader leaves alone a reply of a version it does not know. Until one of
these is built, an update is one-way for the requests it touches, and the
runbook should say so.

## 5. Checks that could not have failed, or that showed the wrong thing

Each of these gave a confident wrong answer for a while.

- **A rehearsal run through the method that catches each issue's errors**
  and writes them to the log: a refused write would not have shown.
- **A restored comment compared with its original as two files,** one
  written with a newline at its end and one without: "not restored", for a
  minute, of a comment restored in six seconds.
- **A reply read before it was written:** a fixed wait, then the last
  comment on the issue, which was not yet the one waited for. Wait for the
  thing itself.
- **A label read in the moment between its two changes.**
- **A trial of the model's reading that showed the model a run in progress
  whatever state it was told.** The prompt was changed twice on that
  evidence before the trial was found to be wrong.
- **A log line that said lines were cleared, taken as proof that the text
  was gone.** The text was found by reading every line that named the
  comment.
- **A check that each test can fail, which could not fail itself.** One
  line of the code was changed at a time and the tests run; the first
  version read the tests' output for a word that the quiet output never
  prints, and the second ran into an error in collecting the tests, so both
  reported every change the same way. It is judged by the exit code now,
  after a run with nothing changed.
- **`check` listed fifty deliveries to cat's App as not accepted, on the
  day cat was installed and working.** They were sent while nothing served
  the address, and would have been listed until fifty newer ones arrived.
  For cat's App it now counts what was sent since cat's service started.
  The other way round, "nothing differs" on that day rested on no delivery
  at all since the start.
- **Tests against the ledger held in memory.** It agrees with the code, not
  with GitHub. Each call the adapter makes is now tried once against GitHub
  (`cat-blackboard try`) before it is relied on, and a fault of this kind
  was still found afterwards, in the installer's adapter, which has no such
  trial.

**Proposal:** the installer's adapter gets the same kind of trial as the
service's, and `check` is run against a real organization in the release's
own tests where one is available.

## The outside service (slice 4, stage B; 2026-12-10)

- **A release that adds a secret to the reusable workflow must be on the
  host before the settings name what needs it.** The few lines in a
  request's repository call the workflow at the release's tag and pass the
  service's key as `service_key`; a workflow at an earlier tag declares no
  such secret, and GitHub refuses the call. `update` does both in one
  step, so the order held; settings edited by hand ahead of a release
  would not.
- **A release that adds a class leaves `check` saying the class's file is
  missing** until `setup` (or `update`, which runs it) has been run
  against the organization. That is one write to `runner-templates` as the
  operator.
- **`setup` writes the settings into `cat-operations` in its own form.**
  The clone on the workstation, edited by hand in another form, then
  cannot be pushed without a merge. The file is now written in the form
  `setup` writes before it is committed.
- **The installation's run time limit covers the outside service too.**
  The system before the rewrite waited 110 minutes for an outside job;
  C-BRAIN's limit for any run is 60. The one job run here took 8 minutes,
  and the one earlier job whose record could be read took 13. A job past
  55 minutes is given up and told to stop.
- **The service admits callers by the name they give.** The name the
  earlier system gave is kept in the installation's settings
  (`client_name`), not in this repository. A name that is not admitted
  ends a run as `setup`.
- **A check that each test can fail stood still for forty minutes.** One
  change made a test wait for ever (the wrapper never gave a job up), and
  the check has no limit on one run of the tests. A run that does not end
  is a change caught; it was ended by hand. The check should end a run
  after a set time itself.

## Lightweight (slice 4, stage C; 2026-12-10)

- **Europe PMC's search, ordered by citations, takes 9 to 22 seconds to
  answer a question it has not just been asked** (three askings from the
  workstation), and under a second for one it has. The run allows it 60.
- **A reply that was not the one asked for left no trace in the first live
  run.** Two of three searches failed. The whole run took 49 seconds, so
  the two cannot both have waited out the 40 seconds a search was then
  allowed; beyond that the run recorded only that the place did not
  answer. The status is logged now. A rule for any call
  a runner makes to a place outside: record the status of a failure, not
  only that there was one.
- **The search's documentation could not be read by the fetch tool** (403).
  The interface's behaviour was read from the interface itself: the default
  order is by date, newest first, and `sort_cited:y` in the query orders by
  citations.

## What cat keeps, across an update (slice 4; 2026-12-10)

- **`update` writes the installation's RUNBOOK over the one in
  `cat-operations` when the release's own has changed.** It did so here,
  through the API as the operator. A group that has written its own notes
  into that file would lose them from the newest version (the earlier one
  stays in the repository's history). The file should be the release's
  alone, or the group's alone.
- **The copy is made with the release being installed, not the one
  running:** the earlier release has no command for it. So the first
  update that copies needs nothing of the release it replaces.

## Automatic recovery and the web search (slice 4; 2026-12-10)

- **GitHub's list of issues by label can lag by some seconds.** A run
  ended, its status label was changed, and a listing made ten seconds
  later in the same handling still named it as running. Anything decided
  from such a list just after the blackboard's own write must allow for
  what the blackboard itself has just done.
- **A scratch directory does not outlast a restart of the workstation.**
  The tools for live checks were kept there and were lost. They are in
  the repository now.
- **The settings for a web search name a secret a person has to create:**
  the key is the operator's own, and the installer never handles its
  value. `check` says when the secret is missing.

## Run machines (stage D of slice 4, 2026-12-10)

- **Run the workflow's own lines before the first real use.** Two outside
  reviews and every unit test passed over a line that could not have
  worked: the runner image's entry point is the runner's command, and the
  workflow and the machine's start script wrote the command's name after
  the image's. Building the image on a workstation and running the
  workflow's `docker run` lines against it found it in a minute. The
  workflow's shell steps are now also run in the tests, with a stand-in
  for the cloud's tool.
- **Read what the cloud's sign-in already trusts before designing what it
  should.** The application trusted a repository's branch by name, and the
  blackboard's App can write to every repository of its organization. The
  trust was put in the reusable workflow's own name instead. An entry
  left by an earlier system keeps the old opening until it is removed.
- **`cat-install cloud-trust` and a trial use give the same name, and the
  trial is worth its minute:** dispatching one `look` for a run long ended,
  before any trust exists, shows on GitHub's runner how the job is named
  to the cloud and that the cloud refuses it. A `look` is used, not a
  `list`: the blackboard takes a failed list as reason to ask for another.
- **The directory's issuer has no trailing slash**, as the entries an
  earlier system made show; the cloud tool's own help writes one.
- **GitHub's reference does not say what leaving `use_immutable_subject`
  out of a change does.** `setup` sets it outright.
- **A variable set from a file may keep the file's line end.** The App's
  id is given as `--body "$(cat FILE)"`, which drops it.
- **The probe of a new release's cat needs cat ready**, which took twelve
  seconds; six was too few, and one asking came back 503.
- **A release can go in by halves and the host stays sound** when the two
  releases read the same contracts: cat's service was at the new release
  for some minutes while the blackboard's waited for a person to run its
  install. `check` said so in one line. Each service's install is its own
  command for this reason.
- **GitHub refuses a request for a run's kept archive that asks for a
  file.** The library's own download call sends `Accept:
  application/octet-stream`, and the answer is 415. Asked for as any other
  answer, GitHub gives the address the archive is at, which is then fetched
  with no credential. No test with a stand-in for GitHub could show this;
  the first live list did, in the service's log, within a minute.
- **A machine with no public address in a newly made network has no way
  out.** The cloud's default changed (new networks' subnets are private
  since the API released after 2026-03-31); a network made years ago still
  lets such machines out, so the earlier system never met this. The first
  machine's run did not start, and the reason was read from inside the
  second machine, in its own start log, while it was up. The system's own
  handling of the failure (a look, the end, the deletion, one restart)
  worked unattended and cost two small machines for a quarter of an hour
  each.

- **`update` writes the settings into `cat-operations` itself, and writes
  them afresh.** A comment put in `settings.yaml` by hand does not survive
  the next release: the file in the repository is re-serialized from the
  record, so the comment is dropped while the host still holds the copy that
  had it, and the two then differ by their checksum alone. Found on
  `v0.1.0-rc50`, where a note explaining `cat.report_every_s` was written
  into the file that was installed, and cost two more restarts to put right.
  Anything a group should read about a setting belongs in that repository's
  `RUNBOOK.md` or in `lab-intent`, not in the settings. **Proposal:**
  `update` says, when the settings it writes differ from the file it was
  given by more than their formatting, which of the two the host now holds.

- **A runner class the installation already has is never written over, so a
  guard that a release adds to a class stays off until the class is
  written.** `Researcher` gained `needs_pages: true` at version 3 on
  2026-12-12, which is what makes the blackboard refuse a Brief that names
  no page for a class that reads only what it is given; C-BRAIN still held
  version 2, because `update` writes only a class that is missing and
  `--refresh-classes` is deliberately not passed where a group has classes
  of its own. The refusal was therefore inert on the one installation it
  was written for, and the first autonomous stretch after it spent two runs
  on Briefs that could never be carried out (2026-12-13, requests 84 and
  85, each ended in five seconds with the cause `setup`). The class also
  carries the sentence cat reads when it chooses a class, so cat was
  choosing from a description that did not say the class finds nothing by
  itself. Now: `check` reports a class whose version is behind the one this
  release ships, and says that a rule reading the newer definition does
  nothing until it is written. The version number is what is compared, not
  the file, because the file is the group's to edit.

## The working phase, and what rc3's release taught (2026-12-15)

- **A hand-written copy of a generated file is where drift hides, and it
  misleads the record.** `cat-install slack manifest` generates the Slack
  app's manifest from `SCOPES` in `install/.../slack.py`. C-BRAIN's
  `cat-operations` also holds `slack-app-manifest.yaml`, written by hand,
  and it had gained `reactions:write` while `SCOPES` never had. So the app
  was created from a manifest that asked for seven scopes, `web.seen`'s
  `reactions_add` failed on every call for as long as it existed, and the
  failure was invisible because that call swallows its error on purpose so
  that no turn is lost for an emoji. A note written from the duplicate then
  recorded that "the manifest already declares it", which sent the next
  reader looking for drift between the app and the manifest, where there was
  none: the scope had simply never been asked for. **A generated file should
  not have a hand-kept twin in the installation's repository**; where one
  exists, it is worth deleting rather than reconciling.
- **`cat-install check` is the verifier for a Slack scope.** It reads
  `auth.test`'s `x-oauth-scopes` and names each scope of `SCOPES` the live
  token lacks, so the gap appears the moment the code knows about a scope
  and clears when the app is reinstalled. No release is needed for the check
  to start reporting it.
- **A reinstall for an added bot scope kept the same `xoxb-` token.**
  Slack's own documentation does not say whether it would; the OAuth page
  says only that "each installation can result in additive scopes" and that
  "any new scopes you request will be added to that initial set". On
  2026-12-15 the token's value was unchanged, so nothing on the host had to
  be replaced and no restart was needed. Plan for either: `check` reports a
  changed token as "Slack does not accept cat's token".
- **A grant can be rewritten into something that no longer means what its
  prose says.** C-BRAIN's `RESOURCES.md` withheld `Builder` because it was
  "the only class that takes a machine". `v1.0.0-rc3` put `Researcher`,
  `Explorer` and `Antagonist` on machines too, and all three were already
  granted, so the withholding stopped withholding anything. **A release that
  changes what a class costs should be read against every installation's
  grant, not only against its classes.**
- **Check the sign of a change before calling it one.** The same rewrite
  moved the window from two hours to a day and a run's length from thirty
  minutes to six hours, which reads as expansion; the run *rate* fell
  twelvefold (a hundred per two hours is twelve hundred a day), and
  `runs_at_once`, which is what actually bounds concurrent spend, did not
  move at all. The agent reported the grant as much larger and the operator
  corrected it.
- **Closing finished records woke something that has not stopped.** After 33
  records in final states were closed on the ledger, the blackboard began
  logging `directive-not-read` with `cause: no-output` for one of them
  (request 54, closed and `status:done`), about once a sweep, and it
  survived a restart of the service. It looked like something about that
  record's text; it was nothing of the kind. **Diagnosed the same night, and
  it was the budget:** see the next finding. Request 54 was simply the record
  whose text reached the check most often. Do not read a repeating
  `no-output` as being about the input it names.
- **A budget sized by the length of the answer starves a model that thinks
  before it answers.** `reading.holds` asked the model for one boolean —
  does this text engage the hazard directive — with `max_completion_tokens=200`,
  which is generous for a yes or no. On a reasoning deployment the budget is
  spent on reasoning *first*, so every one of those calls returned an empty
  string with all 200 tokens consumed. The log said `no-output`; and because
  a hazard directive that cannot be read must stop the work, **no request
  whose text reached that check could be enacted at all** — 116 failures
  across 8 records on 2026-12-15/16, presenting as cat mis-chaining its parts
  (an unenacted request is not yet a part, so the part naming it was
  refused). Three lessons:
  - **The floor belongs in the model layer, not at each call site.** Every
    budget in the system had been sized the same mistaken way — by how long
    the answer should be. `model/azure.py` now raises any
    `max_completion_tokens` to `ROOM_TO_THINK = 4000` in both `ask` and
    `step`, so a call site cannot get this wrong again; `reading.py` asks for
    4000 outright.
  - **A fake that agrees with the code proves nothing.** No unit test could
    have caught this: a scripted model answers whatever budget it is handed.
    The number was arrived at by measurement against the live deployment —
    444 reasoning tokens for a short body, 280 for 20k characters, 120 for
    participant text — not by argument.
  - **A fault in a shared check does not present where it is.** It presented
    as cat's fault, cost a round of prompt work aimed at cat, and was found
    only by counting the blackboard's own refusals.
- **A stretch shorter than the grant's window ends a busy stretch on the
  clock.** C-BRAIN ran with `cat.report_every_s: 7200` from the first,
  deliberately small grant. After the grant was rewritten to a day's window
  with six-hour runs (2026-12-15), two hours was shorter than one run the
  same settings permit: on 2026-12-16 cat called a meeting on itself at
  09:00 UTC, 2h04m into a stretch with eleven cycles of live work in it,
  wrote report #136, and then sat in `awaiting-clearance` for four hours with
  the line still hot. Nobody had asked for a meeting. `cycle.meeting_reason`
  checks `a-period` **before** it looks at heat, so the length is not a
  backstop for a quiet stretch — it ends a busy one. **Read
  `cat.report_every_s` against the grant's window whenever either changes**;
  C-BRAIN's is now 86400. Left out entirely, a stretch has no length and cat
  reports when the work wraps or a person asks.
  `check` now says so, by reading the grant in `lab-intent/RESOURCES.md`
  against the settings (`check.reporting_rhythm`).
- **A machine that cannot start the run looks exactly like one that
  finished.** Every way out of the start script stops the machine, so a
  failure before the container runs leaves the same three facts a completed
  run leaves: power off, no process, nothing said. Of the eight looks that
  found a machine without its run on C-BRAIN, seven reported `found: true,
  power: stopped, script_alive: null` — the null because a stopped machine
  cannot be asked anything, so the look's own two lines never ran. Six of
  cat's first eleven meetings were called for a run that would not start, and
  none of them could say more than that. The evidence was always there and
  always lost: the script writes why to `/var/log/cat-run.log` on the
  machine, and the blackboard deletes the machine as soon as it has looked.
  Since 2026-12-20 the script writes one of its own names for why to
  `/opt/cat/why` (`machine.WHYS`), waits an hour before stopping when it has
  written one so that a look — which comes no sooner than `silent_after_s`
  — still finds the machine up to ask, and the look reads it as a third line
  of fixed form. A machine can write anything there, so only a name the
  script itself writes is carried. **The look's text is in the workflow the
  cloud trusts**, so this one reaches an installation only when the branch
  `machines` is moved.
- **Nothing bounded either service's log.** The blackboard wrote 89.1 MB in
  eleven days, 83% of it the raw webhook bodies it keeps on purpose
  (`received`, 13.9 KB each) and 13% the line per issue the startup sweep
  writes, which `cat-blackboard listed` reads. Neither is waste; there was
  simply no rotation, and a log that fills a host's disk stops the service it
  belongs to. The host script now writes a logrotate stanza for each service.
  **It does not compress**, because a removal rewrites every file the log is
  kept in (`log.kept_in`) and cannot rewrite a compressed one — rotation
  would otherwise quietly defeat the promise that no line keeps the input of
  an event that named it.
- **The blackboard counted none of its own model calls.** 31,798 log entries
  on C-BRAIN and not one token among them, while cat's log and every run's
  `Spent` carry theirs. It asks what an input meant, whether a Result answers
  its Brief, whether a receipt bears out its claim, and whether a hazard
  directive holds — from four places and never in one bounded stretch, which
  is why there was no turn to count against. `model.Counted` wraps the model
  and `rules/cli.py` writes an `asked` line per call, since for this service
  the call is the unit.
- **Why a run on a machine never started: the container tool was not up
  yet.** The rules that close the cloud's own addresses to containers hang
  off `DOCKER-USER`, a chain dockerd makes when it starts; the start script
  runs from cloud-init's `runcmd`, while the package is still installing.
  The script gave it eighty seconds inside the rules' own retry loop and
  then refused to start the run, which is right - a run must not reach the
  machine's cloud identity - but it was all anyone could see. `r-0142-01`
  said it outright on 2026-12-21 (`why: cloud-addresses-not-closed`), the
  first run since 2026-12-10 that could, and the six before it had shown
  only `power: stopped`. Docker now has its own budget of five minutes
  (`v1.0.0-rc10`), `DOCKER-USER` is made if it is still missing, and
  `docker-not-ready` is a third name the script can give for itself.
- **`start_state` cannot mean "still booting" while our own script waits.**
  It is cloud-init's, and the script runs from cloud-init, so `rc6`'s wait
  holds it at `running` for the whole hour. The blackboard read that as a
  healthy machine and `r-0142-01` sat in `launching` for an hour where the
  same failure used to end in ten minutes - a fault `rc6` introduced while
  fixing the one that hid the cause. A look that carries a `why` is now read
  as gone whatever else it says (`v1.0.0-rc10`). **A change that keeps a
  machine alive longer changes what every signal about that machine means.**
- **`update` refuses while a run is out, and that was right even here.**
  `v1.0.0-rc9` was tagged, built and never installed: the run it would have
  fixed was the run holding the gate shut. The escape is `--no-wait`, whose
  documented reason - a Result that arrives is checked by the new release -
  holds for a wedged run too. The release that follows carries both.
- **A refused request is invisible to everyone, including cat.** The
  blackboard refuses what fails a check and says which, by name; the record
  then has no state, because it never entered the state table. Cat's cycle
  view drops empty fields, so the record reached cat as a title and nothing
  else, and nothing in the system looks at it again: there is no run to
  fail, no state to move, and no person waiting to be reminded. #119 and
  #122 sat that way from 2026-12-16 to 2026-12-21, refused for
  `request.after-not-a-part`, while cat worked around them and an agent put
  them on a list of things for a person to do. Since `v1.0.0-rc11` the
  refusal reaches cat with the checks it failed, and cat files the request
  again corrected, or says in a thread what it cannot satisfy. **The general
  form: a record the system refuses still has work in it, and anything that
  ends outside the state table is outside everything that sweeps it.**

## The settings file has a form, and a night's upgrade has a time (2026-12-21)

- **`update` writes the organization's `settings.yaml` in a form of its
  own, and that copy is the one to keep.** The keys are in the contract's
  order. A file edited by hand holds the same settings in another form, and
  three places then have to agree: the organization's copy (compared by
  `check` with the form `update` writes), and each service's copy on the
  host (compared by checksum with the file given). For `v1.0.0-rc14` a block
  was added by hand in a different place from where the form puts it,
  `update` wrote the organization's copy correctly, and the hand-edited file
  was then committed and rebased on top of it: the block was in the file
  twice, and that was pushed. `check` said three things differed and was
  right about all three. The order that avoids it: edit, run `update`, then
  in the operations clone `git checkout settings.yaml && git pull`, and give
  the host that file. `update` now says so when the file it was given is not
  in the form it wrote. **Until the earlier release it had worked by luck:
  each edit had changed a value on a line the form already had.**
- **An install must not overlap the host's nightly package upgrade**
  (`apt-daily-upgrade.timer`). On 2026-12-09 it ran in the same minute as an
  install, re-executed systemd, cut the install script's connection, and
  restarted a service a second time. Its time is randomized within about an
  hour, so read the next run from the timer on the host
  (`systemctl list-timers apt-daily-upgrade.timer`) and do not trust a
  remembered window: this was carried for twelve days as a fixed half hour
  with nothing saying why, and read to the operator as a rule nobody had
  made.

## Runs that read their pages and returned nothing (2026-12-25)

Two requests for a Researcher gave one result in four runs. What had been
assumed, and what was found by asking each thing itself (`CLAUDE.md` has
what was done about each, under `v1.0.0-rc36`):

| Assumed | What held |
|---|---|
| The floor under every call (`rc4`) had settled how much room a model has | It settled the callers beneath the floor. The composing call asked for more than the floor and was given exactly that, for reasoning and answer together: two calls of four came back empty. |
| A failed run's log says why it failed | It held `started` and `failed`. The steps of the work were written only with a Result, and an error was kept by its class alone. |
| What stopped the work of a run can be found afterwards | The run's machine is deleted and the message was never written down. It was found by reading the agent framework's file tool, which gives a file that is not text back as the file, and asking the deployment whether it takes one: it does not. |
| When the machine's script runs, the container tool is still installing (the script's own comment) | cloud-init's package step is the first of its last stage and its scripts are near the end, read from `/etc/cloud/cloud.cfg` on a host of the same release. A machine without the tool is one where that step failed, and waiting brings nothing. |
| An answer with status 200 is the page | Six of one run's 22 pages were a site's notice that it was checking the client. |
| An address a search here gives is one a run can read | The search gives the record's address at Europe PMC, and that site refuses a browser with no window. |
| A run reads PDFs | It read none: a download was "not reached", and the bytes were then refused as too large or decoded as text. |
| One try that goes well shows the thing works | Three tries at one Brief ended three ways: by itself, on the service's limit of tokens a minute, and on the limit of steps. |

- **What a site answers depends on where it is asked from.** The addresses
  were tried from a workstation, in the runner's image. An installation's
  machines are in a cloud, and a site may refuse there what it serves here.
- **One run's work takes in about 300,000 tokens a minute**, and 1.7 to 3.9
  million in all, because each step sends the whole conversation again and
  the conversation holds what was read. Two at once met the deployment's
  limit of tokens a minute. A run now waits on that limit; how many runs a
  deployment carries at once is its capacity at the provider, which is the
  operator's to set, and the group's grant says how many cat may start.
