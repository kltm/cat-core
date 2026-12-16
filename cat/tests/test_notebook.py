"""cat's notebook, against a repository on this machine; and what Slack
gives of a file attached to a message."""
from __future__ import annotations

import json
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


# ----- Google Drive, as cat's own account ---------------------------------------------------


FOLDER = "0AFakeDriveId123456"


class Answer:
    def __init__(self, status: int, body: object = None, content: bytes = b"") -> None:
        self.status_code, self._body, self.content = status, body, content

    def json(self):
        return self._body


class Session:
    def __init__(self, answers: dict) -> None:
        self.answers, self.asked, self.sent = answers, [], []

    def get(self, url: str, params: dict, timeout: int):
        self.asked.append((url.rsplit("/files/", 1)[-1], dict(params)))
        if "q" in params:
            return self.answers.get(("files", params["q"]), Answer(200, {"files": []}))
        key = (url.rsplit("/files/", 1)[-1], params.get("mimeType") or params.get("alt") or "meta")
        return self.answers.get(key, Answer(404))

    def post(self, url: str, params: dict, data: bytes, headers: dict, timeout: int):
        self.sent.append((url, dict(params), data, dict(headers)))
        return self.answers.get(("upload", None), Answer(200, {
            "id": "W1", "name": "notes.md", "mimeType": "text/markdown",
            "modifiedTime": "2026-12-15T21:00:00.000Z", "webViewLink": "https://drive.google.com/file/d/W1/view"}))


def test_an_address_of_googles_names_a_file_or_none() -> None:
    from catcore.cat import drive

    one = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
    assert drive.file_id(f"https://docs.google.com/document/d/{one}/edit?tab=t.0") == one
    assert drive.file_id(f"https://drive.google.com/file/d/{one}/view") == one
    assert drive.file_id(f"https://drive.google.com/open?id={one}") == one
    for other in (f"https://example.org/document/d/{one}/edit", "https://docs.google.com/document/u/0/",
                  f"http://docs.google.com/document/d/{one}", ""):
        assert drive.file_id(other) is None


def test_a_google_doc_is_read_as_its_text_and_a_pdf_and_an_uploaded_file_as_it_is(tmp_path) -> None:
    from catcore.cat import drive

    key = tmp_path / "drive-key.json"
    key.write_text('{"client_email": "cat@example-project.iam.gserviceaccount.com", "private_key": "not one"}')
    meta = {"id": "D1", "name": "A brief", "mimeType": drive.DOCUMENT, "version": "7",
            "webViewLink": "https://docs.google.com/document/d/D1/edit"}
    session = Session({
        ("D1", "meta"): Answer(200, meta),
        ("D1/export", "text/markdown"): Answer(200, content=b"# A brief\n"),
        ("D1/export", "application/pdf"): Answer(200, content=b"%PDF-1.4 ..."),
        ("U1", "meta"): Answer(200, {"id": "U1", "name": "notes.md", "mimeType": "text/markdown", "version": "2",
                                     "size": "9"}),
        ("U1", "media"): Answer(200, content=b"Notes.\n"),
        ("S1", "meta"): Answer(200, {"id": "S1", "name": "A sheet", "mimeType": "application/vnd.google-apps.spreadsheet"}),
        ("B1", "meta"): Answer(200, {"id": "B1", "name": "big.pdf", "mimeType": "application/pdf", "size": "9000"}),
        ("E1", "meta"): Answer(500),
    })
    made = drive.GoogleDrive(key, session=session)
    assert made.account == "cat@example-project.iam.gserviceaccount.com"
    doc = made.read("D1", 1000)
    assert (doc.text, doc.content, doc.version, doc.name, doc.address) == (
        "# A brief\n", b"%PDF-1.4 ...", "7", "A brief", "https://docs.google.com/document/d/D1/edit")
    assert session.asked[0] == ("D1", {"fields": "id,name,mimeType,version,size,webViewLink", "supportsAllDrives": "true"})
    uploaded = made.read("U1", 1000)
    assert (uploaded.text, uploaded.content) == (None, b"Notes.\n")
    for file, most, reason in (("N1", 1000, "not-shared"), ("S1", 1000, "kind-not-taken"), ("B1", 1000, "too-large"),
                               ("D1", 5, "too-large"), ("E1", 1000, "not-reached")):
        with pytest.raises(drive.DriveFailed) as failed:
            made.read(file, most)
        assert failed.value.reason == reason, file
    # A file past the size is not fetched at all.
    assert ("B1", {"alt": "media", "supportsAllDrives": "true"}) not in session.asked


