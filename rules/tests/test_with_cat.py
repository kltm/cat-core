"""cat and the blackboard together, with a Slack held in memory and a model
that is scripted: a person asks, approves, and gets a result in context."""
from __future__ import annotations

import json

from catcore.blackboard.client import Client
from catcore.cat import Cat
from catcore.cat import mode as mode_of
from catcore.cat.slack import Memory
from catcore.cat.store import Entry, Store
from catcore.cat.turn import Limits
from catcore.contracts.log import Log
from catcore.model import Call, ModelError, Scripted, Step

from .board import LEDGER, ORG, OWN, As
from .drive import grant, make, push_result, push_status

CAT = "example-cat[bot]"
ANA, BEN = "U0000000ANA", "U0000000BEN"
CHANNEL = "C0000000001"


#: The name code gives what it tells cat has happened (`Cat._says`).
HAPPENED = "something_happened_that_people_may_need_to_hear_of"


def told(world: World, back: int = 1) -> dict:
    """The facts code gave cat when it told it something had happened, the
    newest by default. They are what cat's words are written from: no
    sentence of code's reaches the group's people."""
    seen = 0
    for _, said, _offered in reversed(world.model.stepped):
        text = (getattr(said[-1], "text", "") or "") if said else ""
        at = text.find('{"' + HAPPENED)
        if at < 0:
            continue
        seen += 1
        if seen == back:
            return json.JSONDecoder().raw_decode(text[at:])[0][HAPPENED]
    raise AssertionError("cat was told of nothing")


def calls(name: str, **arguments: object) -> Step:
    return calling(name, arguments)


def calling(name: str, arguments: dict) -> Step:
    """A call whose own arguments may include one called `name`."""
    return Step(calls=(Call(id=f"call-{name}-{len(json.dumps(arguments))}", name=name, arguments=arguments),))


class Kept(Log):
    """cat's log, with its lines kept to be read."""

    def __init__(self) -> None:
        super().__init__(None, "cat")
        self.lines: list[dict] = []

    def write(self, step: str, **fields: object) -> dict:
        made = super().write(step, **fields)  # type: ignore[arg-type]
        self.lines.append(made)
        return made


class InTheLedger:
    """cat's notebook, as a repository of the ledger held in memory: what
    cat commits there the blackboard can read, as it can on GitHub."""

    repository = f"{ORG}/cat-notebook"

    def __init__(self, ledger: object) -> None:
        self._ledger = ledger
        self.fail: str | None = None

    def commit(self, files: dict[str, bytes], message: str) -> str:
        from catcore.cat.notebook import NotebookFailed

        if self.fail:
            raise NotebookFailed(self.fail)
        if not self._ledger.repository_exists(self.repository):  # type: ignore[attr-defined]
            self._ledger.create_repository("cat-notebook")  # type: ignore[attr-defined]
        return self._ledger._commit(self.repository, dict(files))  # type: ignore[attr-defined]


class World:
    """cat, the blackboard, a ledger, and a Slack, with nothing between them
    but what each writes."""

    def __init__(self, *steps: object, limits: Limits | None = None, search: object = None,
                 notebook: bool = False, drive: object = None, kits: bool = False,
                 index: str | None = None, embeddings: str = "", tasks: bool = False) -> None:
        self.ledger, self.board = make()
        self.slack = Memory(names={ANA: "Ana Lopez", BEN: "Ben Okafor"})
        self.model = Scripted(steps=list(steps), embeddings=embeddings)
        self.client = Client(As(self.ledger, CAT), blackboard=OWN)
        self.log = Kept()
        self.cat = Cat(self.client, self.slack, self.model, Store(), account=CAT, ledger=LEDGER,
                       classes=("Researcher",), group="Example Lab", answered=self.answered, now=self.ledger.now,
                       limits=limits, log=self.log, search=search,  # type: ignore[arg-type]
                       notebook=InTheLedger(self.ledger) if notebook else None, drive=drive,
                       kit_repositories=(f"{ORG}/kits",) if kits else (),
                       index_path=index, tasks=tasks)
        self._seen: dict[int, int] = {}

    def answered(self, number: int, node_id: str):
        """The blackboard takes the input, as a webhook would bring it."""
        issue = self.ledger.issue(number)
        self.board.input(number, *(() if node_id == issue.node_id else (node_id,)))
        return next(((comment, reply) for comment, reply in self.client.read(number).replies
                     if reply.answers == node_id), None)

    def says(self, user: str, text: str, thread: str = "", direct: bool = False,
             files: dict[str, bytes] | None = None):
        message = self.slack.says("D0000000001" if direct else CHANNEL, user, text, thread, direct, files=files)
        assert self.cat.hears(message)
        while self.cat.works():
            pass
        return message

    def works_by_itself(self, direction: str = "") -> None:
        """A person tells cat to start working by itself. Whether cat does
        is cat's own state: nothing is written on the ledger for it, and
        nothing but cat is told. A cycle is put in cat's queue, which
        `cycles` runs."""
        at = self.ledger.now()
        self.cat.told_mode(mode_of.State(mode="autonomous", since=at, by="Ana Lopez", began=at,
                                         direction=direction))

    def stops_by_itself(self) -> None:
        """A person tells cat to stop working by itself."""
        self.cat.told_mode(mode_of.set_mode(mode_of.read(self.cat.store), "event-driven",
                                            at=self.ledger.now(), by="Ana Lopez"))

    def cycles(self) -> None:
        """cat wakes with no person asking, and runs what is in its queue."""
        self.cat.wakes("an event")
        while self.cat.works():
            pass

    def events(self, number: int) -> None:
        """What the blackboard said since last time reaches cat, as its
        webhook would bring it, and cat handles it."""
        for reply in self.client.events(number, after=self._seen.get(number, 0)):
            self._seen[number] = reply.event.seq
            self.cat.learns(number, reply)
        while self.cat.works():
            pass

    def posted(self) -> list[str]:
        return [text for _, _, text in self.slack.posts]


