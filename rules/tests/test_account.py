"""The account: a record's issue as a reader who arrives late finds it."""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from catcore.blackboard.client import Client
from catcore.contracts import CONTRACT_VERSION, markers, model
from catcore.rules import account

from .board import OWN, As
from .drive import say, to, view

CAT = "example-cat[bot]"

ADDRESS = "https://github.com/an-org/a-ledger/issues"


def asked_of(ledger: Any, number: int) -> dict[str, Any] | None:
    found = markers.find(markers.ASK, ledger.issue(number).body) or {}
    return found.get("request") if isinstance(found.get("request"), dict) else None


def rendered(state: str, said: dict[str, Any] | None = None) -> str:
    ledger, _board, number = to(state)
    return account.account_text(view(ledger, number), asked_of(ledger, number), ADDRESS, said)


def heads(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("## ")]


def test_the_account_reads_in_the_four_sections_a_reader_expects() -> None:
    text = rendered("done")
    assert heads(text) == ["## Summary", "## The work, in order", "## References"]
    # The summary: how it is being done, and where it stands. Each is the
    # only sentence the records allow, so the blackboard writes it.
    assert "**How it is being done.** Briefed as a `Researcher`." in text
    assert "**Where it stands.** Done: a result was accepted. One run in all." in text
    # The acts, in order, each with who did it.
    assert "`a-researcher` filed this request." in text
    assert "`a-researcher` gave the go-ahead, and run `r-0001-01` was started." in text
    assert "Run `r-0001-01` returned a result, which passed every check." in text
    # The references are pins, and name the files the pin vouches for. The
    # commit is read out of the text, not written in it: what a fake ledger
    # names a commit moves whenever the number of writes does.
    assert "`runs/r-0001-01/result.yaml`" in text
    assert "`brief/r-0001-01/envelope.yaml`" in text, "the launch's pin, which is in no comment since step 5"
    assert len(re.findall(r"^- Run `r-0001-01` \w+ from|^- Run `r-0001-01` \w+ `", text, re.MULTILINE)) == 2
    assert len(re.findall(r" at `[0-9a-f]{7}`", text)) == 2
    assert text.rstrip().endswith(account.KEPT_BY)


def test_progress_is_not_an_act_and_says_nothing_in_the_account() -> None:
    """A launch written down, and a run's own report that it has started,
    are the machinery advancing. Only one go-ahead was given, so only one
    line of the account says so."""
    text = rendered("running")
    assert text.count("gave the go-ahead") == 1
    assert "handed" not in text and "has reported" not in text
    assert "## The work, in order" in text


def test_an_account_says_what_the_records_say_of_a_run_that_did_not_return() -> None:
    timed = rendered("timed-out")
    assert "Run `r-0001-01` ended without a result. It reached its time." in timed
    # The blackboard starting a run again by itself is its own act, not a go-ahead.
    assert "The blackboard started the work again by itself, as run `r-0001-02`." in timed
    assert timed.count("gave the go-ahead") == 1
    assert "**Where it stands.** The run reached its time. Two runs in all." in timed

    failed = rendered("failed")
    assert "was sent back to answer once" in failed
    assert "which was rejected: `result.finding-without-receipt`" in failed

    stopped = rendered("cancelled")
    assert "`a-researcher` stopped run `r-0001-01`." in stopped


def test_the_account_stands_on_its_own_with_nothing_of_cats() -> None:
    """Required, not a nicety: the blackboard goes on handling a person's
    request when cat is stopped, and the ledger must still read correctly."""
    alone = rendered("done")
    assert "cat's reading" not in alone.replace(account.KEPT_BY, "")
    for head in ("## Summary", "## The work, in order", "## References"):
        assert head in alone


