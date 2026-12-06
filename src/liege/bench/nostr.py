"""Minimal Nostr: NIP-01 events and NIP-98 HTTP auth, enough to drive a Buzz relay over REST.
Signing is BIP-340 Schnorr over the event id (libsecp256k1 through coincurve)."""

import base64
import hashlib
import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any

from coincurve import PrivateKey, PublicKeyXOnly


def _compact(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True, repr=False)
class Keys:
    secret: bytes

    @classmethod
    def generate(cls) -> "Keys":
        return cls(PrivateKey().secret)

    @property
    def pubkey(self) -> str:
        return PublicKeyXOnly.from_secret(self.secret).format().hex()

    def __repr__(self) -> str:  # never print the secret
        return f"Keys(pubkey={self.pubkey[:12]}...)"


def event_id(pubkey: str, created_at: int, kind: int, tags: list[list[str]], content: str) -> str:
    return hashlib.sha256(_compact([0, pubkey, created_at, kind, tags, content]).encode()).hexdigest()


def sign_event(keys: Keys, kind: int, tags: list[list[str]], content: str, created_at: int | None = None) -> dict:
    created_at = int(time.time()) if created_at is None else created_at
    pubkey = keys.pubkey
    eid = event_id(pubkey, created_at, kind, tags, content)
    sig = PrivateKey(keys.secret).sign_schnorr(bytes.fromhex(eid), os.urandom(32)).hex()
    return {"id": eid, "pubkey": pubkey, "created_at": created_at, "kind": kind, "tags": tags,
            "content": content, "sig": sig}


def verify_event(event: dict) -> bool:
    try:
        if event_id(event["pubkey"], event["created_at"], event["kind"], event["tags"], event["content"]) != event["id"]:
            return False
        return PublicKeyXOnly(bytes.fromhex(event["pubkey"])).verify(bytes.fromhex(event["sig"]), bytes.fromhex(event["id"]))
    except (KeyError, ValueError):
        return False


def nip98_header(keys: Keys, url: str, method: str, body: bytes) -> str:
    tags = [["u", url], ["method", method], ["nonce", uuid.uuid4().hex], ["payload", hashlib.sha256(body).hexdigest()]]
    return "Nostr " + base64.b64encode(_compact(sign_event(keys, 27235, tags, "")).encode()).decode()