def asks_and_approves() -> tuple[World, int, str]:
    world = World(
        calls("search_ledger", query="crotamine pathways"),
        calls("file_request", title="Which pathways does crotamine act on?",
              ask="Which cellular pathways is crotamine known to act on?",
              task="List the pathways crotamine is reported to act on, each with the passage that supports it.",
              runner_class="Researcher"),
        "I filed request #1 with a Brief for a Researcher. Shall I start it?",
        calls("go_ahead", number=1),
        "Started. I will say here what comes back.",
    )
    first = world.says(ANA, f"<@{world.slack.own_id()}> which pathways does crotamine act on?")
    world.says(ANA, "go ahead", thread=first.ts)
    return world, 1, first.ts


def test_a_person_asks_approves_and_gets_the_result_in_context() -> None:
    world, number, thread = asks_and_approves()
    # The request is on the ledger as cat's, for the person, with the link to her message.
    view = world.client.read(number)
    assert view.issue.author == CAT and view.state == "launching"
    filed, launched = view.replies[0][1], view.replies[2][1]
    assert (filed.event.asked_by.actor_class, filed.event.asked_by.person) == ("cat", "Ana Lopez")
    assert launched.event.asked_by.person == "Ana Lopez"
    assert str(launched.event.asked_by.message).endswith(f"thread_ts={thread}&cid={CHANNEL}")
    # Both of cat's replies went into the thread the question started.
    assert world.slack.posts == [
        (CHANNEL, thread, "I filed request #1 with a Brief for a Researcher. Shall I start it?"),
        (CHANNEL, thread, "Started. I will say here what comes back."),
    ]

    # The run reports, and its Result is accepted. cat hears of it from the blackboard.
    world.model.steps += [
        calls("read_request", number=number),
        calls("read_result", number=number),
        calls("assess", number=number, value="accepted", reason="Each pathway has a quoted passage.", mine=True),
        ("The result is back: two pathways, each with a quoted passage. I read it as well supported. "
         "Do you want it run again with a wider search, or is this enough?"),
    ]
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    world.events(number)
    assert world.slack.posts[-1][:2] == (CHANNEL, thread) and world.posted()[-1].startswith("The result is back")
    # What cat read of the request says when it was filed: an answer taken from the ledger is dated.
    seen = json.loads(world.cat.store.thread(f"slack:{CHANNEL}:{thread}").history[-6].text)
    assert seen["kind"] == "request" and seen["filed_at"] == world.ledger.issue(number).created_at != ""
    # cat read the result the blackboard pinned: a finding, and the passage quoted behind it.
    read = json.loads(world.cat.store.thread(f"slack:{CHANNEL}:{thread}").history[-4].text)
    assert read["run"] == "r-0001-01" and read["statements"][0]["receipts"][0]["quote"]
    # The model was given the event as data, with what the blackboard said of the result.
    _, said, offered = world.model.stepped[-4]
    assert "An event from the blackboard, as data" in said[-1].text and '"event": "result-accepted"' in said[-1].text
    assert "go_ahead" in offered
    # cat's own assessment is on the request, as cat's and nobody else's.
    assert {who: one.value for (_, who), one in world.client.read(number).assessments.items()} == {CAT: "accepted"}
    # The same event delivered again starts nothing.
    world._seen[number] = 0
    world.events(number)
    assert len(world.slack.posts) == 3


def test_cat_carries_the_groups_lab_and_intent_as_context_at_a_known_version() -> None:
    from catcore.blackboard import documents

    world = World("Noted.", "Noted again.", "And again.")
    # A group that has written neither: cat is told nothing of them.
    assert world.client.documents(ORG) == {}
    world.says(ANA, f"<@{world.slack.own_id()}> hello")
    assert "has written about itself" not in world.model.stepped[-1][0]
    assert world.log.lines[-1]["attributes"]["context"] == {}

    # The group writes them, in its own repository.
    world.ledger.create_repository(documents.REPOSITORY)
    repository = f"{ORG}/{documents.REPOSITORY}"
    first = world.ledger.commit(repository, {
        "LAB.md": "# Lab: Example Lab\n\nWe study venoms. PI: Ana Lopez. Set {x} is ours.\n",
        "INTENT.md": "# Intent\n\nTo understand venom pathways well enough to save lives. [@Ana: confirm]\n",
        "notes.md": "Not one of the two.",
    }, "the group's documents")
    held = world.client.documents(ORG)
    assert set(held) == {"LAB", "INTENT"} and {one.version for one in held.values()} == {first}
    assert not held["LAB"].cut
    world.cat.reads(held)
    world.says(ANA, f"<@{world.slack.own_id()}> hello again")
    given = world.model.stepped[-1][0]
    # Each is given whole, between its own marks, with the version it was read at; braces are the group's.
    assert f"[LAB, as of version {first[:12]}]\n# Lab: Example Lab" in given and "Set {x} is ours." in given
    assert "[end of INTENT]" in given and "Not one of the two." not in given
    # The INTENT is context and never a task, and what the group left open is not cat's to fill.
    assert "An INTENT is what the group is after and never a list to complete." in given and "[@Name: fill in]" in given
    assert given.index("has written about itself") < given.index("What you never do")
    # What the turn was given is in its line of the log.
    assert world.log.lines[-1]["attributes"]["context"] == {"LAB": first, "INTENT": first}

    # The group changes one; cat reads again and is given the new text at the new version.
    second = world.ledger.commit(repository, {"LAB.md": "# Lab: Example Lab\n\nWe study venoms and toxins.\n"},
                                 "a change")
    world.cat.reads(world.client.documents(ORG))
    world.says(ANA, f"<@{world.slack.own_id()}> and again")
    given = world.model.stepped[-1][0]
    assert "venoms and toxins" in given and f"[INTENT, as of version {second[:12]}]" in given
    assert world.log.lines[-1]["attributes"]["context"] == {"LAB": second, "INTENT": second}

    # One of the two alone is given alone, and a long one is cut and said to be.
    world.ledger.commit(repository, {"INTENT.md": "", "LAB.md": "word " * 10_000}, "one, and long")
    held = world.client.documents(ORG)
    assert set(held) == {"LAB"} and held["LAB"].cut and len(held["LAB"].text) <= documents.LIMIT
    world.cat.reads(held)
    assert "cut short: its beginning only" in world.cat.system and "[INTENT" not in world.cat.system
    assert "Below is the group's LAB, as the group wrote it." in world.cat.system


