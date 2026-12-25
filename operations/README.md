# Operations

What running an installation has taught, kept where the tooling that sets
one up can be improved from it. Nothing here is specific to a group.

- `setup-findings.md`: what was mistaken, and what was done by hand at need,
  in setting up and updating the first installation.
- `clip-to-credential.sh`: saves what is on the clipboard as one of an
  installation's credential files, readable by its owner alone, and prints
  its length and the start of its checksum, never the value.
- `cloud-trust-azure.sh`: tells the cloud's directory to trust an
  installation's machines workflow. Run by a person signed in to the
  cloud; without `--apply` it shows what is trusted and what would be
  added, and changes nothing.

## Seeing what cat has been doing

The page has two views: **Activity**, described below, and **Reports**, a
list of each report cat has written that the ledger shows from the last
ninety days, newest first, with the lines it opens with and a search over
them.

Where an installation's settings say `dashboard: true` under `cat`, cat's
service writes a page and its data into `/var/lib/cat-cat/dashboard/` on the
host (`index.html`, `activity.json`) at each look at its clock, which is
`cat.cycle_every_s` apart (fifteen minutes where the settings leave it out):
cat's state over time, its cycles and turns, the runs by runner class, what
was written on the ledger and for whom, and the lines of work. It is
read-only, and an option: left out of the settings, nothing is written, and
turned off, what was written is taken away at the next start. It is worth
having wherever runs are started. Until an installation serves it to its
people behind their sign-in, an operator takes a copy that opens by itself:

    ssh HOST 'sudo cat /var/lib/cat-cat/dashboard/activity.json' > activity.json
    uv run cat-cat dashboard --data activity.json --to cat-activity.html

The page keeps what is selected in its address (`#days=1&lines=159`), so a
view can be passed on, and rendered without a person:

    google-chrome --headless=new --hide-scrollbars --window-size=1240,2400 \
        --virtual-time-budget=4000 --screenshot=page.png "file://$PWD/cat-activity.html#days=7"

Render it and look after any change to the page: nothing else checks what
it draws.

### Serving it to the group's people

The page is served from the host behind a sign-in with GitHub that only a
member of the installation's organization passes (`oauth2-proxy`, at one
release and checked against that release's checksum, in front of the one
directory cat's service writes the page into; it proxies to nothing).
GitHub Pages cannot do this for a private page below its Enterprise plan.

1. An owner of the organization registers an OAuth app that the
   **organization** owns (its settings, Developer settings, OAuth Apps):
   homepage `https://HOST/dashboard/`, callback
   `https://HOST/dashboard/oauth2/callback`. An app the organization owns is
   given access to its membership without a further approval; one owned by
   a person is not, where the organization restricts OAuth apps, which is
   the default. The app's id and one client secret go into two files beside
   the installation's other credentials, `dashboard-client-id` and
   `dashboard-client-secret`. The secret is shown once:
   `bash operations/clip-to-credential.sh DIRECTORY NAME` saves what was
   just copied to such a file without showing it.
2. `cat-install host --settings SETTINGS --role dashboard --out DIR` writes
   four files. Copy them and the two credential files to a directory on the
   host and run `sudo bash install-dashboard.sh` there: it creates the user
   `cat-dashboard`, installs the unit, starts it, and removes the two
   credential files from that directory. It restarts nothing else.
3. Add `Caddyfile.dashboard.lines` inside the site's block of the host's
   Caddyfile, then `sudo caddy validate --config /etc/caddy/Caddyfile` and
   `sudo systemctl reload caddy`.
4. Open `https://HOST/dashboard/` signed in as a member, and once in a
   private window as nobody: the second must end at GitHub's sign-in.

`curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8793/ping` on the
host says whether the service is up. `cat-install check` does not look at
it yet.

## Taking a release to an installation

`operations/release.sh TAG PREVIOUS_TAG` does the whole of it for one
installation, named in the environment (`CAT_OPERATIONS`, `CAT_HOST`,
`CAT_HOST_KEY`, `CAT_CREDENTIALS`, `CAT_CAT_CREDENTIALS`; the script's head
says what each is): it waits for the tag's image and for the tests of its
commit, points the installation's settings at the tag and its image, runs
`cat-install update`, installs on the host each service whose code differs
from what the host runs, waits for each to say it is up, and runs
`cat-install check`. Each service it installs is stopped and started; one
whose code is the same is left running, and `check` then reports the older
release for it. It does not start while the host's own package upgrade
runs. `--dry-run` goes as far as the image and the tests and changes
nothing; `--both` installs both services whatever changed.

