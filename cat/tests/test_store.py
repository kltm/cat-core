"""What cat keeps, across releases: its form is numbered, a store from a
later release is left alone, and a copy is the whole of it."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from catcore.cat import cli, store
from catcore.cat.store import Store, StoreIsNewer, Thread


def kept(path: Path) -> Store:
    made = Store(path)
    made.save(Thread(key="slack:C1:1.0", channel="C1", root="1.0"))
    made.save(Thread(key="slack:C1:2.0", channel="C1", root="2.0"))
    made.note("seen", "42")
    return made


def test_a_new_store_is_in_the_form_this_release_keeps(tmp_path: Path) -> None:
    made = Store(tmp_path / "cat.db")
    assert (made.schema_found, made.schema) == (0, store.SCHEMA)
    assert sqlite3.connect(tmp_path / "cat.db").execute("PRAGMA user_version").fetchone()[0] == store.SCHEMA
    again = Store(tmp_path / "cat.db")
    assert (again.schema_found, again.schema) == (store.SCHEMA, store.SCHEMA)


def test_a_store_from_before_forms_were_numbered_is_carried_as_it_is(tmp_path: Path) -> None:
    path = tmp_path / "cat.db"
    kept(path)
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version = 0")
    db.commit()
    db.close()
    opened = Store(path)
    assert opened.schema_found == 0 and opened.thread("slack:C1:2.0").root == "2.0" and opened.fact("seen") == "42"


def test_a_store_a_later_release_kept_is_not_opened_and_not_changed(tmp_path: Path) -> None:
    path = tmp_path / "cat.db"
    kept(path)
    db = sqlite3.connect(path)
    db.execute(f"PRAGMA user_version = {store.SCHEMA + 1}")
    db.commit()
    db.close()
    before = path.read_bytes()
    with pytest.raises(StoreIsNewer):
        Store(path)
    assert path.read_bytes() == before


def test_each_step_a_store_has_not_had_is_run_once_and_in_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "cat.db"
    kept(path)
    now = store.SCHEMA
    monkeypatch.setattr(store, "SCHEMA", now + 2)
    monkeypatch.setattr(store, "MIGRATIONS", (*store.MIGRATIONS, "ALTER TABLE facts ADD COLUMN note TEXT;",
                                              "UPDATE facts SET note = 'carried';"))
    opened = Store(path)
    assert (opened.schema_found, opened.schema) == (now, now + 2)
    assert sqlite3.connect(path).execute("SELECT name, value, note FROM facts").fetchall() == [("seen", "42", "carried")]
    # Opened again, no step is run a second time (the second would fail: the column is there).
    assert Store(path).schema_found == now + 2


def test_a_copy_is_the_whole_store_as_of_one_moment_and_the_store_is_untouched(tmp_path: Path) -> None:
    path = tmp_path / "cat.db"
    live = kept(path)
    target, counts = store.copy(path, tmp_path / "copies", "before-v9", "20261210T100000Z")
    assert target == tmp_path / "copies" / "cat.db.before-v9.20261210T100000Z"
    assert counts == {"threads": 2, "items": 0, "facts": 1, "journal": 0} and target.stat().st_mode & 0o777 == 0o600
    # What is written after the copy is in the store and not in the copy.
    live.save(Thread(key="slack:C1:3.0", channel="C1", root="3.0"))
    assert Store(target).thread("slack:C1:3.0").root == "" and Store(path).thread("slack:C1:3.0").root == "3.0"
    assert Store(target).thread("slack:C1:1.0").root == "1.0" and Store(target).fact("seen") == "42"
    # A copy is never written over, and its name is made of plain words only.
    with pytest.raises(FileExistsError):
        store.copy(path, tmp_path / "copies", "before-v9", "20261210T100000Z")
    with pytest.raises(ValueError):
        store.copy(path, tmp_path / "copies", "../elsewhere")


def test_the_command_copies_the_store_and_fails_when_it_cannot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                              capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "cat.db"
    kept(path)
    monkeypatch.setenv("CAT_STATE", str(path))
    assert cli.main(["copy-store", "--to", str(tmp_path / "copies"), "--label", "before-v9"]) == 0
    made = list((tmp_path / "copies").iterdir())
    assert len(made) == 1 and made[0].name.startswith("cat.db.before-v9.")
    assert "threads 2, items 0, facts 1" in capsys.readouterr().out
    # No store: nothing to copy, and that is not a failure (a first installation).
    assert cli.main(["copy-store", "--to", str(tmp_path / "copies"), "--store", str(tmp_path / "none.db")]) == 0
    # A store that cannot be read as one: the command fails, so that the update that asked stops.
    (tmp_path / "broken.db").write_bytes(b"not a database, whatever its name says" * 100)
    assert cli.main(["copy-store", "--to", str(tmp_path / "copies"), "--store", str(tmp_path / "broken.db")]) == 1
    assert "could not be copied" in capsys.readouterr().err


def test_a_reader_in_another_process_does_not_hold_up_a_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """In SQLite's default form a read elsewhere blocks a write here, and
    the write fails once it has waited long enough: cat's clock failed to
    write twice on 2026-12-22 while its store was open in a second process.
    Kept as a write-ahead log, a reader and the writer do not wait for each
    other. Every thread of cat's own process still writes in turn."""
    monkeypatch.setattr(store, "BUSY_S", 0.3)
    path = tmp_path / "cat.db"
    live = Store(path)
    live.note("seen", "1")
    assert sqlite3.connect(path).execute("PRAGMA journal_mode").fetchone() == ("wal",)
    # Somebody else is in the middle of reading it.
    other = sqlite3.connect(path, isolation_level=None)
    other.execute("BEGIN")
    assert other.execute("SELECT value FROM facts WHERE name = 'seen'").fetchone() == ("1",)
    live.note("seen", "2")
    assert live.fact("seen") == "2", "the write went through while the read was open"
    assert other.execute("SELECT value FROM facts WHERE name = 'seen'").fetchone() == ("1",), "and the reader saw one moment"
    other.execute("COMMIT")
    other.close()
    # A store held in memory has no other process to share with, and is left as it is.
    assert Store().fact("seen") is None
