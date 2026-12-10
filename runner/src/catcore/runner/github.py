"""A run's own repository, as the harness reaches it: read a file, and write
several files as one commit. Standard library only."""
from __future__ import annotations

import base64
from typing import Any, Protocol

from .status import Api


class Repository(Protocol):
    def read(self, path: str) -> bytes | None:
        """A file on the default branch, or None when it is not there."""

    def commit(self, files: dict[str, bytes], message: str) -> str | None:
        """One commit on the default branch holding these files; its id, or
        None when it could not be written."""


class GitHubRepository:
    def __init__(self, api: Api, repository: str) -> None:
        self._api = api
        self._base = f"/repos/{repository}"
        self._branch: str | None = None

    def _default_branch(self) -> str:
        if self._branch is None:
            code, info = self._api("GET", self._base, None)
            self._branch = info.get("default_branch", "main") if code == 200 and isinstance(info, dict) else "main"
        return self._branch

    def read(self, path: str) -> bytes | None:
        code, found = self._api("GET", f"{self._base}/contents/{path}?ref={self._default_branch()}", None)
        if code == 200 and isinstance(found, dict) and found.get("encoding") == "none" and found.get("sha"):
            # Past a megabyte the contents come as a blob.
            code, found = self._api("GET", f"{self._base}/git/blobs/{found['sha']}", None)
        if code != 200 or not isinstance(found, dict) or found.get("encoding") != "base64":
            return None
        return base64.b64decode(found.get("content") or "")

    def commit(self, files: dict[str, bytes], message: str) -> str | None:
        branch = self._default_branch()
        # Another writer (the blackboard) may move the branch meanwhile: the
        # commit is made again on the new head.
        for _ in range(4):
            code, ref = self._api("GET", f"{self._base}/git/ref/heads/{branch}", None)
            if code != 200 or not isinstance(ref, dict):
                return None
            head = ref["object"]["sha"]
            code, parent = self._api("GET", f"{self._base}/git/commits/{head}", None)
            if code != 200:
                return None
            tree: list[dict[str, Any]] = []
            for path, content in sorted(files.items()):
                code, blob = self._api("POST", f"{self._base}/git/blobs",
                                       {"content": base64.b64encode(content).decode(), "encoding": "base64"})
                if code != 201:
                    return None
                tree.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
            code, made_tree = self._api("POST", f"{self._base}/git/trees",
                                        {"base_tree": parent["tree"]["sha"], "tree": tree})
            if code != 201:
                return None
            code, made = self._api("POST", f"{self._base}/git/commits",
                                   {"message": message, "tree": made_tree["sha"], "parents": [head]})
            if code != 201:
                return None
            code, _ = self._api("PATCH", f"{self._base}/git/refs/heads/{branch}", {"sha": made["sha"]})
            if code == 200:
                return str(made["sha"])
        return None
