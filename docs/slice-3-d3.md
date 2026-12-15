# Slice 3, part D3: what cat carries

Started 2026-12-15, on kltm's word to take it whole rather than in pieces
("can we replan to take on larger chunks so we can have more development
velocity"). The plan's section 9 lists D3 inside slice 3's part D:

> D3 what is carried: the corpus, the index, and the kit reader, the drive,
> web search, the browser, timed tasks

It is the last unbuilt part of slice 3 and the largest remaining piece of
the rewrite apart from slice 6. `docs/slice-3.md` has carried it as "not
started" since 2026-12-09; two of its seven things have since been built.

**Why one slice and not five.** These are five capabilities that barely
touch each other, and each one on its own is a release, an install and a
live check — about seven releases a day has been the recent rate, and the
per-change release is where the time goes rather than the design. The
shapes are also known: all of this works today in the system cat-core
replaces, in `bbop-skunkworks/operations` under `prototype/partner/`, so
most of the work is carrying rather than deciding. Taking it whole means
one release for the set and one live check that cat can reach what the
group knows.

## What is already here

| Thing | Where | State |
|---|---|---|
| Web search | `cat/.../web_search.py` | Built (slice 3, 2026-12-09); C-BRAIN uses kltm's own development key |
| The kit reader | `blackboard/.../kits.py` | Built in slice 4 stage A; cat finds kits with `find_kits` and names them in a Brief |
| Drive, for one document | `cat/.../drive.py` | Built: cat reads a Google Doc or Drive file a person gives it the address of and has shared with its reader account. Searching Drive and listing a folder were not built then; stage C below built them |
| A notebook | `cat/.../notebook.py` | Built (`v0.1.0-rc23`), and not part of D3 |

So what remains of D3 is the corpus reader, the semantic index, the rest of
Drive, the browser, and timed tasks.

## What this part must show

| # | Must show |
|---|---|
| 1 | Cat answers a question from the group's own documents, and says which document and where in it |
| 2 | A question the corpus cannot answer is said to be unanswerable from it, and what was searched is named |
| 3 | The index is rebuilt from the corpus and the ledger alone, and a record filed after the rebuild is found without another one |
| 4 | Cat reads a page behind a sign-in that the group has mirrored, and never reaches it live |
| 5 | A task cat is given at a time is delivered at that time, once, and cancelling its issue cancels it |
| 6 | Every one of these is reached in a conversation in C-BRAIN's Slack, not only in a test |

## The stages

Each ends in something that runs. The order is by what the others stand
on: nothing can search a corpus that is not read, and the index is a
projection of the corpus and the ledger.

| Stage | What | Needs from a person |
|---|---|---|
| A | **The corpus reader.** A manifest of sources in the installation's `cat-operations`; the files as the mirror holds them; `search_corpus` and `grep_corpus`; a source's standing (`knowledge-base`, `corpus`, `preferred`, `open-web`, which `tools.py` already names); what cat says when the corpus holds nothing. The corpus tooling of slice 4 stage E stands on this and is built with it | The group says which repositories and documents are its corpus |
| B | **The semantic index.** A projection of the corpus and the ledger, rebuildable and never a source of truth, stamped by the embedding deployment; the cold rebuild as a unit of the host, not a thing a turn waits for; a record filed after a rebuild found without another | Nothing: the model endpoint is the one the installation has |
| C | **The rest of Drive.** Searching Drive and listing a folder as the reader account sees them, and a document taken into a request from there | The group shares what it wants read with cat's reader account |
| D | **The browser.** Reading a page live, and a page behind a sign-in from the mirror only; never a sign-in in a browser a script launches | The group mirrors what sits behind its sign-in |
| E | **Timed tasks.** A task as a record of the ledger with its marker, delivered by the ticker thread alone, cancelled by closing its issue; a task may watch only what is on the blackboard | Nothing |

**Two rules carried from the system this replaces**, both of which cost
something there:

- **The corpus is read from a mirror and never live** for anything behind a
  sign-in or rate-limited. A sign-in never goes to a browser a script
  launches.
- **The index is a projection.** When cat says the corpus does not hold
  something, that is checked against the corpus itself before anything is
  changed about how cat is told to answer.

**And one this system adds:** a limit a reader imposes — how many lines a
search returns, how many pages a question may read — goes where the
blackboard and cat can see it, not inside the reader. That is the
convention written into `CLAUDE.md` after requests 94 and 95, where eight
claims inside an engine cost two runs.

## What was built

All five stages, 2026-12-15, released as `v1.0.0-rc1`. **The order changed
before any of it was written.** C-BRAIN has no corpus (kltm, 2026-12-15:
"no repos besides things available in the org and no documents to speak
of ... we may add these things later"), so stage A could not be shown on
anything, while the index is a projection of the corpus *and the ledger* —
and the ledger held 115 records of real work. The index went first, and
nothing was invented to fill a corpus.

| Stage | Built | Where |
|---|---|---|
| A | The corpus reader: a manifest in `cat-operations`, the mirror's files, `search_corpus` and `grep_corpus`, a source's standing, and the honest negative on an empty manifest | `cat/.../corpus.py` |
| B | The semantic index over the records: units with a hash and a vector, written through a temp file and renamed, re-embedding only what changed, stamped by the deployment the settings name and not by the library's reported model | `cat/.../index.py` |
| C | The rest of Drive: searching, and listing a folder, as the reader account sees them | `cat/.../drive.py` |
| D | The browser: a page read live, and a mirrored page served from the corpus and never fetched | `cat/.../pages.py` |
| E | Timed tasks: a record of the ledger with its marker, delivered by the ticker thread alone, cancelled by closing its issue | `cat/.../tasks.py` |

**The empty corpus is the point, not a gap.** The standing failure of the
group's earlier cat was saying the corpus lacked something it held. A
reader that says plainly what it searched and that it found nothing is
worth having by itself, and adding sources later is then a settings change
and not a build.

**Two of the six things this part must show cannot be shown here**, and
say so rather than sitting undone: #4, a mirrored page behind a sign-in,
needs the group to mirror something, and the Drive search of stage C needs
something shared with cat's reader account. Both are built and both wait on
the group, not on the code.

**What shipped beside it in the same release**, planned together as one
bolus (`bbop-skunkworks/operations`, `docs/design/the-rest-in-one.md`):

- **SOUL**, the fourth document, read at a known version beside LAB and
  INTENT and kept in `lab-intent` so that cat cannot write it — which
  closes the design's open decision 2. Until it existed, cat's stance was a
  prompt only an agent could change.
- **The third tier of a receipt** (`rules/.../support.py`): a small model
  judges whether a quotation bears out the claim it was given for. Only a
  plain "does not support" fails a check, and where the settings name no
  cheap deployment the tier does not run at all.
- **A Brief may name which claims** an Antagonist is to check, which is
  what requests 94 and 95 died of, and **enough idle cycles in a row are
  themselves a reason to report**.
- **Heat and lineage are not documents.** A first attempt added `HEAT.md`
  and `LINES.md` to the ledger's repository; kltm corrected it the same
  day. Heat is entirely cat's, for shaping what it does next, and is
  already built as pure functions over the records. Lineage is the
  connections themselves, stated once and in one direction, from which an
  agent re-derives a graph when it is useful; checked across C-BRAIN's last
  ten records, and the one gap — a record of what is known naming its
  subject in its hidden marker alone — was closed.
- **A report counts the cycle that writes it**, and its issue is closed
  once a person has read it and said what is next. Both were on the
  bolus's list of small things; the count had been wrong three times with
  nothing asserting the number.