def test_the_service_reads_the_groups_documents_again_while_it_runs(monkeypatch) -> None:
    import time

    from catcore.blackboard import documents
    from catcore.cat import service
    from fastapi.testclient import TestClient

    world = World()
    monkeypatch.setattr(service, "CLASSES_S", 0.0)
    world.ledger.create_repository(documents.REPOSITORY)
    world.ledger.commit(f"{ORG}/{documents.REPOSITORY}", {"LAB.md": "We study venoms."}, "the group's LAB")
    app = service.create_app(cat_factory=lambda: world.cat, webhook_secret=b"w", signing_secret=b"s", ledger=LEDGER,
                             classes=lambda cat: tuple(cat.classes),
                             documents=lambda cat: cat.client.documents(ORG))
    assert world.cat.documents == {}
    with TestClient(app):
        end = time.monotonic() + 5
        while time.monotonic() < end and not world.cat.documents:
            time.sleep(0.05)
    assert world.cat.documents["LAB"].text == "We study venoms." and "We study venoms." in world.cat.system


def test_cat_searches_the_web_only_where_the_installation_has_a_search() -> None:
    from catcore.cat import tools
    from catcore.cat.web_search import SearchFailed

    # No search: the tool is not offered, the prompt says nothing of it, and a call is refused.
    world = World(calls("web_search", query="crotamine pathways"), "I have no web search here.")
    message = world.says(ANA, f"<@{world.slack.own_id()}> where would I read about crotamine?")
    system, _, offered = world.model.stepped[0]
    assert "web_search" not in offered and "Finding pages" not in system
    refused = json.loads(world.cat.store.thread(message.key).history[-2].text)
    assert refused == {"refused": "web-search-not-set-up"}

    asked: list[tuple[str, str]] = []

    def search(query: str, domain: str = "") -> list[dict[str, str]]:
        asked.append((query, domain))
        if query == "down":
            raise SearchFailed("http-401")
        return [{"title": "Crotamine", "address": "https://example.org/crotamine", "quoted_by_the_search": "A toxin."}]

    world = World(calls("web_search", query="crotamine pathways", domain="example.org"),
                  calls("web_search", query="down"),
                  *[calls("web_search", query=f"again {n}") for n in range(3)],
                  "One place to look: <https://example.org/crotamine|Crotamine>, from a web search.",
                  search=search)
    message = world.says(ANA, f"<@{world.slack.own_id()}> where would I read about crotamine?")
    system, _, offered = world.model.stepped[0]
    assert "web_search" in offered and "it has not been read" in system
    history = world.cat.store.thread(message.key).history
    results = [json.loads(one.text) for one in history if one.kind == "result"]
    # What comes back says what it is: places to look on the open web, not read and not checked.
    assert results[0]["standing"] == "open web" and results[0]["results"][0]["address"].endswith("/crotamine")
    assert "Nothing here has been read or checked" in results[0]["note"] and asked[0] == (
        "crotamine pathways", "example.org")
    # A search that fails says so, by the kind of failure and nothing more.
    assert results[1] == {"error": "web-search-failed", "reason": "http-401"}
    # A turn may make so many and no more.
    assert results[4] == {"refused": "web-search-limit", "searches_a_turn": tools.SEARCHES} and len(asked) == 4
    # The turn's line in the log says what was searched for.
    read = world.log.lines[-1]["attributes"]["read"]
    assert read[0] == {"web_search": "crotamine pathways", "found": 1} and read[1] == {
        "web_search": "down", "failed": "http-401"}


def test_one_piece_of_work_is_found_in_cats_log_under_the_requests_own_name() -> None:
    world, number, thread = asks_and_approves()
    request = {"repository": LEDGER, "number": number}
    asked = [line for line in world.log.lines if line["body"] == "asked"]
    # Each input cat wrote has a line of its own, with the request in the
    # field the blackboard and a runner use for it.
    assert [(line["request"], line["attributes"]["operation"]) for line in asked] == [
        (request, "submit_request"), (request, "file_brief"), (request, "approve_launch")]
    # It names what was written by the id the blackboard's reply answers.
    answers = [reply.answers for _, reply in world.client.read(number).replies]
    assert [line["attributes"]["input_id"] for line in asked] == answers[:3]
    # The steps of one turn share an id, and the next turn has another.
    turns = [line for line in world.log.lines if line["body"] == "turn"]
    assert asked[0]["trace_id"] == asked[1]["trace_id"] == turns[0]["trace_id"]
    assert asked[2]["trace_id"] == turns[1]["trace_id"] != turns[0]["trace_id"]
    # A turn that an event started names the request and the run.
    world.model.steps += ["The result is back."]
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    world.events(number)
    last = [line for line in world.log.lines if line["body"] == "turn"][-1]
    assert (last["request"], last["run_id"]) == (request, "r-0001-01")
    # What a tool tells the model of a request includes where a person reads it.
    held = world.cat.store.thread(f"slack:{CHANNEL}:{thread}").history
    filed = next(json.loads(one.text) for one in held if one.kind == "result" and one.name == "file_request")
    event = next(json.loads(one.text) for one in held if one.kind == "event")
    assert filed["address"] == event["address"] == f"https://github.com/{LEDGER}/issues/{number}"


def test_the_logs_steps_carry_the_id_of_the_thread_that_handles_them() -> None:
    import threading

    log, made = Log(None, "cat"), {}

    def handle(name: str, wait: threading.Event, go: threading.Event) -> None:
        log.begin(name)
        wait.set()
        go.wait(5)
        made[name] = log.write("step")["trace_id"]

    first_began, second_began, go = threading.Event(), threading.Event(), threading.Event()
    one = threading.Thread(target=handle, args=("first", first_began, go))
    two = threading.Thread(target=handle, args=("second", second_began, go))
    one.start()
    first_began.wait(5)
    two.start()
    second_began.wait(5)
    go.set()
    one.join(5)
    two.join(5)
    # The second thread's input began after the first's and did not take its lines.
    assert made == {"first": "first", "second": "second"}


