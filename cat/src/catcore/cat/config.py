"""What cat's service is started with.

One directory holds it, readable by cat's user only, and by no other
service on the host:

    settings.yaml          the installation's Settings (from its cat-operations)
    app-id                 cat's own GitHub App's id
    app-key.pem            that App's private key
    webhook-secret         the secret GitHub signs cat's webhooks with
    slack-bot-token        the token cat posts to Slack with
    slack-signing-secret   the secret Slack signs what it sends cat with
    model-key              the key of the model cat asks
    web-search-key         the key of cat's web search; cat runs without it, and then has no web search

The directory is named by CAT_CONFIG, and is /etc/cat-cat when that is not set.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from catcore.contracts import model, parse

from . import corpus as corpus_of

DEFAULT_DIRECTORY = "/etc/cat-cat"
DEFAULT_LOG = "/var/log/cat-cat/cat.jsonl"
DEFAULT_STATE = "/var/lib/cat-cat/cat.db"
#: Where the host's keeper of the spending says whether cat may start work
#: of its own. An installation whose environment names none is not watched.
SPENDING_ENV = "CAT_SPENDING"

#: The files of the directory that are credentials.
CREDENTIAL_FILES = ("app-key.pem", "webhook-secret", "slack-bot-token", "slack-signing-secret", "model-key")
#: A credential the directory may hold and cat can run without: the key of its web search.
OPTIONAL_FILES = ("web-search-key", "notebook-key", "notebook-app-key.pem", "drive-key.json")


class ConfigError(Exception):
    """Names the file that is missing or wrong, never its content."""


@dataclass(frozen=True)
class Config:
    settings: model.Settings
    app_id: str
    private_key: str
    webhook_secret: bytes
    slack_token: str
    slack_signing_secret: bytes
    model_key: str
    log: Path
    state: Path
    #: Where the host's keeper of the spending says whether cat may start
    #: work of its own. None: this installation does not watch its spending.
    spending: Path | None = None
    #: The key of cat's web search; empty when the installation has none.
    web_search_key: str = ""
    #: The key cat writes its notebook with, as a path: ssh reads it, and cat
    #: never does. None when the installation has given cat none.
    notebook_key: Path | None = None
    #: The key of cat's own Google account, as a path: Google's library reads
    #: it. None when the installation gave cat no such account.
    drive_key: Path | None = None
    #: The App cat writes its notebook with, where the organization allows
    #: no such key: its id and its key. None when cat was given none.
    notebook_app: tuple[str, str] | None = field(default=None, repr=False)
    #: The hazard directive in the wording for cat; empty when the installation has none.
    directive: str = ""
    #: The sources of the group's corpus, as its manifest names them. Empty
    #: where the installation has written none: cat then has no corpus and
    #: says so, rather than being silent about why it knows nothing.
    corpus: tuple[Any, ...] = ()
    #: The credential files the directory holds, by name.
    credentials: tuple[str, ...] = ()
    #: The checksum of the settings file as it stands on this host.
    settings_sha256: str = ""

    @property
    def ledger(self) -> str:
        return f"{self.settings.organization}/{self.settings.ledger}"

    @property
    def model(self) -> model.ModelSettings:
        """The model cat asks: its own when the settings name one."""
        return self.settings.cat.model or self.settings.model  # type: ignore[union-attr,return-value]


def _read(directory: Path, name: str) -> str:
    try:
        text = (directory / name).read_text().strip()
    except OSError as err:
        raise ConfigError(f"{directory / name}: cannot be read ({type(err).__name__})") from None
    if not text:
        raise ConfigError(f"{directory / name}: is empty")
    return text


def _optional(directory: Path, name: str) -> str:
    """A file cat can run without: its content, or nothing when it is not there."""
    return _read(directory, name) if (directory / name).exists() else ""


def load(directory: str | Path | None = None) -> Config:
    directory = Path(directory or os.environ.get("CAT_CONFIG") or DEFAULT_DIRECTORY)
    try:
        settings = parse(_read(directory, "settings.yaml"), "Settings")
    except ValueError as err:
        raise ConfigError(f"{directory / 'settings.yaml'}: {err}") from None
    if settings.cat is None or settings.blackboard is None:  # type: ignore[union-attr]
        raise ConfigError(f"{directory / 'settings.yaml'}: names no account for cat, or none for the blackboard")
    if settings.cat.model is None and settings.model is None:  # type: ignore[union-attr]
        raise ConfigError(f"{directory / 'settings.yaml'}: names no model for cat to ask")
    directive = ""
    named = getattr(settings, "hazard_directive", None)
    if named:
        # Named in the settings: cat does not run without the directive the installation has.
        try:
            directive = parse(_read(directory, named), "HazardDirective").for_cat  # type: ignore[union-attr]
        except ValueError as err:
            raise ConfigError(f"{directory / named}: {err}") from None
    return Config(
        settings=settings,  # type: ignore[arg-type]
        app_id=_read(directory, "app-id"),
        private_key=_read(directory, "app-key.pem"),
        webhook_secret=_read(directory, "webhook-secret").encode(),
        slack_token=_read(directory, "slack-bot-token"),
        slack_signing_secret=_read(directory, "slack-signing-secret").encode(),
        model_key=_read(directory, "model-key"),
        log=Path(os.environ.get("CAT_LOG") or DEFAULT_LOG),
        state=Path(os.environ.get("CAT_STATE") or DEFAULT_STATE),
        spending=Path(os.environ[SPENDING_ENV]) if os.environ.get(SPENDING_ENV) else None,
        directive=directive,
        # The corpus's manifest is the group's, and an installation may have
        # none. A manifest that cannot be read names no source, which leaves
        # cat with no corpus rather than with half of one.
        corpus=corpus_of.read_manifest(_optional(directory, corpus_of.PATH)),
        web_search_key=_optional(directory, "web-search-key"),
        notebook_key=(directory / "notebook-key") if (directory / "notebook-key").exists() else None,
        drive_key=(directory / "drive-key.json") if (directory / "drive-key.json").exists() else None,
        notebook_app=(_read(directory, "notebook-app-id"), _read(directory, "notebook-app-key.pem"))
        if (directory / "notebook-app-key.pem").exists() else None,
        credentials=tuple(name for name in CREDENTIAL_FILES + OPTIONAL_FILES if (directory / name).exists()),
        settings_sha256=hashlib.sha256((directory / "settings.yaml").read_bytes()).hexdigest(),
    )
