"""The page a group's people read of what cat has been doing: read-only, a
second rendering of the ledger's records, and cat's own half from its log.

kltm, 2026-12-22: "a read-only interface to understand what cat is doing ...
a graph of kittens (aka runners) against time ... broken down by runner
class. Clicking on a point should list the runners, along with a
one-sentence description of their brief, a one-sentence results (if any)
and a link to ledger ... similarly for ledger traffic."
"""
from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime, timedelta

from catcore.blackboard import activity as ledger_activity
from catcore.cat import activity
from catcore.cat import cat as cat_module
from catcore.cat import cli as cat_cli

from .drive import push_result, push_status
from .test_cycle import FIRST, autonomous
from .test_with_cat import CAT, asks_and_approves, calls

AT = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)


def returned():
    world, first, _ = asks_and_approves()
    push_status(world.ledger, world.board, first)
    push_result(world.ledger, world.board, first)
    world.model.steps += ["The result is back."]
    world.events(first)
    return world, first


def test_the_ledgers_activity_names_each_run_its_class_and_what_it_said_of_itself() -> None:
    world, first = returned()
    views = world.client.records(world.ledger.now() - timedelta(days=90))
    data = ledger_activity.of(views, cat=CAT)

    (run,) = data["runs"]
    assert (run["record"], run["class"], run["outcome"], run["by"]) == (first, "Researcher", "done", "cat, for a person")
    assert run["started"] < run["ended"] and not run["again"]
    # The run's own summary, as the blackboard quoted it on accepting the result: its first sentence, verbatim.
    assert run["said"] == "One pathway is reported, with direct evidence."
    (record,) = data["records"]
    assert (record["number"], record["kind"], record["standing"], record["state"]) == (first, "request", "done", "done")
    assert record["title"] == "Which pathways does crotamine act on?" and record["line"] == first
    assert record["class"] == "Researcher" and record["heat"] is None and record["came_from"] == []
    # Every reply of the blackboard's is one act, with who it was for.
    said = {(one["what"], one["who"]) for one in data["traffic"]}
    assert ("launch-recorded", "cat, for a person") in said and ("result-accepted", "a runner") in said
    assert all(one["record"] == first and one["at"] for one in data["traffic"])


def test_a_title_is_not_shown_where_it_holds_identity_data_or_its_record_is_contained() -> None:
    world, first = returned()
    view = world.client.read(first)
    assert ledger_activity.title(view) == "Which pathways does crotamine act on?"
    private = dataclasses.replace(view, issue=dataclasses.replace(view.issue, title="A visitor, date of birth: 1961-03-02"))
    assert ledger_activity.title(private) == ledger_activity.NOT_SHOWN
    held = dataclasses.replace(view, contained=True)
    assert ledger_activity.title(held) == ledger_activity.NOT_SHOWN
    assert all(not run["said"] for run in ledger_activity.runs(held)), "nor what a run on it said of itself"
    long = dataclasses.replace(view, issue=dataclasses.replace(view.issue, title="word " * 60))
    assert len(ledger_activity.title(long)) == ledger_activity.TITLE and ledger_activity.title(long).endswith("…")
    assert ledger_activity.said_of_itself("**Run `r` is done.**\n\nThe run's own summary:\n\n> First thing. Second\n> thing.\n\nChecked.") \
        == "First thing."
    assert ledger_activity.said_of_itself("**Run `r` failed.**") == ""


def test_a_record_cat_filed_by_itself_is_of_the_line_it_came_from() -> None:
    world, first, _ = autonomous(
        calls("read_result", number=FIRST),
        calls("file_request", title="Which of those pathways are in muscle?", ask="Which are in muscle cells?",
              task="Of the pathways found, say which are reported in muscle cells.", runner_class="Researcher",
              builds_on=[FIRST]),
        calls("go_ahead", number=2),
        calls("decide", summary="Followed it up.", leads=[{"line": FIRST, "chosen": True, "why": "Unexamined."}]))
    world.cycles()
    data = ledger_activity.of(world.client.records(world.ledger.now() - timedelta(days=90)), cat=CAT)
    follow = next(one for one in data["records"] if one["number"] == 2)
    assert (follow["line"], follow["came_from"], follow["filed_by"], follow["standing"]) == (first, [first], "cat, by itself", "in progress")
    assert [run["by"] for run in data["runs"] if run["record"] == 2] == ["cat, by itself"]
    assert any(one["who"] == "cat, by itself" for one in data["traffic"])


def line(body: str, when: datetime, **said: object) -> dict:
    return {"body": body, "attributes": said, "at": when}