def test_cat_carries_a_word_only_for_a_person_and_never_from_a_direct_message() -> None:
    world = World(
        calls("file_request", title="A question", ask="A question?", task="Answer it.", runner_class="Researcher"),
        "I cannot file from a direct message. Ask me in a channel.",
    )
    world.says(ANA, "look into this for me", direct=True)
    refused = json.loads(world.cat.store.thread("slack:D0000000001:").history[-2].text)
    assert refused == {"refused": "not-from-a-direct-message"}
    assert world.ledger.issues == {} and world.slack.posts[-1][1] is None

    # In a turn an event started there is no person to act for.
    world, number, thread = asks_and_approves()
    world.model.steps += [calls("run_again", number=number), "It is back."]
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    world.events(number)
    history = world.cat.store.thread(f"slack:{CHANNEL}:{thread}").history
    assert json.loads(history[-2].text) == {"refused": "no-person-asked"}
    assert world.client.read(number).launches == 1


def test_a_result_is_read_only_as_the_blackboard_pinned_it() -> None:
    world, number, _ = asks_and_approves()
    assert world.client.result(number) is None  # nothing accepted yet
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    assert world.client.result(number)["run_id"] == "r-0001-01"
    # The runner's repository changes afterwards: the pinned commit is what is read.
    repository = world.board.repository(number)
    world.ledger.runner_writes(repository, {"runs/r-0001-01/result.yaml": "summary: something else\n"})
    assert world.client.result(number)["run_id"] == "r-0001-01"
    assert world.client.result(number, "r-0001-07") is None
    # A file at the pinned commit that is not the one the pin names is not given.
    world.ledger.read = lambda repository, path, ref=None: b"summary: something else\n"
    assert world.client.result(number) is None


def test_a_refusal_reaches_the_model_as_its_failed_checks() -> None:
    world = World(
        calls("file_request", title="A question", ask="A question?", task="Answer it.", runner_class="Builder"),
        calls("go_ahead", number=7),
        "That class is not one I can use here.",
    )
    first = world.says(ANA, f"<@{world.slack.own_id()}> build me something")
    history = world.cat.store.thread(first.key).history
    assert json.loads(history[2].text) == {"refused": "class-not-known", "classes": ["Researcher"]}
    # A request that does not exist: the ledger's error is named by its kind, and nothing is raised.
    assert json.loads(history[4].text)["error"] == "ledger-not-reached"


def test_cat_stays_out_until_called_on_and_leaves_when_told() -> None:
    world = World("Here.", calls("leave_thread"), "I will stay out of this thread until I am mentioned.", "Back.")
    quiet = world.slack.says(CHANNEL, ANA, "does anyone know?")
    world.cat.hears(quiet)
    world.cat.works()
    assert world.slack.posts == []
    first = world.says(ANA, f"<@{world.slack.own_id()}> are you there?")
    world.says(BEN, "<@U0000000ANA> I think so", thread=first.ts)
    world.says(BEN, "cat, please leave this thread", thread=first.ts)
    world.says(ANA, "anyone?", thread=first.ts)
    assert world.posted() == ["Here.", "I will stay out of this thread until I am mentioned."]
    world.says(ANA, f"<@{world.slack.own_id()}> come back", thread=first.ts)
    assert world.posted()[-1] == "Back."
    # The model saw who spoke, by name, and never the mention of cat itself.
    assert world.model.stepped[0][1][0].text.endswith("Ana Lopez: are you there?")


def test_a_turn_stops_at_its_limit_with_a_fixed_line_and_goes_on_when_asked() -> None:
    looking = [calls("search_ledger", query=f"query {i}") for i in range(2)]
    world = World(*looking, "I found nothing yet.", "Still nothing.", limits=Limits(steps=2, question_steps=3))
    first = world.says(ANA, f"<@{world.slack.own_id()}> find it")
    assert world.posted()[-1].startswith("I found nothing yet.\n\n_I stopped at my limit of 2 steps")
    # The last step was given no tools.
    assert world.model.stepped[-1][2] == ()
    world.model.steps[:0] = [calls("search_ledger", query="query 9")]
    world.says(ANA, "keep going", thread=first.ts)
    assert "my limit for one question" in world.posted()[-1]


def test_cat_says_so_when_the_model_cannot_be_asked_and_says_nothing_when_it_chooses_to() -> None:
    world = World(ModelError("rate-limit"), calls("stay_silent", reason="an acknowledgement"))
    first = world.says(ANA, f"<@{world.slack.own_id()}> hello")
    assert "did not answer (rate-limit)" in world.posted()[-1]
    world.says(ANA, "thanks", thread=first.ts)
    assert len(world.slack.posts) == 1


def test_the_thread_hears_of_an_incident_in_fixed_words_and_of_a_stop_made_elsewhere_in_cats_own() -> None:
    """An incident is the one thing code says in fixed words: cat's tools
    can read what was set aside, so no turn of the model's is run at the
    moment it is. A run somebody else stopped is cat's to speak of, or not."""
    world, number, _ = asks_and_approves()
    planted = world.ledger.says(number, "The participant's date of birth: 1901-01-01.", "a-researcher")
    world.board.input(number, planted.node_id)
    world.events(number)
    heard = world.posted()[-1]
    assert heard.startswith(f"Something on request #{number} was set aside") and "1901" not in heard
    assert not world.model.steps  # no model was asked

    stopped = world.ledger.says(number, "/stop", "a-researcher")
    world.board.input(number, stopped.node_id)
    asked = len(world.model.stepped)
    world.model.steps += ["That run was stopped before it returned anything, so the question is still open."]
    world.events(number)
    assert world.posted()[-1] == "That run was stopped before it returned anything, so the question is still open."
    # It was a turn of cat's in the request's thread, shown the event as the blackboard said it.
    shown = json.dumps([one.text for one in world.model.stepped[asked][1]])
    assert "run-cancelled" in shown and "r-0001-01" in shown


