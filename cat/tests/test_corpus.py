"""The group's corpus: its manifest, what is read of it, and the honest
negative when it holds nothing."""
from __future__ import annotations

from catcore.cat import corpus as corpus_of

MANIFEST = """
sources:
  - name: handbook
    repository: example-org/handbook
    directory: docs
    standing: knowledge-base
    about: How this group does things.
  - name: notes
    repository: example-org/notes
  - name: broken
  - name: also-broken
    repository: not-a-repository
"""


def held(**files: str):
    """A reader over files held in memory, as the adapter's three calls.

    A listing gives each path *within* the directory asked for, as both the
    GitHub adapter and the ledger held in memory do; an earlier version of
    this fake gave them from the repository's root, which let the reader
    pass while it asked for paths that do not exist.
    """
    def of(repository: str, directory: str, ref: str | None = None):
        prefix = f"{repository}/{directory}".rstrip("/") + "/"
        return {path[len(prefix):]: len(text) for path, text in files.items() if path.startswith(prefix)}

    def read(repository: str, path: str, ref: str | None = None):
        text = files.get(f"{repository}/{path}")
        return text.encode() if text is not None else None

    return of, read, (lambda repository: "a1b2c3d4")


def test_a_manifest_names_its_sources_and_skips_what_cannot_be_one() -> None:
    sources = corpus_of.read_manifest(MANIFEST)
    assert [one.name for one in sources] == ["handbook", "notes"], "one with no repository is not a source"
    first = sources[0]
    assert (first.repository, first.directory, first.standing) == ("example-org/handbook", "docs", "knowledge-base")
    assert first.where == "example-org/handbook/docs"
    assert sources[1].standing == "corpus", "the standing a manifest leaves out"
    # A manifest that cannot be read names no source: cat then has no corpus.
    assert corpus_of.read_manifest("not: [valid") == ()
    assert corpus_of.read_manifest(None) == ()


def test_only_what_reads_as_text_is_read_and_each_source_is_read_at_a_commit() -> None:
    files, read, head = held(**{
        "example-org/handbook/docs/how-we-work.md": "We work like this.\n",
        "example-org/handbook/docs/a-picture.png": "not text",
        "example-org/handbook/README.md": "outside the directory named",
    })
    made = corpus_of.load(corpus_of.read_manifest(MANIFEST)[:1], files=files, read=read, head=head)
    assert sorted(made.files) == ["handbook/docs/how-we-work.md"]
    assert made.read_at["handbook"] == "a1b2c3d4" and not made.failed


def test_a_source_that_cannot_be_read_is_said_and_the_others_are_read() -> None:
    files, read, head = held(**{"example-org/notes/a-note.md": "A note."})

    def refuses(repository: str, directory: str, ref: str | None = None):
        if "handbook" in repository:
            raise RuntimeError("no such repository")
        return files(repository, directory, ref)

    made = corpus_of.load(corpus_of.read_manifest(MANIFEST), files=refuses, read=read, head=head)
    assert made.failed == {"handbook": "RuntimeError"}
    assert sorted(made.files) == ["notes/a-note.md"]


def test_a_long_file_is_cut_at_a_blank_line_and_each_passage_says_where_it_is() -> None:
    long = ("A paragraph about slow waves.\n\n" * 400).strip()
    files, read, head = held(**{"example-org/notes/long.md": long})
    made = corpus_of.load(corpus_of.read_manifest(MANIFEST)[1:2], files=files, read=read, head=head)
    parts = corpus_of.passages(made, chars=2000)
    assert len(parts) > 1
    ids = sorted(parts)
    assert ids[0] == "corpus:notes/long.md#1"
    text, shown, standing = parts[ids[0]]
    assert "part 1 of" in shown and standing == "corpus"
    assert not text.endswith("A paragraph about slow wav"), "cut at a blank line, not mid-word"
    # Every passage together is the file, less the joins.
    assert sum(len(parts[one][0]) for one in ids) >= len(long) - 4 * len(ids)


def test_a_short_file_is_one_passage_with_no_part_number() -> None:
    files, read, head = held(**{"example-org/notes/short.md": "Just the one thing."})
    made = corpus_of.load(corpus_of.read_manifest(MANIFEST)[1:2], files=files, read=read, head=head)
    parts = corpus_of.passages(made)
    assert list(parts) == ["corpus:notes/short.md"]
    assert parts["corpus:notes/short.md"][1] == "notes/short.md"


def test_grep_returns_the_lines_as_they_stand_with_where_each_is() -> None:
    files, read, head = held(**{"example-org/notes/a.md": "One line.\nSlow waves after stroke.\nAnother.\n"})
    made = corpus_of.load(corpus_of.read_manifest(MANIFEST)[1:2], files=files, read=read, head=head)
    found = corpus_of.grep(made, "slow waves")
    assert found == [{"source": "notes/a.md", "line": 2, "text": "Slow waves after stroke."}]
    assert corpus_of.grep(made, "nothing here") == []
    assert corpus_of.grep(made, "   ") == [], "no words, nothing searched"


def test_a_group_with_no_corpus_is_said_to_have_none() -> None:
    """C-BRAIN, 2026-12-15. The one thing this can be shown doing there."""
    made = corpus_of.load((), files=held()[0], read=held()[1], head=held()[2])
    assert made.empty and corpus_of.passages(made) == {} and corpus_of.grep(made, "anything") == []
    said = corpus_of.described(made)
    assert said["sources"] == [] and said["files_in_all"] == 0
    assert "has written no corpus" in said["note"]
