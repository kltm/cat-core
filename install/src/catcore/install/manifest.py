"""Registering the blackboard's GitHub App from a manifest.

GitHub's manifest flow: a page in the operator's browser posts the App's
description to GitHub; the operator confirms once; GitHub sends the browser
back with a code; the code is exchanged for the App's id, private key, and
webhook secret. (GitHub's documentation, "Registering a GitHub App from a
manifest".) The values are written to files and never printed.
"""
from __future__ import annotations

import html
import json
import os
import secrets
import tempfile
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from catcore.contracts import model

#: What the blackboard's App may do, on the installation's repositories.
#: Workflows, because it writes a request repository's first commit, which
#: holds the run's workflow; actions, to dispatch one and read its result;
#: administration, to create a request's repository.
PERMISSIONS: dict[str, str] = {
    "issues": "write",
    "contents": "write",
    "workflows": "write",
    "actions": "write",
    "administration": "write",
    "metadata": "read",
}

#: What GitHub tells the blackboard about.
EVENTS: tuple[str, ...] = ("issues", "issue_comment", "push", "workflow_run")

#: What cat's App may do: read every repository of the installation, and
#: write issues and comments, which on the ledger are requests the
#: blackboard checks like anyone's. It writes no repository's contents: its
#: notebook is written with a key for that one repository.
CAT_PERMISSIONS: dict[str, str] = {"issues": "write", "contents": "read", "metadata": "read"}

#: What the App of cat's notebook may do: write the contents of the one
#: repository it is installed on. It is the other way to write the
#: notebook, for an organization that does not allow deploy keys, which is
#: how GitHub sets up a new organization.
NOTEBOOK_PERMISSIONS: dict[str, str] = {"contents": "write", "metadata": "read"}

#: What GitHub tells cat about: the ledger's issues and comments, among
#: them the blackboard's replies, which carry its events.
CAT_EVENTS: tuple[str, ...] = ("issues", "issue_comment")

#: Where cat receives webhooks, on the installation's host.
CAT_WEBHOOK_PATH = "/cat/webhook"

FILES = ("app-id", "app-slug", "app-key.pem", "webhook-secret")


def webhook_url(settings: model.Settings) -> str:
    if settings.host is None:
        raise ValueError("the settings name no host")
    return f"https://{settings.host.address}{settings.host.webhook_path}"


def manifest(settings: model.Settings, *, name: str, redirect_url: str, role: str = "blackboard") -> dict[str, Any]:
    """The App's description for GitHub: the blackboard's, cat's, or the
    one cat's notebook is written with."""
    core = settings.core
    cat = role == "cat"
    if settings.host is None:
        raise ValueError("the settings name no host")
    if role == "notebook":
        return {
            "name": name,
            "url": f"https://github.com/{core.owner}/{core.repository}",
            "description": "What cat writes its notebook with, in this organization's CAT System installation. "
                           "Install it on the repository cat-notebook and on no other.",
            # It is told of nothing: the address is required, and is cat's own.
            "hook_attributes": {"url": f"https://{settings.host.address}{CAT_WEBHOOK_PATH}", "active": False},
            "redirect_url": redirect_url,
            "public": False,
            "default_permissions": dict(NOTEBOOK_PERMISSIONS),
            "default_events": [],
        }
    return {
        "name": name,
        "url": f"https://github.com/{core.owner}/{core.repository}",
        "description": ("cat" if cat else "The blackboard") + " of this organization's CAT System installation.",
        "hook_attributes": {
            "url": f"https://{settings.host.address}{CAT_WEBHOOK_PATH}" if cat else webhook_url(settings),
            "active": True,
        },
        "redirect_url": redirect_url,
        "public": False,
        "default_permissions": dict(CAT_PERMISSIONS if cat else PERMISSIONS),
        "default_events": list(CAT_EVENTS if cat else EVENTS),
    }