def test_cats_own_half_says_what_state_it_was_in_and_what_each_cycle_decided() -> None:
    minutes = lambda many: AT + timedelta(minutes=many)
    made = activity.of([
        line("mode", minutes(0), was="event-driven", now="autonomous", by="a person"),
        line("cycle", minutes(2), cycle=1, started_by="a person", steps=4, seconds=60.0, tokens_in=900, tokens_cached=500,
             tokens_out=40, wrote=[{"request": 7, "operation": "submit_request", "input_id": "x"}],
             decision={"summary": "Started #7.", "leads": [{"line": 3, "chosen": True, "why": "w"}, {"line": 4, "chosen": False}]}),
        line("kitten", minutes(3), task="t", outcome="success"),
        line("turn", minutes(4), started_by="a person", said="something", steps=2, seconds=12.5, request={"number": 7}),
        line("cycle left alone", minutes(7), reason="nothing new"),
        line("cycle left alone", minutes(12), reason="resting"),
        line("cycle left alone", minutes(17), reason="resting"),
        # Three hours with nothing logged, working by itself: nothing is known of them.
        line("report", minutes(200), report="meeting", at=9, after="holds"),
        # A hold logs no looks, and is a hold until the mode is changed.
        line("mode", minutes(500), was="awaiting-clearance", now="autonomous", by="a person"),
        line("cycle left alone", minutes(501), reason="mode event-driven"),
    ], minutes(505))
    (cycle,) = made["cycles"]
    assert (cycle["cycle"], cycle["woke_on"], cycle["chose"], cycle["decided"]) == (1, "a person", [3], "Started #7.")
    assert cycle["wrote"] == [{"record": 7, "what": "submit_request"}] and cycle["tokens_cached"] == 500
    assert made["lookups"] == [{"at": minutes(3).isoformat(), "outcome": "success"}]
    assert (made["turns"][0]["for"], made["turns"][0]["record"], made["turns"][0]["said"]) == ("a person", 7, True)
    assert [one["what"] for one in made["marks"]] == ["the mode was changed", "a report", "the mode was changed"]
    spans = [(one["state"], round((datetime.fromisoformat(one["to"]) - datetime.fromisoformat(one["from"])).total_seconds() / 60))
             for one in made["states"]]
    assert spans == [("working", 1), ("awake", 10), ("resting", 25), ("nothing logged", 163), ("holding", 300),
                     ("nothing logged", 1), ("not working by itself", 4)]
    # cat's own words about a cycle are not shown where they match the identity guard.
    private = activity.of([line("cycle", AT, seconds=1, decision={"summary": "Her home address is 12 Elm Street."})], AT)
    assert private["cycles"][0]["decided"] == ledger_activity.NOT_SHOWN


def test_cat_writes_the_page_and_its_data_on_its_clock_and_never_while_a_cycle_reads_the_ledger(tmp_path) -> None:
    world, first = returned()
    world.cat.activity_dir = str(tmp_path / "dashboard")
    with world.cat._lock(cat_module.CYCLE):
        world.cat.ticks()
    assert not (tmp_path / "dashboard").exists(), "left for the next look"

    world.ledger.later(cat_module.CYCLE_EVERY_S)
    world.cat.ticks()
    page, data = tmp_path / "dashboard" / "index.html", tmp_path / "dashboard" / "activity.json"
    assert page.read_bytes() == activity.PAGE.read_bytes()
    made = json.loads(data.read_text())
    assert made["ledger"] == "https://github.com/example-org/ledger" and made["zone"] == "America/Los_Angeles"
    assert [one["number"] for one in made["records"]] == [first] and len(made["runs"]) == 1
    assert made["now"] == {"mode": "event-driven", "resting": False, "says": "not working by itself"}
    assert not list((tmp_path / "dashboard").glob("*.part"))

    # Not again until its time has come round.
    written = data.stat().st_mtime_ns
    world.ledger.later(120)
    world.cat.ticks()
    assert data.stat().st_mtime_ns == written
    world.ledger.later(cat_module.CYCLE_EVERY_S)
    world.cat.ticks()
    assert json.loads(data.read_text())["made_at"] > made["made_at"]


