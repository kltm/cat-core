"""What the service is started with.

One directory holds it, readable by the blackboard's user only:

    settings.yaml     the installation's Settings (from its cat-operations)
    app-id            the blackboard App's id
    app-key.pem       the App's private key
    webhook-secret    the secret GitHub signs webhooks with
    model-key         the model's key, when the settings name a model

The directory is named by CAT_BLACKBOARD_CONFIG, and is /etc/cat-blackboard
when that is not set.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from catcore.contracts import model, parse

DEFAULT_DIRECTORY = "/etc/cat-blackboard"
DEFAULT_JOURNAL = "/var/log/cat-blackboard/blackboard.jsonl"
#: Where what a pass settled is kept, so that a restart does not read every issue again.
DEFAULT_STATE = "/var/lib/cat-blackboard/settled.json"
#: The directory, beside that file, holding the blackboard's own copy of the
#: replies it has written, by record.
TRAIL = "trail"
#: Where the host's keeper of the spending writes its state. An installation
#: whose environment names none does not watch its spending.
SPENDING_ENV = "CAT_BLACKBOARD_SPENDING"


class ConfigError(Exception):
    """Names the file that is missing or wrong, never its content."""


#: The files of the directory that are credentials.
CREDENTIAL_FILES = ("app-key.pem", "webhook-secret", "model-key")


@dataclass(frozen=True)
class Config:
    settings: model.Settings
    app_id: str
    private_key: str
    webhook_secret: bytes
    journal: Path
    #: Where the stamps of what a pass settled are kept. None: in the process only.
    state: Path | None = None
    #: Where the host's keeper of the spending says whether cat may spend.
    #: None: this installation does not watch its spending.
    spending: Path | None = None
    #: Empty when the directory holds no key for a model.
    model_key: str = ""
    #: The installation's hazard directive, when its settings name one.
    directive: model.HazardDirective | None = None
    #: The credential files the directory holds, by name.
    credentials: tuple[str, ...] = ()
    #: The checksum of the settings file as it stands on this host.
    settings_sha256: str = ""

    @property
    def trail(self) -> Path | None:
        """Where the blackboard keeps its own copy of the replies it has
        written: beside the stamps, in a directory of its own. It needs no
        setting of its own, since both are the service's state and the host
        already lets it write there. None: in the process only."""
        return None if self.state is None else self.state.parent / TRAIL

    @property
    def ledger(self) -> str:
        return f"{self.settings.organization}/{self.settings.ledger}"

    @property
    def webhook_path(self) -> str:
        return self.settings.host.webhook_path if self.settings.host else "/blackboard/webhook"


def _read(directory: Path, name: str) -> str:
    try:
        text = (directory / name).read_text().strip()
    except OSError as err:
        raise ConfigError(f"{directory / name}: cannot be read ({type(err).__name__})") from None
    if not text:
        raise ConfigError(f"{directory / name}: is empty")
    return text


def load(directory: str | Path | None = None) -> Config:
    directory = Path(directory or os.environ.get("CAT_BLACKBOARD_CONFIG") or DEFAULT_DIRECTORY)
    try:
        settings = parse(_read(directory, "settings.yaml"), "Settings")
    except ValueError as err:
        raise ConfigError(f"{directory / 'settings.yaml'}: {err}") from None
    directive = None
    named = getattr(settings, "hazard_directive", None)
    if named:
        # Named in the settings: a directive that cannot be read stops the
        # service, so that an installation never runs without the one it has.
        try:
            directive = parse(_read(directory, named), "HazardDirective")
        except ValueError as err:
            raise ConfigError(f"{directory / named}: {err}") from None
    return Config(
        settings_sha256=hashlib.sha256((directory / "settings.yaml").read_bytes()).hexdigest(),
        credentials=tuple(name for name in CREDENTIAL_FILES if (directory / name).exists()),
        directive=directive,  # type: ignore[arg-type]
        settings=settings,  # type: ignore[arg-type]
        app_id=_read(directory, "app-id"),
        private_key=_read(directory, "app-key.pem"),
        webhook_secret=_read(directory, "webhook-secret").encode(),
        journal=Path(os.environ.get("CAT_BLACKBOARD_JOURNAL") or DEFAULT_JOURNAL),
        state=Path(os.environ.get("CAT_BLACKBOARD_STATE") or DEFAULT_STATE),
        spending=Path(os.environ[SPENDING_ENV]) if os.environ.get(SPENDING_ENV) else None,
        model_key=_read(directory, "model-key") if (directory / "model-key").exists() else "",
    )
