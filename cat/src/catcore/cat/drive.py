"""A file a person shared with cat in Google Drive, and a file cat writes there.

cat reads Drive as one Google account of its own (a service account). That
account sees a file only when a person shares the file with it, so what cat
can reach in a group's Drive is what the group's people chose to show it,
one file at a time.

A Google Doc is read in two forms: its text (Drive's export to Markdown),
and a PDF of it, which keeps its figures and its look. A file that is kept
in Drive as it was uploaded is read as it is.

Writing is a channel and not a hazard (the operator, 2026-12-15: "There is
no 'Exposure' wrt the gdrive -- that is a feature that can can use to
communicate"). cat puts a file in one folder the settings name, and nowhere
else: it creates files and never changes or removes one, so nothing a
person put there can be written over.

**What cat wrote, cat does not read back as a source.** Every file it
writes carries `CAT_GENERATED` in its description, and `search` and
`folder` leave such files out unless they are asked for. Without that, cat
writes a summary to Drive, searches Drive later, finds its own summary, and
cites itself; here that would be worse than in the system before this one,
because a group's drive holds the group's own data and cat's notes would sit
among it.
"""
from __future__ import annotations

import json
import re
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: Reading and writing. Not `drive.file`, which sees only what the app itself
#: made: cat's whole reason to be in a group's Drive is to read what people
#: shared with it, and that scope would hide every one of those files.
SCOPE = "https://www.googleapis.com/auth/drive"
API = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
DOCUMENT = "application/vnd.google-apps.document"
#: The mark cat puts in the description of every file it writes, and reads to
#: know its own. A person may take it out, and then cat reads the file as
#: theirs, which is the right way round: the mark says who wrote it, and a
#: person who adopts a file has made it theirs.
CAT_GENERATED = "[cat-generated]"
#: The most one file cat writes may hold.
MAX_WRITE_BYTES = 5_000_000
_ID = re.compile(r"/(?:document|file)/d/([A-Za-z0-9_-]{20,})|[?&]id=([A-Za-z0-9_-]{20,})")
_FOLDER_ID = re.compile(r"[A-Za-z0-9_-]{10,200}")
#: A name cat may give a file: one plain name, with no path in it.
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()-]{0,98}")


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

    def _open(self) -> Any:
        if self._session is None:
            from google.auth.transport.requests import AuthorizedSession
            from google.oauth2 import service_account

            made = service_account.Credentials.from_service_account_file(str(self._key), scopes=[SCOPE])
            self._session = AuthorizedSession(made)
        return self._session

    def _get(self, url: str, **params: str) -> Any:
        session = self._open()
        try:
            return session.get(url, params=params, timeout=60)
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

    def _listed(self, query: str, most: int, cap: int, *, own: bool = False) -> list[dict[str, Any]]:
        """The files one query of Drive's returns, as cat is told of them.
        What cat wrote is left out unless `own`, so that cat does not read
        its own writing back as a source.

        The answer is a response and the files are in its body, which is
        what `read` above has always done and what these two did not: they
        asked the response itself for its files and raised an
        `AttributeError` on every call. Nothing caught it, because neither
        had a test."""
        reply = self._get(API, q=query, fields="files(id,name,mimeType,modifiedTime,webViewLink,description)",
                          pageSize=str(max(1, min(most, cap))), supportsAllDrives="true",
                          includeItemsFromAllDrives="true", corpora="allDrives")
        if reply.status_code != 200:
            raise DriveFailed("not-reached")
        found = reply.json() or {}
        files = [one for one in (found.get("files") or []) if isinstance(one, dict)]
        return [_named(one) for one in files if _cats_own(one) == own][:most]

    def search(self, words: str, most: int = 10, *, own: bool = False) -> list[dict[str, Any]]:
        """Files the reader account can see whose name or text holds the
        words. What it cannot see is not here and is not said to be absent:
        a document nobody shared with cat is simply not cat's to know of.
        With `own`, cat's own writing instead of everyone else's."""
        safe = words.replace("\\", "\\\\").replace("'", "\\'").strip()
        if not safe:
            return []
        return self._listed(f"fullText contains '{safe}' and trashed = false", most, 50, own=own)

    def folder(self, folder_id: str, most: int = 50, *, own: bool = False) -> list[dict[str, Any]]:
        """What a folder holds, as the reader account sees it. A shared
        drive's own id names its top level, so one address serves both."""
        return self._listed(f"'{folder_id}' in parents and trashed = false", most, 100, own=own)

    def write(self, folder_id: str, name: str, content: bytes, *, kind: str = "text/markdown",
              said: str = "") -> dict[str, Any]:
        """Put one new file in a folder, marked as cat's. Always a new file:
        this creates, and nothing here changes or removes a file, so nothing
        a person put in the folder can be written over. Drive allows two
        files of one name, so a name already there makes a second file and
        not a replacement. The file as cat is told of it, with the address a
        person opens."""
        if not _FOLDER_ID.fullmatch(folder_id or ""):
            raise DriveFailed("not-a-folder")
        if not _NAME.fullmatch(name or ""):
            raise DriveFailed("not-a-name")
        if len(content) > MAX_WRITE_BYTES:
            raise DriveFailed("too-large")
        described = f"{CAT_GENERATED} {said}".strip()
        metadata = {"name": name, "parents": [folder_id], "description": described[:1000], "mimeType": kind}
        boundary = f"cat{secrets.token_hex(16)}"
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
                + json.dumps(metadata).encode()
                + f"\r\n--{boundary}\r\nContent-Type: {kind}\r\n\r\n".encode()
                + content + f"\r\n--{boundary}--\r\n".encode())
        reply = self._send(UPLOAD, body, f"multipart/related; boundary={boundary}",
                           uploadType="multipart", supportsAllDrives="true",
                           fields="id,name,mimeType,modifiedTime,webViewLink,description")
        if reply.status_code in (403, 404):
            # The same answer for a folder that is not there and one cat may not write in.
            raise DriveFailed("cannot-write-there")
        if reply.status_code not in (200, 201):
            raise DriveFailed("not-reached")
        return _named(reply.json() or {})

    def _send(self, url: str, body: bytes, kind: str, **params: str) -> Any:
        session = self._open()
        try:
            return session.post(url, params=params, data=body, headers={"Content-Type": kind}, timeout=120)
        except Exception:  # noqa: BLE001 -- Google was not reached, or the key was not accepted
            raise DriveFailed("not-reached") from None


def _cats_own(one: dict[str, Any]) -> bool:
    """Whether cat wrote this file, by the mark it puts in a description."""
    return CAT_GENERATED in str(one.get("description") or "")


def _named(one: dict[str, Any]) -> dict[str, Any]:
    """One file, as cat is told of it: never its content, which is read by
    asking for it."""
    return {"id": str(one.get("id") or ""), "name": str(one.get("name") or ""),
            "kind": str(one.get("mimeType") or "").rpartition(".")[2] or str(one.get("mimeType") or ""),
            "changed": str(one.get("modifiedTime") or "")[:10],
            "address": str(one.get("webViewLink") or "")}
