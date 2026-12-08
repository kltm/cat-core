"""The signature GitHub puts on each webhook.

GitHub signs the body with the App's webhook secret and sends the result in
the `X-Hub-Signature-256` header, as `sha256=<hex>`.
"""
from __future__ import annotations

import hashlib
import hmac


def expected(secret: bytes, body: bytes) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def is_valid(secret: bytes, body: bytes, header: str | None) -> bool:
    """True when `header` is the signature of `body` under `secret`."""
    if not secret or not header:
        return False
    return hmac.compare_digest(expected(secret, body), header)
