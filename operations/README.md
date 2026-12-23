# Operations

What running an installation has taught, kept where the tooling that sets
one up can be improved from it. Nothing here is specific to a group.

- `setup-findings.md`: what was mistaken, and what was done by hand at need,
  in setting up and updating the first installation.
- `cloud-trust-azure.sh`: tells the cloud's directory to trust an
  installation's machines workflow. Run by a person signed in to the
  cloud; without `--apply` it shows what is trusted and what would be
  added, and changes nothing.

## Seeing what cat has been doing

cat's service writes a page and its data every few minutes into
`/var/lib/cat-cat/dashboard/` on the host (`index.html`, `activity.json`):
cat's state over time, its cycles and turns, the runs by runner class, what
was written on the ledger and for whom, and the lines of work. It is
read-only. Until an installation serves it to its people behind their
sign-in, an operator takes a copy that opens by itself:

    ssh HOST 'sudo cat /var/lib/cat-cat/dashboard/activity.json' > activity.json
    uv run cat-cat dashboard --data activity.json --to cat-activity.html

The page keeps what is selected in its address (`#days=1&lines=159`), so a
view can be passed on, and rendered without a person:

    google-chrome --headless=new --hide-scrollbars --window-size=1240,2400 \
        --virtual-time-budget=4000 --screenshot=page.png "file://$PWD/cat-activity.html#days=7"

Render it and look after any change to the page: nothing else checks what
it draws.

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