def test_one_file_of_the_page_carries_its_data_and_the_page_asks_nothing_of_anywhere_else(tmp_path, capsys) -> None:
    data = {"made_at": AT.isoformat(), "zone": "UTC", "ledger": "https://github.com/example-org/ledger",
            "records": [{"number": 1, "title": "</script><b>x"}], "runs": [], "traffic": [], "cat": {}}
    (tmp_path / "activity.json").write_text(json.dumps(data))
    assert cat_cli.main(["dashboard", "--data", str(tmp_path / "activity.json"), "--to", str(tmp_path / "page.html")]) == 0
    assert "wrote" in capsys.readouterr().out
    made = (tmp_path / "page.html").read_text()
    carried = made.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0]
    assert json.loads(carried) == data, "a title cannot end the place its data is carried in"

    page = activity.PAGE.read_text()
    assert page.count(activity.SLOT) == 1
    # Read-only and self-contained: no library from elsewhere, no address but the ledger's own links and its own data.
    assert "innerHTML" not in page and "<script src" not in page and "<link" not in page and "@import" not in page
    assert page.count("fetch(") == 1 and 'fetch("activity.json"' in page
    assert "http://" not in page.replace("http://www.w3.org/2000/svg", "") and "https://" not in page


def test_the_page_is_an_option_of_the_installations_settings_and_off_where_they_leave_it_out(tmp_path) -> None:
    """kltm, 2026-12-22: "This should be an 'optional' feature in our
    ecosystem, but I would expect it to be useful to anybody who was using
    runners/kittens." Turned off, what an earlier setting left is taken
    away, so that a page nobody keeps up is not read as current."""
    from pathlib import Path

    from catcore.contracts import parse, validate

    settings = Path(__file__).resolve().parents[2] / "contracts/examples/valid/settings.yaml"
    plain = parse(settings.read_text(), "Settings")
    assert plain.cat.dashboard is None, "left out, it is off"
    on = settings.read_text().replace('cat: {account: "example-cat[bot]"}', 'cat: {account: "example-cat[bot]", dashboard: true}')
    assert parse(on, "Settings").cat.dashboard is True
    assert not validate({**plain.model_dump(mode="json", exclude_none=True),
                         "cat": {"account": "example-cat[bot]", "dashboard": "sometimes"}}, kind="Settings").ok

    assert activity.directory(tmp_path, True) == str(tmp_path / "dashboard")
    assert not (tmp_path / "dashboard").exists(), "nothing is made until there is a page to write"
    activity.write(tmp_path / "dashboard", {"made_at": AT.isoformat()})
    (tmp_path / "dashboard" / "kept-by-someone-else.txt").write_text("not cat's")
    assert activity.directory(tmp_path, False) is None
    assert sorted(one.name for one in (tmp_path / "dashboard").iterdir()) == ["kept-by-someone-else.txt"]
    assert activity.directory(tmp_path / "never-there", False) is None

    # With none kept, cat's clock writes none.
    world, _ = returned()
    assert world.cat.activity_dir is None
    world.cat.ticks()
    assert not list(tmp_path.glob("**/activity.json"))


def test_cats_reports_are_listed_newest_first_with_how_each_opens() -> None:
    """kltm, 2026-12-23: the page should have "a tab or something that has a
    serial (and searchable) listing of reports". The list is a second
    rendering of what is on the ledger: each report's own first lines, as
    cat wrote them, and nothing of one that holds an item under containment."""
    from .test_meeting import REPORT, SAID, began

    world, _ = began(calls("decide", summary="Nothing to start."))
    for reason in ("a-period", "a-failure-repeated"):
        world.ledger.later(3700)
        world.model.steps += [calls("ask_for_a_meeting", reason=reason, why="It is time."),
                              calls("decide", summary="Reported."), REPORT, SAID]
        world.cycles()
    views = world.client.records(world.ledger.now() - timedelta(days=90))
    data = ledger_activity.of(views, cat=CAT)
    newest, older = data["reports"]
    assert newest["written"] > older["written"] and newest["number"] > older["number"]
    assert (older["what"], older["why"], older["open"]) == ("meeting", "a-period", True)
    assert older["opens"] == "One follow-up ran and returned. Its finding rests on one source."
    assert json.dumps(data), "and it is plain data"
    # A report whose record holds an item under containment is listed without its words.
    held = dataclasses.replace(views[older["number"]], contained=True)
    from catcore.blackboard.view import report_of
    listed = ledger_activity.report(held, report_of(held.issue, CAT))
    assert listed["opens"] == ledger_activity.NOT_SHOWN and listed["title"] == ledger_activity.NOT_SHOWN
    # The page lists them, and searches them, with no word of theirs written as markup.
    page = activity.PAGE.read_text() if hasattr(activity.PAGE, "read_text") else str(activity.PAGE)
    assert 'id="report-search"' in page and "drawReports" in page and "innerHTML" not in page
