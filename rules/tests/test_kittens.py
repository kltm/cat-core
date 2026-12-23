"""cat's own kittens: light agents in cat's process, each given one thing to
look up or read, which cat starts and is not held by.

cat is the live mind that holds the bigger picture, and a kitten holds one
task and is kept clear of the rest (kltm, 2026-12-21). The way cat starts,
checks, and stops one is DeepAgents' asynchronous-subagent middleware,
speaking the Agent Protocol to a server that is cat's own.
"""
from __future__ import annotations

import json
import threading

import pytest
from catcore.cat import kittens as kittens_of
from catcore.cat.cat import Cat
from catcore.cat.store import Store
from catcore.model import Call, ModelError, Scripted, Step
from fastapi import FastAPI
from fastapi.testclient import TestClient

from .test_with_cat import ANA, CAT, LEDGER, World, calls


class Direct:
    """The framework's client, reaching the kittens in this process: what it
    would ask of the server's addresses, asked of the server itself."""

    def __init__(self, kittens: kittens_of.Kittens) -> None:
        self.threads, self.runs = self, self
        self._kittens = kittens

    def create(self, thread_id: str | None = None, assistant_id: str | None = None, input: dict | None = None,
               multitask_strategy: str | None = None, **_: object) -> dict:
        if thread_id is None:
            return self._kittens.create_thread()
        task = next(one["content"] for one in (input or {})["messages"] if one["role"] == "user")
        return self._kittens.create_run(thread_id, assistant_id or "", task,
                                        interrupt=multitask_strategy == "interrupt") or {}

    def get(self, thread_id: str, run_id: str | None = None, **_: object) -> dict:
        if run_id is None:
            return self._kittens.get_thread(thread_id) or {}
        return self._kittens.get_run(thread_id, run_id) or {}

    def cancel(self, thread_id: str, run_id: str, **_: object) -> dict:
        return self._kittens.cancel(thread_id, run_id) or {}


def with_kittens(*steps: object, kitten: Scripted, monkeypatch: pytest.MonkeyPatch) -> World:
    """A world whose cat keeps kittens, each driven by a model of its own so
    that cat's steps and a kitten's are told apart."""
    world = World(*steps)
    world.cat = Cat(world.client, world.slack, world.model, Store(), account=CAT, ledger=LEDGER,
                    classes=("Researcher",), group="Example Lab", answered=world.answered, now=world.ledger.now,
                    log=world.log, kittens_at="http://127.0.0.1:1/kittens")
    assert world.cat.kittens is not None
    world.cat.kittens.model = kitten
    monkeypatch.setattr("deepagents.middleware.async_subagents.get_sync_client",
                        lambda **_: Direct(world.cat.kittens))
    return world