Before it: the whole suite, the adapter probe, and the tag pushed
(`CLAUDE.md`, "Before a release"). After it: read on the host what the
release was for, since the script shows that the services are up and not
that the change does what it should.

## What cat keeps of what is said

cat reads everything said in the channels it is in, whether or not it is
for cat, and keeps it in its own store on the host (the table `journal` of
`/var/lib/cat-cat/cat.db`), beside what cat itself said and what it did on
the ledger. Each call of the model is given the last three days of it in
full and a line for each thing back to thirty days.

- Nothing said to cat in a direct message is kept: a direct message is the
  way to talk with cat without adding to the group's channels. What is
  said in any channel cat is in, private or not, is in front of cat
  wherever it works; so is whatever reaches the ledger.
- Other people's words are let go of after thirty days. cat's own are kept
  as long as the store is.
- A message somebody deletes or edits in Slack is deleted or changed in
  what cat keeps.
- cat also keeps notes of its own, in the same place: a sentence or two it
  wants in front of it at every turn (what it promised, how a person asked
  to be worked with), until it drops one or a person tells it to. None is
  kept from a direct message.
- The store is three files while the service runs: `cat.db`, `cat.db-wal`,
  and `cat.db-shm`. Copy it with `cat-cat copy-store`, which takes the
  whole as of one moment; a `cp` of `cat.db` alone may miss what was
  written last. To put a copy back, stop the service, remove all three,
  and put the copy in as `cat.db`.
- `cat-cat operate state` says how much is kept. `cat-cat operate forget`
  lets go of everything kept from every channel, and
  `cat-cat operate forget --channel C0123456789` of one channel's. What
  cat did on the ledger stays: it is on the ledger.

## When something is stuck

Whoever runs an installation can always clear what is holding it (kltm,
2026-12-22: "operations should always be able to unjam or fix state").
Nothing here needs a particular person, and nothing needs Slack. When a new
kind of hold is built, its way out is added to this list in the same change.

**Look first.** On the host:

    sudo runuser -u cat-cat -- /opt/cat-core/cat/current/bin/cat-cat operate state

prints cat's mode, the stretch, whether it is resting or held and why, what
it last decided, what waits in its queue, and which lookups are out. It
changes nothing. `curl -s http://127.0.0.1:8792/cat/health` and
`http://127.0.0.1:8791/blackboard/health` say whether each service is up,
and `cat-install check` whether the installation is as its settings say.

| What is stuck | What clears it |
|---|---|
| cat is resting, or waiting for something that already happened | `cat-cat operate wake --say "..."`: a cycle now, shown those words as a person's. |
| cat holds after a report (`awaiting-clearance`), or should begin again under a new direction | `cat-cat operate carry-on --say "..."`: the hold lifts, a stretch begins under those words, and the group's channel is told. |
| cat should stop, or start, working by itself | `cat-cat operate mode event-driven` or `mode autonomous`. A grant of nothing in `RESOURCES.md` stops what cat starts whatever its mode. |
| A record is `contained` by an incident | A comment on the incident's issue, from any person's account, with `/dismiss` (the item is fine: it is shown again and handled as if it had just arrived) or `/remove` (it is taken out) on a line by itself. Read the item first: it is collapsed on its record, not deleted. `tests/live/try_directive.py` says what the installation's directive matches, and why. |
| A run that never started, or a machine left behind | Nothing: the blackboard starts a run again once by itself and sweeps machines. `/retry` on the request, from a person, starts one more. |
| An item of cat's queue, or a lookup, that a stop of the service cut off | Nothing: a start takes up what was being handled, and tells a thread of a lookup that did not finish. `sudo systemctl restart cat-cat` is that start. |
| cat's store itself is wrong | A copy is taken before every update, in `/var/lib/cat-cat/copies/`. Stop the service, put the copy back or edit the store with `sqlite3` (tables `facts`, `items`, `threads`), and start it. The last resort, and the only one that needs the service stopped. |

The `operate` acts are taken between two cycles: one given while a cycle
runs waits for it to end, ten minutes at most. Each is written in cat's log
(`operated`), with who asked (`--by`, as the group will read it).