def test_an_event_told_before_the_service_stopped_is_not_told_again() -> None:
    world, number, _ = asks_and_approves()
    planted = world.ledger.says(number, "The participant's date of birth: 1901-01-01.", "a-researcher")
    world.board.input(number, planted.node_id)
    for reply in world.client.events(number):
        world.cat.learns(number, reply)
    # The service stops after it posted and before it marked the event as handled.
    done, world.cat.store.done = world.cat.store.done, lambda item: None
    assert world.cat.works()
    world.cat.store.done = done
    told = len(world.slack.posts)
    assert world.cat.store.recover() == 1
    while world.cat.works():
        pass
    assert len(world.slack.posts) == told


def test_a_stop_cat_carried_itself_is_not_told_to_the_thread_twice() -> None:
    world, number, thread = asks_and_approves()
    world.model.steps += [calls("stop", number=number), "Stopped."]
    world.says(BEN, "stop that run", thread=thread)
    stopped = world.client.read(number).replies[-1][1]
    assert (stopped.event.event_kind, stopped.event.asked_by.person) == ("run-cancelled", "Ben Okafor")
    world.events(number)
    assert world.posted()[-1] == "Stopped."


def test_only_a_request_cat_filed_names_the_thread_its_events_go_to() -> None:
    world, number, _ = asks_and_approves()
    # A person files a request by hand whose structure names that same thread's first message.
    body = world.ledger.issue(number).body
    other = world.ledger.opens("Another question", body, author="a-researcher")
    world.board.input(other)
    planted = world.ledger.says(other, "The participant's date of birth: 1901-01-01.", "a-researcher")
    world.board.input(other, planted.node_id)
    before = len(world.slack.posts)
    world.events(other)
    assert len(world.slack.posts) == before


def test_a_turn_cut_off_by_a_stop_of_the_service_goes_on_from_what_it_had_done() -> None:
    world = World("Request 4 is done.")
    message = world.slack.says(CHANNEL, ANA, f"<@{world.slack.own_id()}> how is request 4?")
    entry = f"slack:{CHANNEL}:{message.ts}"
    # What the service had kept when it stopped: the message, one call, and its result.
    thread = world.cat.store.thread(message.key, CHANNEL, message.root)
    thread.summoned = True
    thread.history += [
        Entry(kind="person", id=entry, who=ANA, text="how is request 4?", at="2026-12-09T18:00:00+00:00"),
        Entry(kind="call", calls=[{"id": "c1", "name": "read_request", "arguments": {"number": 4}}]),
        Entry(kind="result", call_id="c1", name="read_request", text='{"state": "done"}'),
    ]
    world.cat.store.save(thread)
    world.cat.hears(message)
    assert world.cat.store.take() is not None  # in hand when the service stopped
    assert world.cat.store.recover() == 1
    while world.cat.works():
        pass
    assert world.posted() == ["Request 4 is done."]
    kept = world.cat.store.thread(message.key).history
    assert [one.kind for one in kept] == ["person", "call", "result", "cat"]
    # The model went on from the result it already had.
    assert world.model.stepped[0][1][-1].text == '{"state": "done"}'
    # Taken up once more after it was answered, it is not answered twice.
    world.cat.store.put("again", message.key, True, {"message": dict(message.__dict__)})
    world.cat.works()
    assert world.posted() == ["Request 4 is done."]


def test_what_the_blackboard_said_while_cat_was_stopped_is_taken_in_on_start() -> None:
    world, number, _ = asks_and_approves()
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    world.model.steps += ["The result is back."]
    assert world.cat.starts(world.ledger.now().replace(year=2000)) == 1
    while world.cat.works():
        pass
    assert world.posted()[-1] == "The result is back."


def test_the_blackboards_reply_reaches_cat_by_githubs_webhook_and_only_from_the_ledger() -> None:
    import time

    from catcore.blackboard import signature
    from catcore.cat.service import HEALTH, WEBHOOK, create_app
    from fastapi.testclient import TestClient

    world, number, _ = asks_and_approves()
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    comment, reply = world.client.read(number).replies[-1]
    assert reply.event.event_kind == "result-accepted"
    world.model.steps += ["The result is back."]
    # So that the start finds nothing said meanwhile, and the webhook is what brings the reply.
    world.cat.store.note("heard", "2100-01-01T00:00:00+00:00")
    secret = b"a webhook secret"
    app = create_app(cat_factory=lambda: world.cat, webhook_secret=secret, signing_secret=b"s", ledger=LEDGER)

    def sent(client: TestClient, repository: str) -> int:
        body = json.dumps({
            "action": "created", "issue": {"number": number}, "repository": {"full_name": repository},
            "comment": {"node_id": comment.node_id, "id": comment.id, "user": {"login": comment.author},
                        "body": comment.body, "created_at": comment.created_at}}).encode()
        return client.post(WEBHOOK, content=body, headers={
            "X-Hub-Signature-256": signature.expected(secret, body), "X-GitHub-Event": "issue_comment"}).status_code

    def quiet(client: TestClient, handled: int) -> None:
        end = time.monotonic() + 5
        while time.monotonic() < end:
            health = client.get(HEALTH).json()
            if health["ready"] and health["handled"] >= handled and not health["waiting"]:
                break
            time.sleep(0.05)
        time.sleep(0.2)

    with TestClient(app) as client:
        quiet(client, 0)
        before = len(world.slack.posts)
        # The same reply as another repository's comment is nothing to cat.
        assert sent(client, "example-org/elsewhere") == 202
        quiet(client, 0)
        assert len(world.slack.posts) == before
        assert sent(client, LEDGER) == 202
        quiet(client, 1)
        assert world.posted()[-1] == "The result is back."
        # Delivered again, it is known already.
        assert sent(client, LEDGER) == 202
        quiet(client, 1)
    assert len(world.slack.posts) == before + 1