def test_cats_sentences_are_placed_and_attributed_never_mixed_in() -> None:
    said = {"why": "The group needs the pathways named before it can choose a target.",
            "points": ["The result tells association from mechanism, which the earlier line did not."],
            "relevance": ["Bears on the venom work, though no record links the two."]}
    text = rendered("done", said)
    # Each of cat's three goes under its own heading, in its own section.
    assert "**Why it matters** — cat's reading:" in text
    assert "### Points of interest — cat's reading" in text
    assert "### Also relevant — cat's reading" in text
    # And none of it reaches a rendered sentence.
    standing = next(line for line in text.splitlines() if line.startswith("**Where it stands."))
    assert said["why"] not in standing
    for line in text.splitlines():
        if line.startswith("- **2026-"):
            assert "cat's reading" not in line
    assert heads(text) == ["## Summary", "## The work, in order", "## Cross-references", "## References"]


def test_who_acted_is_the_person_and_not_the_account_that_wrote_it() -> None:
    def named(**fields: Any) -> str:
        return account.who(model.Actor(**fields))

    assert named(actor_class="person", person="Ana", account="ana-gh") == "Ana"
    assert named(actor_class="person", account="ana-gh") == "`ana-gh`"
    assert named(actor_class="cat", person="Ana", account="cat[bot]") == "cat for Ana"
    assert named(actor_class="cat", account="cat[bot]") == "cat by itself"
    assert named(actor_class="runner", account="r") == "the run"
    assert account.who(None) == "someone"


def test_every_state_of_a_request_has_a_sentence() -> None:
    """A state with no sentence would read as a bare word to a person, so
    the eight of `RequestState` are covered and a ninth would fail here."""
    assert set(account._STANDING) == {one.value for one in model.RequestState}


def test_the_blackboard_keeps_the_account_in_the_body_as_things_change() -> None:
    ledger, board, number = to("briefed")
    body = ledger.issue(number).body
    assert account.OPENS in body and account.CLOSES in body
    # The writer's own words are above the region and untouched; the marker
    # the blackboard reads the request from is below it, where it was.
    assert body.index("Please find out.") < body.index(account.OPENS)
    assert "**Where it stands.** Briefed, waiting for a go-ahead." in body
    # And it is rewritten as the record moves on.
    say(ledger, board, number, "/go")
    after = ledger.issue(number).body
    assert "**Where it stands.** A go-ahead is given" in after
    assert after.count(account.OPENS) == 1 and "Please find out." in account.filed_text(after)


def test_an_account_a_person_edits_is_written_again() -> None:
    ledger, board, number = to("briefed")
    issue = ledger.issue(number)
    mangled = issue.body.replace("Briefed, waiting for a go-ahead", "Done, all finished")
    ledger.issues[number] = replace(issue, body=mangled, edited_by_another="a-researcher")
    say(ledger, board, number, "/go")
    after = ledger.issue(number).body
    assert "Done, all finished" not in after and "A go-ahead is given" in after


def test_a_record_the_blackboard_writes_whole_gets_no_account() -> None:
    """The mode, a stretch, an incident and work under a procedure each have
    a text the blackboard already writes entire."""
    ledger, _board, _number = to("briefed")
    for issue in ledger.issues.values():
        if issue.author == OWN:
            assert account.OPENS not in issue.body


def test_a_structured_requests_ask_is_quoted_and_prose_is_not_repeated() -> None:
    """A reader of a request filed as prose has those words immediately
    above the account; repeating them is clutter. A structured request's
    `ask` lives in a marker nobody sees, so it is quoted."""
    ledger, _board, number = to("filed")
    one = view(ledger, number)
    plain = account.account_text(one, None, ADDRESS)
    assert "**What was asked.**" not in plain and "Please find out." in account.filed_text(ledger.issue(number).body)

    structured = account.account_text(one, {"ask": "Which pathways does crotamine act on?"}, ADDRESS)
    assert "**What was asked.**" in structured
    assert "> Which pathways does crotamine act on?" in structured
    # Its words are quoted and never paraphrased.
    assert account.account_text(one, {"ask": "Please find out."}, ADDRESS) == plain