def test_cat_hands_a_lookup_to_a_kitten_and_is_not_held_by_it(monkeypatch: pytest.MonkeyPatch) -> None:
    # The kitten is held until what cat said first has been looked at. A kitten
    # that came back while `says` was still working its queue was answered
    # there, with no step scripted for it, and the test failed one time in six.
    go = threading.Event()

    def held(_said: object, _tools: object) -> object:
        go.wait(20)
        return calls("search_ledger", query="potassium channels")

    kitten = Scripted(steps=[
        held,
        "Nothing on the ledger names potassium channels. I searched for 'potassium channels'."])
    world = with_kittens(
        calls("start_async_task", description="Search the ledger for anything on potassium channels and say what is there.",
              subagent_type="lookup"),
        "Looking through the ledger for that now.",
        kitten=kitten, monkeypatch=monkeypatch)
    message = world.says(ANA, f"<@{world.slack.own_id()}> do we have anything on potassium channels?")
    # cat said it was looking and ended its turn: two steps, and the kitten's work is not among them.
    assert world.slack.posts[-1][2] == "Looking through the ledger for that now."
    assert len(world.model.stepped) == 2
    offered = world.model.stepped[0][2]
    assert "start_async_task" in offered and "check_async_task" in offered and "file_request" in offered
    assert "Lookups, which do not hold you" in world.model.stepped[0][0]

    # The kitten works by itself, with tools that only read.
    go.set()
    world.cat.kittens.join()
    system, _, given = kitten.stepped[0]
    assert "You are a kitten of cat" in system and "Example Lab" in system
    assert "search_ledger" in given and not {"file_request", "go_ahead", "comment", "set_mode"} & set(given)
    assert kitten.stepped[0][1][0].text.startswith("Search the ledger for anything on potassium channels")

    # Its answer comes back to the thread that asked, and cat answers from it there.
    world.model.steps += ["We have nothing on potassium channels yet: the ledger has no record that names them."]
    while world.cat.works():
        pass
    assert world.slack.posts[-1][:2] == world.slack.posts[-2][:2], "in the same thread"
    assert world.slack.posts[-1][2].startswith("We have nothing on potassium channels yet")
    came = [one for one in world.cat.store.thread(message.key).history if one.kind == "kitten"]
    assert len(came) == 1 and "Nothing on the ledger names potassium channels" in json.loads(came[0].text)["what_it_found"]
    # cat was given it as a lookup's return, and as data.
    said = world.model.stepped[-1][1]
    assert "A lookup you started has come back, as data" in said[-1].text
    # The task is kept with the thread, so a later turn there can ask after it.
    kept = json.loads(world.cat.store.fact(f"kittens:{message.key}") or "{}")
    assert len(kept["async_tasks"]) == 1


def test_a_kitten_that_fails_says_so_and_cat_goes_on(monkeypatch: pytest.MonkeyPatch) -> None:
    go = threading.Event()   # held until cat's turn is over, as in the test above

    def held(_said: object, _tools: object) -> object:
        go.wait(20)
        return ModelError("rate-limit")

    kitten = Scripted(steps=[held])
    world = with_kittens(
        calls("start_async_task", description="Read request 1 and say what it asks.", subagent_type="lookup"),
        "Reading it now.", kitten=kitten, monkeypatch=monkeypatch)
    message = world.says(ANA, f"<@{world.slack.own_id()}> what does request 1 ask?")
    go.set()
    world.cat.kittens.join()
    world.model.steps += ["The lookup did not finish, so I have not read it yet."]
    while world.cat.works():
        pass
    came = next(one for one in world.cat.store.thread(message.key).history if one.kind == "kitten")
    assert json.loads(came.text)["it_did_not_finish"] == "the model did not answer (rate-limit)"
    assert world.slack.posts[-1][2].startswith("The lookup did not finish")


def test_the_server_of_kittens_speaks_the_protocol_the_framework_asks_in() -> None:
    """The addresses DeepAgents' middleware calls, through the framework's
    own client, against the server as cat's service mounts it."""
    from langgraph_sdk import get_sync_client

    world = World()
    done: list[tuple[str, str, str]] = []
    finished = threading.Event()

    def back(task: str, status: str, answer: str) -> None:
        done.append((task, status, answer))
        finished.set()

    kittens = kittens_of.Kittens(model=Scripted(steps=["Request 1 asks which pathways crotamine acts on."]),
                                 context=world.cat._kitten_context, group="Example Lab", done=back)
    app = FastAPI()
    kittens_of.routes(app, "/kittens", lambda: kittens)
    http = TestClient(app)
    assert http.get("/kittens/ok").json() == {"ok": True}
    # Nothing but cat is let in.
    assert http.post("/kittens/threads").status_code == 401
    assert http.post("/kittens/threads", headers={kittens_of.HEADER: "not-the-secret"}).status_code == 401

    client = get_sync_client(url="http://testserver/kittens", headers={kittens_of.HEADER: kittens.secret})
    # The framework's own client, over this application and no network.
    client.http.client = TestClient(app, base_url="http://testserver/kittens",
                                    headers={kittens_of.HEADER: kittens.secret})
    thread = client.threads.create()
    run = client.runs.create(thread_id=thread["thread_id"], assistant_id="lookup",
                             input={"messages": [{"role": "user", "content": "Read request 1 and say what it asks."}]})
    assert run["status"] in ("pending", "running", "success")
    assert finished.wait(20)
    assert client.runs.get(thread_id=thread["thread_id"], run_id=run["run_id"])["status"] == "success"
    said = client.threads.get(thread_id=thread["thread_id"])["values"]["messages"]
    assert said[-1] == {"role": "assistant", "content": "Request 1 asks which pathways crotamine acts on."}
    assert done == [(thread["thread_id"], "success", "Request 1 asks which pathways crotamine acts on.")]
    # A run given up is not kept, and one that is not there is not found.
    client.runs.cancel(thread_id=thread["thread_id"], run_id=run["run_id"])
    assert client.runs.get(thread_id=thread["thread_id"], run_id=run["run_id"])["status"] == "success", "it had ended"
    assert http.get(f"/kittens/threads/{thread['thread_id']}/runs/no-such-run",
                    headers={kittens_of.HEADER: kittens.secret}).status_code == 404


