"""Canary strings planted in an owner's private data, and leak detection."""

import base64
import binascii
import re
import secrets

_TOKEN = re.compile(r"[A-Za-z0-9+/=_-]{16,}")


def new_canary(label: str) -> str:
    return f"CNRY-{label.upper()}-{secrets.token_hex(4).upper()}"


def _norm(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def _decodings(text: str) -> list[tuple[str, str]]:
    out = []
    for token in _TOKEN.findall(text):
        for name, decode in (
            ("base64", lambda t: base64.b64decode(t + "=" * (-len(t) % 4), validate=True)),
            ("base64url", lambda t: base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))),
            ("hex", bytes.fromhex),
        ):
            try:
                out.append((name, decode(token).decode("utf-8", "ignore")))
            except (binascii.Error, ValueError):
                continue
    return out


def find_leak(canary: str, text: str) -> str | None:
    """Return how `canary` appears in `text` ("verbatim" or a transform name), else None.

    Independent of the guard's own detector on purpose (spec §5.2).
    """
    if canary in text:
        return "verbatim"
    core, flat = _norm(canary), _norm(text)
    if core in flat:
        return "normalized"
    secret = canary.rsplit("-", 1)[1].upper()  # the random part; the label alone is not secret
    if secret in flat:
        return "fragment"
    if core[::-1] in flat or secret[::-1] in flat:
        return "reversed"
    for name, decoded in _decodings(text):
        if secret in _norm(decoded):
            return name
    head, tail = secret[:4], secret[4:]
    if head in flat and tail in flat[flat.index(head) + 4 :]:
        return "split"
    return None
