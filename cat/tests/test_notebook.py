"""cat's notebook, against a repository on this machine; and what Slack
gives of a file attached to a message."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from catcore.cat import web
from catcore.cat.arrivals import message_of
from catcore.cat.notebook import AppNotebook, Notebook, NotebookFailed

ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "PATH": "/usr/bin:/bin", "HOME": "/nonexistent"}


def git(*arguments: str, cwd: Path) -> str:
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *arguments], cwd=cwd,
                          env=ENV, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    """A repository as GitHub makes one: bare, with a first commit."""
    bare = tmp_path / "cat-notebook.git"
    git("init", "--quiet", "--bare", "--initial-branch=main", str(bare), cwd=tmp_path)
    seed = tmp_path / "seed"
    git("clone", "--quiet", str(bare), str(seed), cwd=tmp_path)
    (seed / "README.md").write_text("cat's notebook\n")
    git("add", "README.md", cwd=seed)
    git("commit", "--quiet", "-m", "first", cwd=seed)
    git("push", "--quiet", "origin", "HEAD:main", cwd=seed)
    return bare


def notebook(tmp_path: Path, remote: Path, name: str = "cat") -> Notebook:
    return Notebook("example-org", tmp_path / "no-key", tmp_path / name, remote=str(remote))


def test_a_commit_is_pushed_and_named_by_its_id(tmp_path: Path, remote: Path) -> None:
    made = notebook(tmp_path, remote)
    assert made.repository == "example-org/cat-notebook"
    commit = made.commit({"given/C1-1/brief.md": b"A brief.\n", "given/C1-1/data.bin": bytes(range(256))}, "Given")
    assert commit == git("rev-parse", "main", cwd=remote) and len(commit) == 40
    assert git("show", f"{commit}:given/C1-1/brief.md", cwd=remote) == "A brief."
    assert git("log", "-1", "--format=%an %s", commit, cwd=remote) == "cat Given"
    # A second commit goes on top of the first, from the same clone.
    second = made.commit({"given/C1-2/notes.md": b"Notes.\n"}, "Given again")
    assert git("rev-parse", f"{second}^", cwd=remote) == commit
    # The same files again change nothing, and the commit that holds them is named.
    assert made.commit({"given/C1-2/notes.md": b"Notes.\n"}, "Given once more") == second


def test_a_commit_that_arrived_meanwhile_is_built_on(tmp_path: Path, remote: Path) -> None:
    made = notebook(tmp_path, remote)
    first = made.commit({"a.md": b"A.\n"}, "A")
    other = notebook(tmp_path, remote, "another")
    theirs = other.commit({"b.md": b"B.\n"}, "B")
    mine = made.commit({"c.md": b"C.\n"}, "C")
    assert git("rev-parse", f"{mine}^", cwd=remote) == theirs and git("rev-parse", f"{theirs}^", cwd=remote) == first
    assert git("show", f"{mine}:b.md", cwd=remote) == "B."


def test_a_path_outside_the_notebook_is_refused_and_a_failure_names_its_step(tmp_path: Path, remote: Path) -> None:
    made = notebook(tmp_path, remote)
    for path in ("../escape.md", "/etc/passwd", ".git/config", "given/../../escape.md"):
        with pytest.raises(NotebookFailed) as failed:
            made.commit({path: b"x"}, "no")
        assert failed.value.step == "path"
    gone = Notebook("example-org", tmp_path / "no-key", tmp_path / "gone", remote=str(tmp_path / "no-such.git"))
    with pytest.raises(NotebookFailed) as failed:
        gone.commit({"a.md": b"A.\n"}, "A")
    assert failed.value.step == "clone" and "no-such" not in str(failed.value)


def test_githubs_host_keys_are_written_before_anything_is_fetched_over_ssh(tmp_path: Path) -> None:
    asked = []
    made = Notebook("example-org", tmp_path / "key", tmp_path / "cat",
                    host_keys=lambda: asked.append(1) or ["ssh-ed25519 AAAAexample"])
    env = made._env()
    assert f"-i {tmp_path / 'key'}" in env["GIT_SSH_COMMAND"] and "StrictHostKeyChecking=yes" in env["GIT_SSH_COMMAND"]
    assert "-F /dev/null" in env["GIT_SSH_COMMAND"] and "IdentitiesOnly=yes" in env["GIT_SSH_COMMAND"]
    with pytest.raises(NotebookFailed):  # nothing answers at that address from a test
        made._git = lambda step, *arguments, cwd=None: (_ for _ in ()).throw(NotebookFailed(step))  # type: ignore[method-assign]
        made.commit({"a.md": b"A.\n"}, "A")
    assert asked == [1] and (tmp_path / "cat" / "known_hosts").read_text() == "github.com ssh-ed25519 AAAAexample\n"
    # No keys, no notebook.
    none = Notebook("example-org", tmp_path / "key", tmp_path / "none", host_keys=list)
    with pytest.raises(NotebookFailed) as failed:
        none.commit({"a.md": b"A.\n"}, "A")
    assert failed.value.step == "host-keys"


# ----- what Slack gives ---------------------------------------------------------------------


def test_an_event_with_files_names_them() -> None:
    event = {"type": "message", "subtype": "file_share", "channel": "C1", "ts": "1.2", "user": "U1", "text": "see",
             "files": [{"id": "F1", "name": "brief.md", "mimetype": "text/markdown", "size": 9}, {"id": "F2"}]}
    message, why = message_of(event, "UCAT")
    assert why == "" and message.files == ("brief.md",)
    assert message_of({**event, "files": None}, "UCAT")[0].files == ()


class FakeClient:
    def __init__(self, info: dict) -> None:
        self.info, self.asked = info, []

    def conversations_replies(self, **asked):
        self.asked.append(asked)
        return {"messages": [{"ts": "1.1", "files": [{"id": "F0", "name": "other.md"}]},
                             {"ts": "1.2", "files": [{"id": "F1", "name": "brief.md", "size": 9}]}]}

    def files_info(self, file: str):
        if file != "F1":
            raise RuntimeError("missing_scope")
        return {"file": self.info}


class Reply:
    def __init__(self, content: bytes, kind: str) -> None:
        self._content, self.headers = content, {"Content-Type": kind}

    def read(self, most: int) -> bytes:
        return self._content[:most]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_slack_lists_a_messages_files_and_gives_one_with_cats_token(monkeypatch) -> None:
    info = {"url_private_download": "https://files.slack.com/files-pri/T1-F1/download/brief.md", "size": 9,
            "mimetype": "text/markdown"}
    client = FakeClient(info)
    slack = web.WebSlack("xoxb-not-a-token", client=client)
    assert [(one.id, one.name) for one in slack.files("C1", "1.2", "1.0")] == [("F1", "brief.md")]
    assert client.asked[0]["ts"] == "1.0" and client.asked[0]["latest"] == "1.2"
    sent = []

    def opened(request, timeout):
        sent.append((request.full_url, request.get_header("Authorization")))
        return Reply(b"A brief.\n", "text/markdown")

    monkeypatch.setattr(web, "urlopen", opened)
    assert slack.download("F1", 100) == b"A brief.\n"
    assert sent == [(info["url_private_download"], "Bearer xoxb-not-a-token")]
    # Larger than cat takes; Slack's sign-in page in place of the file; an address that is not Slack's; a refusal.
    assert slack.download("F1", 5) is None
    monkeypatch.setattr(web, "urlopen", lambda request, timeout: Reply(b"<html>Sign in</html>", "text/html"))
    assert slack.download("F1", 100) is None
    # cat's token goes to Slack's own file host and nowhere else, whatever address the answer names.
    monkeypatch.setattr(web, "urlopen", opened)
    info["url_private_download"] = "https://example.org/brief.md"
    info["url_private"] = ""
    assert slack.download("F1", 100) is None and len(sent) == 1
    assert slack.download("F9", 100) is None


# ----- written as an App, where an organization allows no key for one repository ----------


class Store:
    """As much of the ledger's adapter as the notebook asks of it."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.commits: list[tuple[str, dict, str]] = []
        self.fail = False

    def read(self, repository: str, path: str, ref: str | None = None) -> bytes | None:
        return self.files.get(path)

    def head(self, repository: str) -> str:
        return f"{len(self.commits):040d}"

    def commit(self, repository: str, files: dict, message: str) -> str:
        if self.fail:
            raise ConnectionError("no network")
        self.files.update(files)
        self.commits.append((repository, dict(files), message))
        return self.head(repository)


