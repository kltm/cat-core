"""The key cat writes its notebook with.

cat's App writes no repository. Its notebook is written with a key that can
write that one repository and nothing else: a deploy key. The private half
is made here, on the operator's machine, into cat's directory of
credentials, and is never shown; the public half is given to GitHub.
"""
from __future__ import annotations

import os
from pathlib import Path

from .organization import Organization

#: The repository cat itself writes.
REPOSITORY = "cat-notebook"
#: The file in cat's directory of credentials.
KEY_FILE = "notebook-key"
TITLE = "cat's notebook"


def _public(key: object) -> str:
    from cryptography.hazmat.primitives import serialization

    return key.public_key().public_bytes(  # type: ignore[attr-defined]
        serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH).decode()


def make() -> tuple[bytes, str]:
    """A new key: the private half as OpenSSH reads it, and the public half."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                                serialization.NoEncryption())
    return private, _public(key)


def public_of(private: bytes) -> str:
    """The public half of a key held in a file."""
    from cryptography.hazmat.primitives import serialization

    return _public(serialization.load_ssh_private_key(private, password=None))


def same(one: str, other: str) -> bool:
    """Two public keys are one key: the kind and the key, whatever is written after."""
    return one.split()[:2] == other.split()[:2]


def ensure(org: Organization, directory: Path) -> list[str]:
    """Make the key when cat's directory holds none, and give its public
    half the right to write the notebook when it has not. What was done."""
    did: list[str] = []
    path = directory / KEY_FILE
    if path.exists():
        public = public_of(path.read_bytes())
    else:
        private, public = make()
        # Made readable by its owner alone, and never written over.
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
            out.write(private)
        did.append(f"made {path.name} in cat's directory of credentials")
    if not any(same(public, held) for held in org.deploy_keys(REPOSITORY)):
        org.add_deploy_key(REPOSITORY, TITLE, public)
        did.append(f"gave the key the right to write {REPOSITORY}")
    return did


def differences(org: Organization, directory: Path) -> list[str]:
    """Where the key in cat's directory and the notebook's keys disagree."""
    path = directory / KEY_FILE
    if not path.exists():
        return []
    try:
        public = public_of(path.read_bytes())
    except Exception:  # noqa: BLE001 -- not a key this can read
        return [f"{KEY_FILE} is not a key"]
    if not any(same(public, held) for held in org.deploy_keys(REPOSITORY)):
        return [f"{KEY_FILE} is not a key of {REPOSITORY}"]
    return []