def test_drive_is_searched_and_a_folder_listed_as_the_reader_account_sees_them(tmp_path) -> None:
    """Both asked the response object for its files instead of its body, so
    every call raised an AttributeError. It shipped in `v1.0.0-rc1` because
    neither had a test, and was found the day a real shared drive appeared."""
    from catcore.cat import drive

    key = tmp_path / "drive-key.json"
    key.write_text('{"client_email": "cat@example-project.iam.gserviceaccount.com", "private_key": "not one"}')
    rows = {"files": [
        {"id": "F1", "name": "README.md", "mimeType": "text/markdown", "modifiedTime": "2026-12-15T20:08:59.701Z",
         "webViewLink": "https://drive.google.com/file/d/F1/view"},
        {"id": "F2", "name": "Brain_Lipids.csv", "mimeType": "text/csv", "modifiedTime": "2026-12-15T20:09:06.796Z"},
        "not a file",
    ]}
    session = Session({
        ("files", "'DRIVE1' in parents and trashed = false"): Answer(200, rows),
        ("files", "fullText contains 'torpor' and trashed = false"): Answer(200, rows),
        ("files", "fullText contains 'nothing here' and trashed = false"): Answer(200, {}),
        ("files", "fullText contains 'broken' and trashed = false"): Answer(500),
    })
    made = drive.GoogleDrive(key, session=session)

    # A shared drive's own id names its top level, which is how one address serves both.
    held = made.folder("DRIVE1")
    assert [one["name"] for one in held] == ["README.md", "Brain_Lipids.csv"], "the body's files, not the response"
    # `kind` cuts at the last dot, which names Google's own kinds ("document",
    # "spreadsheet") and leaves an ordinary media type whole.
    assert held[0] == {"id": "F1", "name": "README.md", "kind": "text/markdown", "changed": "2026-12-15",
                       "address": "https://drive.google.com/file/d/F1/view"}
    assert held[1]["address"] == "" and held[1]["kind"] == "text/csv"

    assert [one["id"] for one in made.search("torpor")] == ["F1", "F2"]
    assert made.search("torpor", most=1) == [held[0]], "most bounds what comes back"
    # A quotation mark in the words is escaped rather than closing the query.
    made.search("Eric's data")
    assert session.asked[-1][1]["q"] == "fullText contains 'Eric\\'s data' and trashed = false"
    # Nothing found is nothing, and an empty asking does not reach Drive at all.
    assert made.search("nothing here") == [] and made.search("   ") == []
    assert session.asked[-1][1]["q"] != ""
    with pytest.raises(drive.DriveFailed) as failed:
        made.search("broken")
    assert failed.value.reason == "not-reached"


def _drive(tmp_path, answers: dict):
    from catcore.cat import drive

    key = tmp_path / "drive-key.json"
    key.write_text('{"client_email": "cat@example-project.iam.gserviceaccount.com", "private_key": "not one"}')
    session = Session(answers)
    return drive.GoogleDrive(key, session=session), session


def test_a_file_cat_writes_to_drive_is_new_and_marked_as_its_own(tmp_path) -> None:
    """Writing is a channel and not a hazard, but it is a narrow one: one
    folder, a new file every time, and the mark that says cat wrote it."""
    from catcore.cat import drive

    made, session = _drive(tmp_path, {})
    wrote = made.write(FOLDER, "notes.md", b"# What we found\n", said="A summary for the group.")
    assert wrote == {"id": "W1", "name": "notes.md", "kind": "text/markdown", "changed": "2026-12-15",
                     "address": "https://drive.google.com/file/d/W1/view"}
    url, params, body, headers = session.sent[0]
    assert url == drive.UPLOAD and params["uploadType"] == "multipart" and params["supportsAllDrives"] == "true"
    assert headers["Content-Type"].startswith("multipart/related; boundary=cat")
    metadata = json.loads(body.split(b"\r\n\r\n", 1)[1].split(b"\r\n--", 1)[0])
    assert metadata["parents"] == [FOLDER] and metadata["name"] == "notes.md"
    assert metadata["description"] == f"{drive.CAT_GENERATED} A summary for the group."
    assert b"# What we found\n" in body
    # Nothing here changes or removes a file: only this one call writes at all.
    assert not hasattr(made, "update") and not hasattr(made, "trash")


def test_cat_will_not_write_outside_the_folder_or_past_what_a_file_may_hold(tmp_path) -> None:
    from catcore.cat import drive

    made, _ = _drive(tmp_path, {})
    for folder, name, content, reason in (
            ("", "notes.md", b"x", "not-a-folder"),
            ("../elsewhere", "notes.md", b"x", "not-a-folder"),
            (FOLDER, "../../etc/passwd", b"x", "not-a-name"),
            (FOLDER, "a/b.md", b"x", "not-a-name"),
            (FOLDER, "", b"x", "not-a-name"),
            (FOLDER, "big.md", b"x" * (drive.MAX_WRITE_BYTES + 1), "too-large")):
        with pytest.raises(drive.DriveFailed) as failed:
            made.write(folder, name, content)
        assert failed.value.reason == reason, (folder, name)
    refused, _ = _drive(tmp_path, {("upload", None): Answer(403)})
    with pytest.raises(drive.DriveFailed) as failed:
        refused.write(FOLDER, "notes.md", b"x")
    assert failed.value.reason == "cannot-write-there"


def test_cat_does_not_read_its_own_writing_back_as_a_source(tmp_path) -> None:
    """Without the mark cat writes a summary to Drive, searches Drive later,
    finds its own summary, and cites itself. Worse here than in the system
    before this one, because a group's drive holds the group's own data and
    cat's notes would sit among it."""
    from catcore.cat import drive

    rows = {"files": [
        {"id": "F1", "name": "Brain_Lipids.csv", "mimeType": "text/csv", "modifiedTime": "2026-12-15T20:09:06.796Z"},
        {"id": "W1", "name": "notes.md", "mimeType": "text/markdown", "modifiedTime": "2026-12-15T21:00:00.000Z",
         "description": f"{drive.CAT_GENERATED} A summary for the group."},
        {"id": "P1", "name": "adopted.md", "mimeType": "text/markdown", "modifiedTime": "2026-12-15T22:00:00.000Z",
         "description": "A person took the mark out, so it is theirs now."},
    ]}
    made, session = _drive(tmp_path, {
        ("files", "'DRIVE1' in parents and trashed = false"): Answer(200, rows),
        ("files", "fullText contains 'summary' and trashed = false"): Answer(200, rows),
    })
    assert [one["id"] for one in made.folder("DRIVE1")] == ["F1", "P1"]
    assert [one["id"] for one in made.folder("DRIVE1", own=True)] == ["W1"]
    assert [one["id"] for one in made.search("summary")] == ["F1", "P1"]
    assert [one["id"] for one in made.search("summary", own=True)] == ["W1"]
    # The mark is read from a description, so the field has to be asked for.
    assert "description" in session.asked[0][1]["fields"]
