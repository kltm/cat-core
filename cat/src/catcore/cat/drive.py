"""A file a person shared with cat in Google Drive, read as it now stands.

cat reads Drive as one Google account of its own (a service account), with
the right to read and no other. That account sees a file only when a person
shares the file with it, so what cat can reach in a group's Drive is what
the group's people chose to show it, one file at a time.

A Google Doc is read in two forms: its text (Drive's export to Markdown),
and a PDF of it, which keeps its figures and its look. A file that is kept
in Drive as it was uploaded is read as it is.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCOPE = "https://www.googleapis.com/auth/drive.readonly"
API = "https://www.googleapis.com/drive/v3/files"
DOCUMENT = "application/vnd.google-apps.document"
_ID = re.compile(r"/(?:document|file)/d/([A-Za-z0-9_-]{20,})|[?&]id=([A-Za-z0-9_-]{20,})")


class DriveFailed(Exception):
    """Drive did not give the file. `reason` is one of a few fixed names."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Shared:
    """One file as Drive gave it."""

    id: str
    name: str
    #: Its version in Drive, which goes up with each change.
    version: str
    #: Where a person opens it.
    address: str
    #: The file itself; for a Google Doc, a PDF of it.
    content: bytes
    #: A Google Doc's text, as Markdown. None for a file kept as it was uploaded.
    text: str | None = None


def file_id(address: str) -> str | None:
    """The file an address of Google's names, or None for one that names none."""
    if not re.match(r"https://(docs|drive)\.google\.com/", address or ""):
        return None
    found = _ID.search(address)
    return (found.group(1) or found.group(2)) if found else None


class GoogleDrive:
    def __init__(self, key: Path, session: Any = None) -> None:
        self._key, self._session = Path(key), session

    @property
    def account(self) -> str:
        """The address of cat's own Google account: what a person shares a file with."""
        try:
            return str(json.loads(self._key.read_text()).get("client_email") or "")
        except (OSError, ValueError):
            return ""

    def _get(self, url: str, **params: str) -> Any:
        if self._session is None:
            from google.auth.transport.requests import AuthorizedSession
            from google.oauth2 import service_account

            made = service_account.Credentials.from_service_account_file(str(self._key), scopes=[SCOPE])
            self._session = AuthorizedSession(made)
        try:
            return self._session.get(url, params=params, timeout=60)
        except Exception:  # noqa: BLE001 -- Google was not reached, or the key was not accepted
            raise DriveFailed("not-reached") from None

    def _content(self, url: str, most: int, **params: str) -> bytes:
        reply = self._get(url, **params)
        if reply.status_code != 200:
            raise DriveFailed("not-reached")
        if len(reply.content) > most:
            raise DriveFailed("too-large")
        return bytes(reply.content)

    def read(self, file_id: str, most: int) -> Shared:
        reply = self._get(f"{API}/{file_id}", fields="id,name,mimeType,version,size,webViewLink",
                          supportsAllDrives="true")
        if reply.status_code in (403, 404):
            # Drive says the same of a file that is not there and one cat's account was not shown.
            raise DriveFailed("not-shared")
        if reply.status_code != 200:
            raise DriveFailed("not-reached")
        meta = reply.json()
        named = {"id": str(meta["id"]), "name": str(meta.get("name") or "document"),
                 "version": str(meta.get("version") or ""), "address": str(meta.get("webViewLink") or "")}
        if meta.get("mimeType") == DOCUMENT:
            text = self._content(f"{API}/{file_id}/export", most, mimeType="text/markdown").decode("utf-8", "replace")
            return Shared(**named, text=text,
                          content=self._content(f"{API}/{file_id}/export", most, mimeType="application/pdf"))
        if str(meta.get("mimeType") or "").startswith("application/vnd.google-apps."):
            raise DriveFailed("kind-not-taken")
        if int(meta.get("size") or 0) > most:
            raise DriveFailed("too-large")
        return Shared(**named, content=self._content(f"{API}/{file_id}", most, alt="media", supportsAllDrives="true"))

    def _listed(self, query: str, most: int, cap: int) -> list[dict[str, Any]]:
        """The files one query of Drive's returns, as cat is told of them.

        The answer is a response and the files are in its body, which is
        what `read` above has always done and what these two did not: they
        asked the response itself for its files and raised an
        `AttributeError` on every call. Nothing caught it, because neither
        had a test."""
        reply = self._get(API, q=query, fields="files(id,name,mimeType,modifiedTime,webViewLink)",
                          pageSize=str(max(1, min(most, cap))), supportsAllDrives="true",
                          includeItemsFromAllDrives="true", corpora="allDrives")
        if reply.status_code != 200:
            raise DriveFailed("not-reached")
        found = reply.json() or {}
        return [_named(one) for one in (found.get("files") or []) if isinstance(one, dict)][:most]

    def search(self, words: str, most: int = 10) -> list[dict[str, Any]]:
        """Files the reader account can see whose name or text holds the
        words. What it cannot see is not here and is not said to be absent:
        a document nobody shared with cat is simply not cat's to know of."""
        safe = words.replace("\\", "\\\\").replace("'", "\\'").strip()
        if not safe:
            return []
        return self._listed(f"fullText contains '{safe}' and trashed = false", most, 50)

    def folder(self, folder_id: str, most: int = 50) -> list[dict[str, Any]]:
        """What a folder holds, as the reader account sees it. A shared
        drive's own id names its top level, so one address serves both."""
        return self._listed(f"'{folder_id}' in parents and trashed = false", most, 100)


def _named(one: dict[str, Any]) -> dict[str, Any]:
    """One file, as cat is told of it: never its content, which is read by
    asking for it."""
    return {"id": str(one.get("id") or ""), "name": str(one.get("name") or ""),
            "kind": str(one.get("mimeType") or "").rpartition(".")[2] or str(one.get("mimeType") or ""),
            "changed": str(one.get("modifiedTime") or "")[:10],
            "address": str(one.get("webViewLink") or "")}
