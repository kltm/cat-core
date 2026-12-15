"""cat's index of the records: a projection, never a source of truth."""
from __future__ import annotations

from pathlib import Path

from catcore.cat import index as index_of


def vectors(texts: list[str]) -> list[list[float]]:
    """A stand-in: one dimension per letter counted, which is enough to make
    near things near and far things far."""
    return [[float(text.lower().count(letter)) for letter in "abcdefghijklmnopqrstuvwxyz"] for text in texts]


def records(**given: str) -> dict[str, tuple[str, str, str]]:
    return {f"record:{number}": (text, f"Record {number}", "done") for number, text in given.items()}


def test_only_a_record_whose_text_changed_is_embedded_again(tmp_path: Path) -> None:
    index = index_of.Index(path=str(tmp_path / "index.json"), deployment="an-embedding")
    first = index_of.refresh(index, records(**{"1": "crotamine and sodium channels",
                                               "2": "slow waves after stroke"}), vectors)
    assert (first.embedded, first.unchanged, first.pruned) == (2, 0, 0)

    again = index_of.refresh(index, records(**{"1": "crotamine and sodium channels",
                                               "2": "slow waves after stroke"}), vectors)
    assert (again.embedded, again.unchanged) == (0, 2), "nothing changed, so nothing was embedded"

    changed = index_of.refresh(index, records(**{"1": "crotamine and potassium channels too",
                                                 "2": "slow waves after stroke"}), vectors)
    assert (changed.embedded, changed.unchanged) == (1, 1)


def test_a_record_no_longer_there_is_taken_out(tmp_path: Path) -> None:
    index = index_of.Index(path=str(tmp_path / "index.json"), deployment="an-embedding")
    index_of.refresh(index, records(**{"1": "one", "2": "two"}), vectors)
    gone = index_of.refresh(index, records(**{"1": "one"}), vectors)
    assert (gone.pruned, sorted(index.units)) == (1, ["record:1"])


def test_what_is_kept_is_read_back_and_a_pass_that_is_cut_short_keeps_what_it_did(tmp_path: Path) -> None:
    path = str(tmp_path / "index.json")
    index = index_of.Index(path=path, deployment="an-embedding")
    index_of.refresh(index, records(**{"1": "one", "2": "two"}), vectors, keep=index.write)
    again = index_of.Index.read(path, "an-embedding")
    assert sorted(again.units) == ["record:1", "record:2"]
    assert again.units["record:1"].vector == index.units["record:1"].vector

    # A pass whose embedding fails leaves the records it managed and names the rest.
    def refuses(texts: list[str]) -> list[list[float]]:
        raise RuntimeError("the deployment said no")

    tried = index_of.refresh(again, records(**{"1": "one", "2": "two", "3": "three"}), refuses, keep=again.write)
    assert tried.failed == {"record:3": "RuntimeError"} and sorted(again.units) == ["record:1", "record:2"]


def test_an_index_made_by_another_deployment_is_not_read(tmp_path: Path) -> None:
    """The space is stamped by the deployment: two deployments' vectors
    cannot be compared, and the old system's library reported a misleading
    model name, so the deployment is what is kept."""
    path = str(tmp_path / "index.json")
    index = index_of.Index(path=path, deployment="an-embedding")
    index_of.refresh(index, records(**{"1": "one"}), vectors, keep=index.write)
    assert sorted(index_of.Index.read(path, "an-embedding").units) == ["record:1"]
    assert index_of.Index.read(path, "another-embedding").units == {}, "built again rather than compared"


def test_a_search_finds_the_nearest_records_and_an_empty_index_finds_nothing(tmp_path: Path) -> None:
    index = index_of.Index(path=str(tmp_path / "index.json"), deployment="an-embedding")
    assert index_of.search(index, vectors(["anything"])[0]) == []

    index_of.refresh(index, records(**{"1": "crotamine acts on sodium channels",
                                       "2": "slow wave sleep after stroke in mice",
                                       "3": "a note about nothing much"}), vectors)
    found = index_of.search(index, vectors(["slow wave sleep after stroke in mice"])[0], most=2)
    assert found and found[0].number == 2
    assert found[0].nearness > 0.9 and found[0].title == "Record 2"


def test_what_a_record_is_embedded_from_leaves_out_the_hidden_markers() -> None:
    """Every record carries markers, and they say nothing about this one."""
    body = ("**Request filed.** It needs a Brief.\n\n"
            "<!-- cat:ask {\"kind\":\"Ask\",\"operation\":\"submit_request\"} -->")
    text = index_of.text_of("Which pathways does crotamine act on?", body)
    assert "cat:ask" not in text and "submit_request" not in text
    assert text.startswith("Which pathways does crotamine act on?")
    assert "It needs a Brief." in text


def test_a_file_that_is_not_an_index_leaves_an_empty_one(tmp_path: Path) -> None:
    path = tmp_path / "index.json"
    path.write_text("not json at all")
    assert index_of.Index.read(str(path), "an-embedding").units == {}
    path.write_text('{"form": 0, "deployment": "an-embedding", "units": []}')
    assert index_of.Index.read(str(path), "an-embedding").units == {}, "an older form is built again"