def page(organization: str, manifest_: dict[str, Any], state: str) -> str:
    """A page that posts the manifest to GitHub as soon as it is opened."""
    action = f"https://github.com/organizations/{organization}/settings/apps/new?state={state}"
    value = html.escape(json.dumps(manifest_), quote=True)
    return (
        "<!doctype html><meta charset=utf-8><title>Register the blackboard's App</title>"
        f'<form id="f" action="{html.escape(action, quote=True)}" method="post">'
        f'<input type="hidden" name="manifest" value="{value}">'
        "<p>Sending the App's description to GitHub. "
        '<button type="submit">Continue</button></p></form>'
        '<script>document.getElementById("f").submit()</script>'
    )


def exchange(code: str) -> dict[str, Any]:
    """Exchange the code GitHub sent back for the App's id and secrets."""
    if not code.isalnum():
        raise ValueError("the code is not in the form GitHub sends")
    request = urllib.request.Request(
        f"https://api.github.com/app-manifests/{code}/conversions",
        method="POST",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "cat-core-install"},
    )
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.loads(reply.read())


def existing(directory: Path) -> list[Path]:
    """The App's files already in `directory`. Nothing is written over one."""
    return [directory / name for name in FILES if (directory / name).exists() or (directory / name).is_symlink()]


def save(directory: Path, conversion: dict[str, Any]) -> list[Path]:
    """Write the App's id and secrets, each to a new file of its own that
    only its owner can read. A file that is already there is never written
    over or followed: FileExistsError names it."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    values = {
        "app-id": str(conversion["id"]),
        "app-slug": str(conversion["slug"]),
        "app-key.pem": str(conversion["pem"]),
        "webhook-secret": str(conversion["webhook_secret"]),
    }
    there = existing(directory)
    if there:
        raise FileExistsError(f"already there, and not written over: {there[0]}")
    written = []
    for name, value in values.items():
        path = directory / name
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(handle, "w") as fh:
            fh.write(value if value.endswith("\n") else value + "\n")
        written.append(path)
    return written


def register(
    settings: model.Settings,
    directory: Path,
    *,
    name: str,
    port: int = 8792,
    open_page: Any = None,
    convert: Any = None,
    role: str = "blackboard",
) -> dict[str, str]:
    """Run the whole flow. Returns the App's slug and where to install it;
    never a secret.

    The page that starts the flow is a file only the operator can read, and
    is not served: it holds the `state` that the answer must carry, so no
    other user of the machine can give an answer in the operator's place.
    """
    there = existing(directory)
    if there:
        # Before anything is registered: the secrets are shown only once.
        raise FileExistsError(f"already there, and not written over: {there[0]}")
    state = secrets.token_urlsafe(24)
    redirect_url = f"http://127.0.0.1:{port}/registered"
    start = page(settings.organization, manifest(settings, name=name, redirect_url=redirect_url, role=role), state)
    got: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_: Any) -> None:  # the code is in the request line
            pass

        def do_GET(self) -> None:
            url = urlparse(self.path)
            query = parse_qs(url.query)
            given = (query.get("state") or [""])[0]
            code = (query.get("code") or [""])[0]
            if url.path != "/registered" or not code or not secrets.compare_digest(given, state):
                self.send_error(404)
                return
            got["code"] = code
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<!doctype html><p>Registered. You can close this page.</p>")

    server = HTTPServer(("127.0.0.1", port), Handler)
    try:
        with tempfile.TemporaryDirectory(prefix="cat-install-") as private:  # mode 0700
            start_file = Path(private) / "register.html"
            handle = os.open(start_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(handle, "w") as fh:
                fh.write(start)
            if open_page is not None:
                open_page(start_file.as_uri())
            while "code" not in got:
                server.handle_request()
    finally:
        server.server_close()
    conversion = (convert or exchange)(got["code"])
    save(directory, conversion)
    slug = str(conversion["slug"])
    return {
        "slug": slug,
        "install_at": f"https://github.com/organizations/{settings.organization}"
        f"/settings/apps/{slug}/installations",
    }