def test_a_cat_with_nothing_kept_tells_of_nothing_from_before_it_started() -> None:
    import time

    from catcore.cat.service import HEALTH, create_app
    from fastapi.testclient import TestClient

    world, number, _ = asks_and_approves()
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    # A second cat with the same accounts and an empty store: a first
    # install, or a trial beside the one that runs.
    model = Scripted(steps=["Told a second time."])
    fresh = Cat(world.client, world.slack, model, Store(), account=CAT, ledger=LEDGER, classes=("Researcher",),
                group="Example Lab", answered=world.answered, now=world.ledger.now)
    posts = len(world.slack.posts)
    app = create_app(cat_factory=lambda: fresh, webhook_secret=b"w", signing_secret=b"s", ledger=LEDGER,
                     now=lambda: world.ledger.now().timestamp())
    with TestClient(app) as client:
        end = time.monotonic() + 5
        while time.monotonic() < end and not client.get(HEALTH).json()["ready"]:
            time.sleep(0.05)
        time.sleep(0.5)
        assert client.get(HEALTH).json()["ready"]
    assert len(world.slack.posts) == posts and model.stepped == []
    # From here on it asks from when it started.
    assert fresh.store.fact("heard")


def test_the_service_takes_in_on_start_what_the_blackboard_said_while_it_was_stopped() -> None:
    import time

    from catcore.cat.service import HEALTH, create_app
    from fastapi.testclient import TestClient

    world, number, _ = asks_and_approves()
    push_status(world.ledger, world.board, number)
    push_result(world.ledger, world.board, number)
    world.model.steps += ["The result is back."]
    world.cat.store.note("heard", world.ledger.now().replace(year=2000).isoformat())
    app = create_app(cat_factory=lambda: world.cat, webhook_secret=b"w", signing_secret=b"s", ledger=LEDGER)
    with TestClient(app) as client:
        end = time.monotonic() + 5
        while time.monotonic() < end and client.get(HEALTH).json()["handled"] < 1:
            time.sleep(0.05)
    assert world.posted()[-1] == "The result is back."



def test_cat_carries_a_persons_word_on_whether_it_works_by_itself_never_from_a_direct_message() -> None:
    """Whether cat works by itself is cat's own state, and a person changes
    it by telling cat in a channel thread. Nothing of it reaches the
    ledger, and nothing said in a direct message changes it."""
    world = World(
        calls("set_mode", mode="autonomous"),
        "I am granted nothing to start by myself.",
        calls("read_mode"),
        calls("set_mode", mode="autonomous"),
        "I am working by myself now.",
        # A person's word puts a cycle in cat's queue at once, which the same
        # call drains: cat does not wait for the clock to start working.
        calls("decide", summary="Nothing to start yet."),
        calls("call_meeting"),
        "I will finish what is out and report.",
        calls("clear_meeting", direction="Look at the second pathway first."),
        "Carrying on; no report, then.",
        calls("decide", summary="Nothing to start yet."),
        calls("set_mode", mode="event-driven"),
        "I cannot change that from a direct message.",
    )
    # With nothing granted there is nothing to turn on, and the tool says so.
    asked = world.says(ANA, f"<@{world.slack.own_id()}> please start working by yourself")
    refused = json.loads(next(one for one in world.cat.store.thread(
        f"slack:{CHANNEL}:{asked.ts}").history if one.kind == "result").text)
    assert refused["refused"] == "nothing-granted" and "RESOURCES.md" in refused["note"]
    assert mode_of.read(world.cat.store).mode == "event-driven"
    grant(world.ledger)
    world.board.tick()
    issues = set(world.ledger.issues)

    first = world.says(ANA, f"<@{world.slack.own_id()}> please start working by yourself")
    history = world.cat.store.thread(f"slack:{CHANNEL}:{first.ts}").history
    read, told = (json.loads(entry.text) for entry in history if entry.kind == "result")
    assert read["mode"] == "event-driven"
    assert (read["resources"]["granted"], read["resources"]["runs_in_a_window"]) == (True, 3)
    assert told["mode"] == "autonomous" and mode_of.read(world.cat.store).mode == "autonomous"
    # The person who said it is kept, with their own words as the direction.
    held = mode_of.read(world.cat.store)
    assert held.by == "Ana Lopez" and "start working by yourself" in held.direction
    # And nothing of it is on the ledger: no issue opened, none commented on.
    assert set(world.ledger.issues) == issues
    assert all(not world.ledger.issue(n).comments for n in issues)

    world.says(BEN, "stop starting things and give us a report", first.ts)
    assert mode_of.read(world.cat.store).mode == "meeting"
    # Telling it to carry on before the report is written waves the report
    # off: a stretch causes one unless a person says it is not needed.
    world.says(BEN, "carry on: look at the second pathway first", first.ts)
    held = mode_of.read(world.cat.store)
    assert (held.mode, held.by) == ("autonomous", "Ben Okafor")
    assert "second pathway" in held.direction
    world.says(ANA, "stop working by yourself", direct=True)
    refused = json.loads(world.cat.store.thread("slack:D0000000001:").history[-2].text)
    assert refused == {"refused": "not-from-a-direct-message"}
    assert mode_of.read(world.cat.store).mode == "autonomous"
    assert set(world.ledger.issues) == issues


def tools_call(world: World, name: str, **arguments: object) -> str:
    from catcore.cat import tools
    from catcore.cat.store import Thread

    ctx = tools.Context(client=world.client, slack=world.slack, thread=Thread(key="k", channel=CHANNEL, root="1.0"),
                        account=CAT, ledger=LEDGER, classes=("Researcher",), answered=world.answered,
                        now=world.ledger.now)
    return tools.call(ctx, name, dict(arguments))


