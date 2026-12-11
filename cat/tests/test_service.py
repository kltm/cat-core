"""cat's service: what it takes in, from whom, and what it refuses."""
from __future__ import annotations

import hashlib
import hmac
import json
import time

from catcore.blackboard import signature
from catcore.blackboard.documents import Document
from catcore.cat import Cat
from catcore.cat.arrivals import is_slacks, message_of
from catcore.cat.service import HEALTH, SLACK, WEBHOOK, create_app
from catcore.cat.slack import Memory
from catcore.cat.store import Store
from catcore.model import Scripted
from fastapi.testclient import TestClient

GITHUB, SIGNING = b"a webhook secret", b"a signing secret"
LEDGER = "example-org/ledger"
CAT_ID = "UCAT00001"


class NoLedger:
    """A client that reads nothing: these tests are of arrivals."""

    def list_events(self, since):
        return []

    def event_of(self, payload):
        return None


def service(steps=(), **more):
    slack = Memory(own=CAT_ID, names={"U0000000ANA": "Ana Lopez"})
    cat = Cat(NoLedger(), slack, Scripted(steps=list(steps)), Store(), account="example-cat[bot]", ledger=LEDGER,
              classes=("Researcher",))
    app = create_app(cat_factory=lambda: cat, webhook_secret=GITHUB, signing_secret=SIGNING, ledger=LEDGER,
                     release="v0.0.0", **more)
    return cat, slack, app


def slack_post(client: TestClient, payload: dict, *, secret: bytes = SIGNING, at: float | None = None):
    body = json.dumps(payload).encode()
    stamp = str(int(at if at is not None else time.time()))
    signed = "v0=" + hmac.new(secret, b"v0:" + stamp.encode() + b":" + body, hashlib.sha256).hexdigest()
    return client.post(SLACK, content=body, headers={"X-Slack-Request-Timestamp": stamp, "X-Slack-Signature": signed,
                                                     "Content-Type": "application/json"})


