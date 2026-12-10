"""cat's notebook: the one repository cat itself writes.

cat's App reads the organization's repositories and writes none of them.
What cat must hand over as a file (a document a person attached in Slack,
which is in no repository) it commits here, and names by repository,
commit, path, and checksum; the blackboard reads it there like any file.

The notebook is written with a key that can write this one repository and
nothing else (a deploy key), by git over ssh. cat never reads the key: ssh
is given its path. GitHub's own host keys are taken from GitHub's API over
TLS, so that the host cat pushes to is known to be GitHub's.
"""
from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from urllib.request import Request, urlopen

#: The repository's name in the organization.
REPOSITORY = "cat-notebook"
META = "https://api.github.com/meta"


class NotebookFailed(Exception):
    """The notebook could not be written. `step` names where, never why in
    the words of a program that may have printed a path or a key."""

    def __init__(self, step: str) -> None:
        super().__init__(step)
        self.step = step


def githubs_host_keys() -> list[str]:
    """GitHub's ssh host keys, as its API gives them."""
    with urlopen(Request(META, headers={"User-Agent": "cat-core"}), timeout=20) as reply:
        return [str(key) for key in json.load(reply).get("ssh_keys") or []]


class Notebook:
    def __init__(self, organization: str, key: Path, directory: Path, *, remote: str | None = None,
                 host_keys: Callable[[], list[str]] = githubs_host_keys) -> None:
        self.repository = f"{organization}/{REPOSITORY}"
        self._remote = remote or f"git@github.com:{self.repository}.git"
        self._key, self._directory, self._host_keys = Path(key), Path(directory), host_keys
        self._clone = self._directory / "clone"
        self._known = self._directory / "known_hosts"

    def _env(self) -> dict[str, str]:
        ssh = (f"ssh -F /dev/null -i {self._key} -o IdentitiesOnly=yes -o BatchMode=yes "
               f"-o StrictHostKeyChecking=yes -o UserKnownHostsFile={self._known}")
        return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self._directory),
                "GIT_SSH_COMMAND": ssh, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull}

    def _git(self, step: str, *arguments: str, cwd: Path | None = None) -> str:
        try:
            done = subprocess.run(["git", *arguments], cwd=cwd or self._clone, env=self._env(),
                                  capture_output=True, text=True, timeout=120, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise NotebookFailed(step) from None
        if done.returncode != 0:
            raise NotebookFailed(step)
        return done.stdout.strip()

    def _ready(self) -> None:
        """A clone that is the repository as it now stands."""
        self._directory.mkdir(parents=True, exist_ok=True)
        if self._remote.startswith("git@") and not self._known.exists():
            try:
                keys = self._host_keys()
            except Exception:  # noqa: BLE001 -- GitHub's API was not reached
                raise NotebookFailed("host-keys") from None
            if not keys:
                raise NotebookFailed("host-keys")
            self._known.write_text("".join(f"github.com {key}\n" for key in keys))
        if not (self._clone / ".git").exists():
            self._git("clone", "clone", "--quiet", self._remote, str(self._clone), cwd=self._directory)
        else:
            self._git("fetch", "fetch", "--quiet", "origin")
            self._git("reset", "reset", "--quiet", "--hard", "FETCH_HEAD")

    def commit(self, files: Mapping[str, bytes], message: str) -> str:
        """One commit holding these files, pushed; its id. Each path is
        inside the notebook. When another commit arrived first, once more."""
        for path in files:
            if path.startswith(("/", ".git")) or ".." in Path(path).parts:
                raise NotebookFailed("path")
        for attempt in (1, 2):
            self._ready()
            for path, content in files.items():
                target = self._clone / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            self._git("add", "add", "--", *files)
            if self._git("status", "status", "--porcelain"):
                self._git("commit", "-c", "user.name=cat", "-c", "user.email=cat@users.noreply.github.com",
                          "commit", "--quiet", "-m", message)
            try:
                self._git("push", "push", "--quiet", "origin", "HEAD")
            except NotebookFailed:
                if attempt == 2:
                    raise
                continue
            return self._git("head", "rev-parse", "HEAD")
        raise NotebookFailed("push")


class AppNotebook:
    """The notebook, written through GitHub's API as an App that is
    installed on that one repository and may write its contents: for an
    organization that allows no deploy keys. The same one thing is asked of
    it: one commit holding these files, and its id."""

    def __init__(self, organization: str, app_id: str, private_key: str, *, ledger: object = None) -> None:
        self.repository = f"{organization}/{REPOSITORY}"
        self._made = ledger
        self._given = (app_id, private_key, organization)

    def _ledger(self) -> object:
        if self._made is None:
            from catcore.blackboard.ledger import GitHubLedger

            app_id, private_key, organization = self._given
            self._made = GitHubLedger(app_id=app_id, private_key=private_key, organization=organization,
                                      ledger=REPOSITORY)
        return self._made

    def commit(self, files: Mapping[str, bytes], message: str) -> str:
        for path in files:
            if path.startswith(("/", ".git")) or ".." in Path(path).parts:
                raise NotebookFailed("path")
        try:
            ledger = self._ledger()
        except Exception:  # noqa: BLE001 -- GitHub was not reached, or the App is not installed
            raise NotebookFailed("app") from None
        try:
            same = all(ledger.read(self.repository, path) == content for path, content in files.items())  # type: ignore[attr-defined]
            if same:
                return str(ledger.head(self.repository))  # type: ignore[attr-defined]
            return str(ledger.commit(self.repository, dict(files), message))  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 -- the store refused, or was not reached
            raise NotebookFailed("commit") from None