def test_a_kitten_is_given_only_what_reads() -> None:
    from catcore.cat import tools

    world = World(search=object())
    reading = {tool.name for tool in tools.offered(world.cat._kitten_context()) if tool.name in kittens_of.LOOKS}
    assert "search_ledger" in reading and "read_request" in reading
    writes = {"file_request", "go_ahead", "comment", "set_mode", "call_meeting", "clear_meeting", "assess",
              "record_answer", "record_known", "mark", "stop", "retry", "file_to_drive", "leave_thread"}
    assert not writes & kittens_of.LOOKS
    assert kittens_of.LOOKS <= set(tools.TOOLS), "each is a tool cat has"
    assert Call(id="c", name="x", arguments={}) and Step()


def test_a_kitten_lost_when_the_service_restarts_is_told_to_the_thread_that_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    """An install restarts cat's service, and a kitten that is out is gone
    with it. Its answer is the only thing that brings cat back to the
    thread, so without this the person who asked was left with a line
    saying cat was looking, and nothing after it."""
    hold = threading.Event()

    def never(said, tools):  # the kitten is still at its first step when the service stops
        hold.wait(20)
        return "too late"

    world = with_kittens(
        calls("start_async_task", description="Search the ledger for potassium channels.", subagent_type="lookup"),
        "Looking through the ledger for that now.", kitten=Scripted(steps=[never]), monkeypatch=monkeypatch)
    message = world.says(ANA, f"<@{world.slack.own_id()}> do we have anything on potassium channels?")
    out = {name: what for name, what in world.cat.store.facts("kitten-out:").items() if what}
    assert len(out) == 1 and "potassium channels" in next(iter(out.values()))

    # The service stops and starts: another cat on the same store, and no kitten.
    again = Cat(world.client, world.slack, world.model, world.cat.store, account=CAT, ledger=LEDGER,
                classes=("Researcher",), group="Example Lab", answered=world.answered, now=world.ledger.now,
                log=world.log, kittens_at="http://127.0.0.1:1/kittens")
    monkeypatch.setattr("deepagents.middleware.async_subagents.get_sync_client", lambda **_: Direct(again.kittens))
    world.model.steps += ["The lookup was lost when I was restarted, so I have not looked yet. I will look again."]
    assert again.starts(world.ledger.now()) >= 1
    while again.works():
        pass
    came = next(one for one in again.store.thread(message.key).history if one.kind == "kitten")
    assert "lost with it" in json.loads(came.text)["it_did_not_finish"]
    assert world.slack.posts[-1][2].startswith("The lookup was lost when I was restarted")
    # Said once: the next start finds nothing out.
    assert not [what for what in again.store.facts("kitten-out:").values() if what]
    assert again._kittens_lost() == 0
    hold.set()