def settled(client: TestClient, wanted, seconds: float = 5.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if wanted(client.get(HEALTH).json()):
            return True
        time.sleep(0.05)
    return False


def mention(text: str, ts: str = "1765300001.000100", **more) -> dict:
    return {"type": "event_callback", "event": {"type": "app_mention", "channel": "C0000000001", "user": "U0000000ANA",
                                                "text": text, "ts": ts, **more}}


def test_slacks_signature_is_checked_with_its_time() -> None:
    body, now = b'{"type":"event_callback"}', 1765300000.0
    signed = "v0=" + hmac.new(SIGNING, b"v0:1765300000:" + body, hashlib.sha256).hexdigest()
    assert is_slacks(SIGNING, body, "1765300000", signed, now)
    assert not is_slacks(SIGNING, body + b" ", "1765300000", signed, now)
    assert not is_slacks(b"another secret", body, "1765300000", signed, now)
    # The same request sent again six minutes later is refused.
    assert not is_slacks(SIGNING, body, "1765300000", signed, now + 360)
    assert not is_slacks(SIGNING, body, None, signed, now) and not is_slacks(SIGNING, body, "1765300000", None, now)
    assert not is_slacks(b"", body, "1765300000", signed, now)


def test_an_event_from_slack_is_a_message_or_is_left_alone_with_a_reason() -> None:
    base = {"type": "message", "channel": "C0000000001", "user": "U0000000ANA", "text": "hello", "ts": "2.0"}
    assert message_of(base, CAT_ID)[0].root == "2.0"
    reply = message_of({**base, "thread_ts": "1.0", "channel_type": "channel"}, CAT_ID)[0]
    assert (reply.thread, reply.direct) == ("1.0", False)
    assert message_of({**base, "channel_type": "im"}, CAT_ID)[0].direct
    assert message_of({**base, "subtype": "file_share"}, CAT_ID)[0] is not None
    # cat's own post, another program's, and a change to a message start nothing and are not logged.
    assert message_of({**base, "user": CAT_ID}, CAT_ID) == (None, "")
    assert message_of({**base, "bot_id": "B1"}, CAT_ID) == (None, "")
    assert message_of({**base, "subtype": "message_changed"}, CAT_ID) == (None, "")
    assert message_of({**base, "subtype": "channel_join"}, CAT_ID) == (None, "subtype channel_join")
    assert message_of({"type": "reaction_added"}, CAT_ID) == (None, "not a message")


def test_a_message_from_slack_goes_through_the_queue_to_a_post() -> None:
    _, slack, app = service(["Here."])
    with TestClient(app) as client:
        assert settled(client, lambda health: health["ready"])
        assert slack_post(client, mention(f"<@{CAT_ID}> are you there?")).status_code == 202
        # Slack sends a mention in a channel twice, and may send either again.
        assert slack_post(client, {"type": "event_callback", "event": {
            "type": "message", "channel": "C0000000001", "user": "U0000000ANA", "channel_type": "channel",
            "text": f"<@{CAT_ID}> are you there?", "ts": "1765300001.000100"}}).status_code == 202
        assert settled(client, lambda health: health["handled"] >= 1 and health["waiting"] == 0)
        health = client.get(HEALTH).json()
    assert slack.posts == [("C0000000001", "1765300001.000100", "Here.")]
    assert (health["ok"], health["release"], health["received"], health["handled"]) == (True, "v0.0.0", 2, 1)


def test_health_names_the_documents_cat_holds_and_the_commit_of_each() -> None:
    cat, _, app = service()
    with TestClient(app) as client:
        assert settled(client, lambda health: health["ready"])
        assert client.get(HEALTH).json()["documents"] == {}
        cat.reads({"LAB": Document(name="LAB", text="Who the group is.", version="0a1b2c3d4e5f"),
                   "INTENT": Document(name="INTENT", text="What it weighs.", version="0a1b2c3d4e5f")})
        health = client.get(HEALTH).json()
    assert health["documents"] == {"LAB": "0a1b2c3d4e5f", "INTENT": "0a1b2c3d4e5f"}
    assert "Who the group is." not in json.dumps(health)


def test_health_says_where_the_installations_repositories_are() -> None:
    from catcore.cat.cli import _places

    _, _, app = service(places=_places("example-org", "ledger"))
    with TestClient(app) as client:
        assert settled(client, lambda health: health["ready"])
        places = client.get(HEALTH).json()["places"]
    assert places == {"ledger": "https://github.com/example-org/ledger/issues",
                      "lab_and_intent": "https://github.com/example-org/lab-intent",
                      "runner_classes": "https://github.com/example-org/runner-templates",
                      "installation": "https://github.com/example-org/cat-operations"}


def test_what_is_not_signed_is_refused_and_slacks_question_is_answered() -> None:
    cat, slack, app = service()
    with TestClient(app) as client:
        assert settled(client, lambda health: health["ready"])
        assert slack_post(client, mention("hello"), secret=b"not the secret").status_code == 401
        assert slack_post(client, mention("hello"), at=time.time() - 3600).status_code == 401
        asked = slack_post(client, {"type": "url_verification", "challenge": "a-challenge"})
        assert (asked.status_code, asked.text) == (200, "a-challenge")
        # The question is answered only when Slack asked it.
        assert slack_post(client, {"type": "url_verification", "challenge": "x"}, secret=b"no").status_code == 401
        body = json.dumps({"action": "created"}).encode()
        assert client.post(WEBHOOK, content=body, headers={"X-Hub-Signature-256": "sha256=0"}).status_code == 401
        signed = signature.expected(GITHUB, body)
        assert client.post(WEBHOOK, content=body, headers={"X-Hub-Signature-256": signed,
                                                           "X-GitHub-Event": "issue_comment"}).status_code == 202
        assert client.get(HEALTH).json()["refused"] == 4
    assert slack.posts == [] and cat.store.waiting() == 0


def test_until_cat_can_start_what_arrives_is_refused_so_that_it_is_sent_again() -> None:
    def never() -> Cat:
        raise ConnectionError("the ledger cannot be reached")

    app = create_app(cat_factory=never, webhook_secret=GITHUB, signing_secret=SIGNING, ledger=LEDGER)
    with TestClient(app) as client:
        assert settled(client, lambda health: health["start_error"] == "ConnectionError")
        assert slack_post(client, mention("hello")).status_code == 503
        # Slack's question about the address is still answered: it needs no cat.
        assert slack_post(client, {"type": "url_verification", "challenge": "c"}).text == "c"
        assert client.get(HEALTH).json()["ok"] is False


def test_slacks_own_api_is_asked_four_things() -> None:
    from catcore.cat.web import WebSlack

    class Recorded:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict]] = []

        def auth_test(self):
            self.calls.append(("auth.test", {}))
            return {"user_id": CAT_ID}

        def chat_postMessage(self, **sent):
            self.calls.append(("chat.postMessage", sent))
            return {"ts": "1765300009.000900"}

        def chat_getPermalink(self, **sent):
            self.calls.append(("chat.getPermalink", sent))
            return {"permalink": "https://example.slack.com/archives/C0000000001/p1765300001000100"}

        def users_info(self, **sent):
            self.calls.append(("users.info", sent))
            return {"user": {"name": "ana", "real_name": "Ana Lopez"}}

    recorded = Recorded()
    slack = WebSlack("not-a-token", client=recorded)
    assert (slack.own_id(), slack.own_id()) == (CAT_ID, CAT_ID)
    assert slack.post("C0000000001", "1765300001.000100", "Here.") == "1765300009.000900"
    assert slack.post("D0000000001", None, "Here.") == "1765300009.000900"
    assert slack.link("C0000000001", "1765300001.000100").endswith("p1765300001000100")
    assert slack.name("U0000000ANA") == "Ana Lopez"
    assert [name for name, _ in recorded.calls] == ["auth.test", "chat.postMessage", "chat.postMessage",
                                                    "chat.getPermalink", "users.info"]
    assert recorded.calls[1][1]["thread_ts"] == "1765300001.000100" and recorded.calls[2][1]["thread_ts"] is None