def test_cats_reading_is_recorded_and_placed_in_the_account() -> None:
    ledger, board, number = to("done")
    said = {"kind": "Commentary", "contract_version": CONTRACT_VERSION,
            "why": "The group needs the pathways named before it can choose a target.",
            "points": ["The result tells association from mechanism."],
            "relevance": ["Bears on the venom work, though no record links the two."],
            "at": "2026-12-12T12:00:00Z"}
    client = Client(As(ledger, CAT), blackboard=OWN)
    asked = client.record_commentary(number, said)
    board.input(number, asked.node_id)
    one = view(ledger, number)
    assert one.replies[-1][1].enacted
    body = ledger.issue(number).body
    assert "**Why it matters** — cat's reading:" in body
    assert "### Points of interest — cat's reading" in body
    assert "### Also relevant — cat's reading" in body
    assert said["why"] in body
    # It is placed, not mixed in: the rendered sentences are untouched.
    assert "**Where it stands.** Done: a result was accepted. One run in all." in body
    # And the reply says where it went, without repeating it.
    last = markers.without(ledger.issue(number).comments[-1].body)
    assert "A reading of this record is in its account above." in last
    assert said["why"] not in last


def test_a_reading_that_says_nothing_is_refused() -> None:
    ledger, board, number = to("done")
    client = Client(As(ledger, CAT), blackboard=OWN)
    asked = client.record_commentary(number, {"kind": "Commentary", "contract_version": CONTRACT_VERSION,
                                              "at": "2026-12-12T12:00:00Z"})
    board.input(number, asked.node_id)
    last = view(ledger, number).replies[-1][1]
    assert not last.enacted and [c.name for c in last.failed_checks or []] == ["commentary.says-nothing"]


def test_the_newest_reading_is_the_one_the_account_carries() -> None:
    ledger, board, number = to("done")
    client = Client(As(ledger, CAT), blackboard=OWN)
    for why in ("A first reading of it.", "A second, after more was known."):
        asked = client.record_commentary(number, {"kind": "Commentary", "contract_version": CONTRACT_VERSION,
                                                  "why": why, "at": "2026-12-12T12:00:00Z"})
        board.input(number, asked.node_id)
    body = ledger.issue(number).body
    assert "A second, after more was known." in body and "A first reading of it." not in body


def test_a_record_answered_before_this_release_gains_an_account() -> None:
    """The account is part of a record's coherency: one that was answered
    with no account written gains one when the blackboard next looks."""
    ledger, board, number = to("briefed")
    issue = ledger.issue(number)
    head = issue.body.split(account.OPENS, 1)[0]
    tail = issue.body.partition(account.CLOSES)[2]
    ledger.issues[number] = replace(issue, body=(head + tail).strip())
    assert account.OPENS not in ledger.issue(number).body
    board._cohere(number)
    assert account.OPENS in ledger.issue(number).body
    assert "**Where it stands.** Briefed, waiting for a go-ahead." in ledger.issue(number).body


def test_every_tool_the_cycle_is_told_to_call_is_offered_in_a_cycle() -> None:
    """record_reading was named in the cycle's instructions and left out of
    IN_A_CYCLE, so the instruction was dead text and cat could not have
    written a reading in a cycle. A name in the instructions must be a tool
    the turn is offered.

    Only names with an underscore are looked for: a tool named with one
    ordinary word (report, decide, stop) cannot be told from the word.
    """
    from catcore.cat import prompt
    from catcore.cat import tools as cat_tools

    told = prompt.cycle("a group", {}, "", {}, "")
    named = {name for name in cat_tools.TOOLS if "_" in name and name in told}
    assert "record_reading" in named, "the instructions no longer name it; this test is then pointless"
    missing = sorted(named - cat_tools.IN_A_CYCLE)
    assert not missing, f"named in the cycle's instructions but not offered there: {missing}"


def test_a_class_whose_name_begins_with_a_vowel_is_an_not_a() -> None:
    """C-BRAIN's request 90 read "Briefed as a `Explorer`"; two of the classes
    shipped begin with a vowel."""
    assert [account._a(one) for one in ("Explorer", "Antagonist", "Lightweight", "Researcher", "Builder")] == [
        "an", "an", "a", "a", "a"]