def test_cat_says_what_a_request_came_from_and_carries_a_persons_mark_and_what_is_known() -> None:
    world, first, thread = asks_and_approves()
    push_status(world.ledger, world.board, first)
    push_result(world.ledger, world.board, first)
    world.model.steps += [
        "The result is back.",
        calls("read_result", number=first),
        calls("file_request", title="Which of those pathways are in muscle?", ask="Which are in muscle cells?",
              task="Of the pathways found, say which are reported in muscle cells.", runner_class="Researcher"),
        "Filed as a follow-up. Go ahead?",
        calls("mark", number=first, mark="heat", heat=2, reason="Two sources agree on the first pathway."),
        calls("record_known", known="refuted", claim="Crotamine acts only on sodium channels.",
              evidence=[{"reference": f"#{first}", "quote": "It also acts on potassium channels."}], about=[first]),
        calls("read_lines"),
        "Marked, and recorded.",
    ]
    world.events(first)
    world.says(ANA, "follow that up for muscle cells", thread)
    second = max(world.ledger.issues)
    # The follow-up names what was read before its Brief was written. The model wrote none of it.
    assert world.client.read(second).parents == [first]
    world.says(BEN, "that first pathway is worth more attention, two sources agree; and record that the "
                    "sodium-only claim is refuted by the result", thread)
    marked = world.client.read(first).marks["heat"]
    assert (marked.heat, marked.a_persons, marked.by.person) == (2, True, "Ben Okafor")
    known = max(world.ledger.issues)
    seen = world.client.read(known)
    assert (seen.known, seen.provisional, seen.parents, seen.filed_by.person) == ("refuted", False, [first], "Ben Okafor")
    # What it is about is in the body a person reads, not only in the marker:
    # the connection is what someone follows the knowledge process by.
    assert f"About #{first}." in seen.issue.body
    history = world.cat.store.thread(f"slack:{CHANNEL}:{thread}").history
    read = next(json.loads(entry.text) for entry in reversed(history) if entry.kind == "result" and "lines" in entry.text)
    line = read["lines"][0]
    assert (line["starts_at"], line["whose"]) == (first, "a person's")
    assert [one["number"] for one in line["records"]] == [first, second, known]
    assert line["marks_on_the_line"][0]["reason"].endswith("Two sources agree on the first pathway.")
    assert line["records"][2]["kind"] == "known-not-so"


def test_a_message_cat_answers_is_not_reacted_to() -> None:
    """The reaction went on every message cat took up after kltm, 2026-12-12,
    read a ten-step turn's two minutes of silence as nothing happening:
    "Three minute lag threw me... I'd use the 'cat' reaction to show that it
    was seen." A turn now says what it is about to do while it works, which
    is the better answer to that (kltm, 2026-12-20), so a turn that answers
    does not react as well."""
    world = World("Here.")
    message = world.says(ANA, f"<@{world.slack.own_id()}> are you there?")
    # A turn that answers does not react: the answer is the acknowledgement.
    assert [text for _, _, text in world.slack.posts] == ["Here."]
    assert world.slack.reacted == []
    assert not world.cat.hears(message)   # and the same message is not taken up twice


def test_a_message_cat_reads_and_does_not_answer_is_reacted_to() -> None:
    """The reaction says read, and nothing more is coming. It used to go on
    every message cat took up, as a sign that a long turn had not died; a
    turn now says what it is about to do while it works, so the reaction
    went back to meaning what it looks like it means (kltm, 2026-12-20: "the
    cat emoji may be better left for places that cat should acknowledge that
    it has seen or read something, but it is not expected to respond")."""
    world = World(calls("stay_silent", reason="an acknowledgement"))
    message = world.says(ANA, f"<@{world.slack.own_id()}> thanks!")
    assert [text for _, _, text in world.slack.posts] == []
    assert world.slack.reacted == [(CHANNEL, message.ts)]


def test_a_turn_is_not_failed_when_the_app_may_not_react() -> None:
    """An app without `reactions:write` does not react, and the turn stands."""
    world = World(calls("stay_silent", reason="an acknowledgement"))

    def refuse(channel: str, ts: str) -> None:
        raise RuntimeError("missing_scope")

    world.slack.seen = refuse  # type: ignore[method-assign]
    world.says(ANA, f"<@{world.slack.own_id()}> thanks!")
    assert [text for _, _, text in world.slack.posts] == []
    assert any(one["body"] == "not marked as seen" for one in world.log.lines)


def test_briefing_several_of_a_persons_requests_does_not_make_them_one_line() -> None:
    """2026-12-12: asked to brief four of his questions, cat read all four
    and then briefed each. What a Brief came from was taken from what the
    thread had read, so every Brief claimed the other three as its descent
    and four unrelated questions became one line of work."""
    world = World(
        calls("read_request", number=1),
        calls("read_request", number=2),
        calling("change_brief", {"number": 1, "task": "Find what is reported, with passages.",
                                 "runner_class": "Researcher", "may_read": ["https://example.org/one"]}),
        calling("change_brief", {"number": 2, "task": "Find what is reported, with passages.",
                                 "runner_class": "Researcher", "may_read": ["https://example.org/two"]}),
        "Briefed both.",
    )
    first = world.ledger.opens("One question", "Please look into it.")
    second = world.ledger.opens("Another question", "Please look into this too.")
    world.board.input(first)
    world.board.input(second)
    world.says(ANA, f"<@{world.slack.own_id()}> brief both of those")
    # Each was briefed, and neither claims to have come from the other.
    for number in (first, second):
        seen = world.client.read(number)
        assert seen.state == "briefed", number
        assert seen.parents == [], (number, seen.parents)


def test_cat_searches_the_records_from_its_own_index_and_says_so_where_there_is_none(tmp_path) -> None:
    """The index is a projection of the ledger, brought up on cat's own
    clock. Cat has spent whole cycles reading earlier records one at a time
    to re-establish what a line already found; a question put to the records
    is one call (C-BRAIN, 2026-12-15)."""
    world = World(calls("search_records", about="slow waves after stroke"), "Here is what bears on it.",
                  index=str(tmp_path / "index.json"), embeddings="an-embedding")
    first = world.ledger.opens("Slow waves after stroke in mice", "What is known?")
    world.board.input(first)
    second = world.ledger.opens("Crotamine and sodium channels", "What is known?")
    world.board.input(second)

    world.cat.ticks()
    assert world.cat.index is not None
    assert sorted(world.cat.index.units) == [f"record:{first}", f"record:{second}"]
    assert any(one.get("body") == "index" for one in world.log.lines), "a pass that embedded says so"

    message = world.says(ANA, f"<@{world.slack.own_id()}> what do we already have on slow waves after stroke?")
    read = next(json.loads(one.text) for one in reversed(world.cat.store.thread(message.key).history)
                if one.kind == "result" and "found" in one.text)
    assert read["found"] and read["found"][0]["number"] == first, "the nearest record first"

    # A second pass over an unchanged ledger embeds nothing.
    before = len(world.model.embedded)
    world.cat.store.note("cycle-looked", "")
    world.cat.ticks()
    assert len(world.model.embedded) == before