def test_a_class_that_wraps_an_outside_service_is_offered_only_where_the_service_is_set_up() -> None:
    from types import SimpleNamespace

    from catcore.cat import cli

    found = {"Researcher": SimpleNamespace(description="From sources.", service=None),
             "OpenScientist": SimpleNamespace(description="A report.", service="openscientist")}
    cat = SimpleNamespace(client=SimpleNamespace(classes=lambda organization: found))
    assert cli._classes(cat, "example-org") == {"Researcher": "From sources."}
    assert cli._classes(cat, "example-org", frozenset({"another"})) == {"Researcher": "From sources."}
    assert cli._classes(cat, "example-org", frozenset({"openscientist"})) == {
        "Researcher": "From sources.", "OpenScientist": "A report."}


def test_health_says_what_the_keeper_of_the_spending_says(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """A person should see a stop from health, without reading the file."""
    from datetime import timedelta

    from catcore.contracts import CONTRACT_VERSION, dump, model

    cat, _, app = service()
    with TestClient(app) as client:
        assert settled(client, lambda health: health["ready"])
        # An installation that names no keeper is not watched, and says so by saying nothing.
        assert client.get(HEALTH).json()["spending"] is None
        at = tmp_path / "spending.yaml"
        cat.spending_path = str(at)
        at.write_text(dump(model.Spending(
            kind="Spending", contract_version=CONTRACT_VERSION, state="stopped",
            good_until=cat.now() + timedelta(seconds=600),
            reason="The month's budget is spent.", keeper="a-test")))
        stopped = client.get(HEALTH).json()["spending"]
        at.write_text(dump(model.Spending(
            kind="Spending", contract_version=CONTRACT_VERSION, state="ok",
            good_until=cat.now() + timedelta(seconds=600), keeper="a-test")))
        allowed = client.get(HEALTH).json()["spending"]
        at.unlink()
        gone = client.get(HEALTH).json()["spending"]
    assert stopped == {"may_start": False, "check": "spending.stopped",
                       "said": "The month's budget is spent.", "keeper": "a-test"}
    assert allowed == {"may_start": True, "check": "ok", "keeper": "a-test"}
    # A keeper that has stopped saying anything stops cat, and health says so.
    assert gone == {"may_start": False, "check": "spending.not-said"}
