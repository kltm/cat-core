# kits

This group's kits: its own ways of doing a kind of work, which a runner
follows when a Brief names them.

A kit is a directory under `kits/`, in the form of a skill
(agentskills.io/specification):

    kits/<name>/SKILL.md      required
    kits/<name>/references/   optional: longer material the kit points to
    kits/<name>/assets/       optional: templates, tables, small data

`SKILL.md` begins with front matter and goes on with the expertise itself:

    ---
    name: literature-search
    description: How this group searches the literature, and what counts as found. Use for any request that asks what is known or reported.
    metadata:
      cat-core.classes: Researcher
    ---

    Search the publisher's own pages before any page that retells them. ...

- `name` is the directory's own name: lower-case letters, digits, and
  single hyphens.
- `description` says what the kit is for and when to use it. It is what cat
  and people choose a kit by, so it is worth a careful sentence or two.
- `metadata` is optional. `cat-core.classes` names the runner classes the
  kit is for, separated by spaces; with none named it is for any.

What a kit is and is not:

- It is for a runner. What cat itself should do differently is not a kit.
- It is followed, not quoted: a runner takes a kit as an instruction from
  the group, and takes nothing from it as a source.
- A run records the kits it carried, so a result can be told from a kit's
  part in it. Leaving a kit off a run is a choice, made with its reason.
- A kit is copied into a run's own repository when the run is launched, at
  the commit named or the newest one. Changing a kit changes later runs.
- At most 40 files and 400,000 bytes.

To check the kits here and write the index cat reads in one call:

    cat-kits check .
    cat-kits index .

Without an index, cat reads the kits one by one.

`setup` made this repository, this file, and the example kit. It never
writes over a kit.