def test_an_installation_with_no_deployment_for_vectors_keeps_no_index(tmp_path) -> None:
    world = World(calls("search_records", about="anything"), "I have no index.",
                  index=str(tmp_path / "index.json"))
    assert world.cat.index is None, "no deployment, no index"
    world.cat.ticks()
    assert not (tmp_path / "index.json").exists()
    message = world.says(ANA, f"<@{world.slack.own_id()}> what do we have on anything?")
    _, _, offered = world.model.stepped[0]
    assert "search_records" not in offered, "a tool for what the installation lacks is not offered"
    refused = json.loads(world.cat.store.thread(message.key).history[-2].text)
    assert refused["refused"] == "no-index"


def test_cat_reads_the_groups_corpus_and_says_plainly_when_it_holds_nothing(tmp_path) -> None:
    """A group may have written no corpus — C-BRAIN has none — and then the
    tools are not offered at all. Where there is one, cat searches it before
    the open web, and what it does not hold is said rather than left as
    silence."""
    from catcore.cat import corpus as corpus_of

    # No corpus: no tool for it, and nothing claims the group wrote nothing.
    bare = World(calls("search_corpus", about="anything"), "There is no corpus here.",
                 index=str(tmp_path / "a.json"), embeddings="an-embedding")
    message = bare.says(ANA, f"<@{bare.slack.own_id()}> what do our own documents say?")
    _, _, offered = bare.model.stepped[0]
    assert not {"search_corpus", "grep_corpus", "describe_corpus"} & set(offered)
    assert json.loads(bare.cat.store.thread(message.key).history[-2].text)["refused"] == "no-corpus"

    # With one, its files are read at the commit the repository is at, and
    # indexed beside the records.
    world = World(calls("describe_corpus"), calls("search_corpus", about="how we handle slow waves"),
                  calls("grep_corpus", words="SOP-14"), "Here is what our documents say.",
                  index=str(tmp_path / "b.json"), embeddings="an-embedding")
    world.ledger.create_repository("handbook")
    world.ledger.commit(f"{ORG}/handbook", {
        "docs/slow-waves.md": "How we handle slow waves after stroke: see SOP-14 for the state checks.",
        "docs/other.md": "Something else entirely about pipetting.",
    }, "the handbook")
    world.cat.corpus = corpus_of.Corpus(sources=(corpus_of.Source(
        name="handbook", repository=f"{ORG}/handbook", directory="docs",
        standing="knowledge-base", about="How this group does things."),))
    world.cat.ticks()
    assert any(one.get("body") == "corpus" for one in world.log.lines)
    assert world.cat.index is not None
    assert any(one.startswith("corpus:handbook/") for one in world.cat.index.units)

    message = world.says(ANA, f"<@{world.slack.own_id()}> what do our documents say about slow waves?")
    results = [json.loads(one.text) for one in world.cat.store.thread(message.key).history if one.kind == "result"]
    described, near, grepped = results[0], results[1], results[2]
    assert described["sources"][0]["standing"] == "knowledge-base" and described["files_in_all"] == 2
    assert near["found"] and "slow waves" in near["found"][0]["text"].lower()
    assert near["found"][0]["standing"] == "knowledge-base"
    assert grepped["found"] == [{"source": "handbook/docs/slow-waves.md", "line": 1,
                                 "text": "How we handle slow waves after stroke: see SOP-14 for the state checks."}]


def test_a_person_gives_cat_something_to_come_back_to_and_the_clock_delivers_it() -> None:
    """A task is cat's own artifact: cat opens the issue, the blackboard
    labels it and leaves it alone, and closing it calls the task off. Only
    the ticker says the message, so it cannot be said twice."""
    from catcore.rules.view import TASK_LABEL

    world = World(calls("come_back_to", says="look at the peri-infarct result",
                        at="2026-12-08T18:00:00Z"),
                  "Kept. I will come back to it.", tasks=True)
    message = world.says(ANA, f"<@{world.slack.own_id()}> remind me to look at the peri-infarct result at noon")
    kept = json.loads(world.cat.store.thread(message.key).history[-2].text)
    number = kept["number"]
    assert kept["kept"] is True

    # Nothing on a task asks the blackboard for anything, so handling the
    # issue does nothing at all; the label comes from a coherency pass, as a
    # report's does.
    world.board.input(number)
    assert world.ledger.issue(number).labels == ()
    world.board._cohere(number)
    issue = world.ledger.issue(number)
    assert TASK_LABEL in issue.labels and issue.open
    assert "cat:account" not in issue.body, "a task's body is cat's, as a report's is"
    said = [one for one in issue.comments if one.author == OWN]
    assert said == [], "the blackboard says nothing on it"

    # Not yet due: the ticker says nothing.
    before = len(world.slack.posts)
    world.cat.ticks()
    assert len(world.slack.posts) == before, "not due, so nothing said"

    # Due: said once, in the thread it was asked in, and the issue closed.
    world.ledger.later(7 * 3600)
    world.cat.store.note("cycle-looked", "")
    world.cat.ticks()
    _, thread, text = world.slack.posts[-1]
    assert "look at the peri-infarct result" in text and thread == (message.thread or message.ts)
    assert not world.ledger.issue(number).open, "said, and closed with it"
    posted = len(world.slack.posts)

    # And not again, however often the clock looks.
    world.cat.store.note("cycle-looked", "")
    world.cat.ticks()
    assert len(world.slack.posts) == posted, "a task says its message once"
    assert any(one.get("body") == "task said" for one in world.log.lines)
