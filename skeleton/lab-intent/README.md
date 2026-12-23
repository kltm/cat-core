# lab-intent

What this group has written about itself, for cat to read.

- `LAB.md` says who the group is, what it does, and where its things are.
- `INTENT.md` says what the group is trying to do overall, and what it
  values and weighs in getting there.
- `SOUL.md` is cat's stance: how it is to work with people and with other
  agents. It is short, and it is the one of the three that is about cat
  rather than about the group. How cat speaks, what it takes up by itself,
  and what it waits for are this file's to say. Where the group has written
  none, cat works by the stance the system ships (`cat/src/catcore/cat/soul.md`
  in `cat-core`): copy that here and change it to say how you want to be
  worked with.

All three are at the top of this repository, and the group writes and edits
them. cat is given them at the start of every turn, as context. None is a
list of tasks, and nothing in one is ever finished. A piece of work is asked of cat
in a conversation, and is kept as a request on the ledger.

None of the three is required. cat reads them again about every ten minutes, at
the newest commit of the default branch, and its log names the commit it was
given. Of each file cat is given the first 24,000 characters; a longer one
is cut, and cat is told so. A place marked as not settled, such as
`[@Name: fill in]`, is read as not known.

## RESOURCES.md: what cat may start by itself

`RESOURCES.md`, beside the two, is what the group grants cat to do by itself
in autonomous mode. It is not needed in event-driven mode, where cat acts
only when a person asks. Autonomous mode cannot be turned on without it.

It has two readers. cat reads it to plan. The blackboard reads it each time
cat starts a run with no person named, and refuses what goes past it. It
bounds only what cat starts by itself: a run a person asks for is not
counted against it, and the installation's own limits hold for everything.

The lines between the two `---` at its top are what code reads. Everything
after them is for people, and for cat:

```markdown
---
# The window the counts below are reckoned over, in seconds, ending now.
window_s: 86400
# How many runs cat started by itself may be out at the same time.
runs_at_once: 2
# How many runs cat may start by itself within one window.
runs_per_window: 12
# The longest one such run may be given, in seconds. Left out: the installation's own limit.
run_time_s: 1800
# The runner classes cat may start by itself.
classes: [Researcher, Lightweight]
---

# RESOURCES

Why the grant is what it is, and anything else cat should weigh in spending it.
```

The counts are reckoned over a window that ends at the moment a run would
start, so they bound a span of time and not anything cat keeps track of. The
file is read at the newest commit of the default branch, and a run cat
starts by itself names the commit it was started under. Whoever may write to
this repository may change the grant — and a grant of nothing is how a group
stops cat's own work, since the blackboard refuses what it does not grant.

## SOUL.md: cat's stance

`SOUL.md` says how cat approaches working with people and with other agents.
Keep it short: it is a stance and not a manual, and operating rules belong
in kits and procedures, where a runner and a procedure can read them.

It is kept here, and not in cat's notebook, for one reason: **cat must not be
able to rewrite its own stance.** The notebook is the one repository cat
writes; this one it only reads. So a change to SOUL is a change a person
makes, or a proposal a person accepts — which on GitHub is a pull request on
this repository, reviewed by whoever may write to it.

`setup` made this repository and this file. It never writes `LAB.md`,
`INTENT.md`, `SOUL.md`, or `RESOURCES.md`.