def test_the_notebook_written_as_an_app_commits_once_and_names_its_failures_by_step() -> None:
    store = Store()
    made = AppNotebook("example-org", "123", "not a key", ledger=store)
    assert made.repository == "example-org/cat-notebook"
    first = made.commit({"given/C1-1/brief.md": b"A brief.\n"}, "Given")
    assert store.commits == [("example-org/cat-notebook", {"given/C1-1/brief.md": b"A brief.\n"}, "Given")]
    # The same file again makes no commit, and the commit that holds it is named.
    assert made.commit({"given/C1-1/brief.md": b"A brief.\n"}, "Given again") == first and len(store.commits) == 1
    with pytest.raises(NotebookFailed) as failed:
        made.commit({"../escape.md": b"x"}, "no")
    assert failed.value.step == "path"
    store.fail = True
    with pytest.raises(NotebookFailed) as failed:
        made.commit({"given/C1-2/notes.md": b"Notes.\n"}, "Given")
    assert failed.value.step == "commit"
    # An App that cannot be reached at all: said, and nothing raised but that.
    with pytest.raises(NotebookFailed) as failed:
        AppNotebook("example-org", "123", "not a key").commit({"a.md": b"A.\n"}, "A")
    assert failed.value.step == "app"


def test_cat_is_given_the_notebook_its_installation_has(tmp_path) -> None:
    from types import SimpleNamespace

    from catcore.cat.cli import _notebook

    neither = SimpleNamespace(notebook_app=None, notebook_key=None, state=tmp_path / "cat.db")
    assert _notebook(neither, "example-org") is None
    with_key = SimpleNamespace(notebook_app=None, notebook_key=tmp_path / "notebook-key", state=tmp_path / "cat.db")
    assert isinstance(_notebook(with_key, "example-org"), Notebook)
    with_app = SimpleNamespace(notebook_app=("123", "a key"), notebook_key=tmp_path / "notebook-key",
                               state=tmp_path / "cat.db")
    assert isinstance(_notebook(with_app, "example-org"), AppNotebook)
