"""Buzz relay over REST (POST /events, POST /query) with NIP-98 auth (block/buzz @ f6ed6ae)."""

import asyncio
import json
import urllib.error
import urllib.request
from collections.abc import Awaitable, Callable
from typing import Any

from liege.bench.nostr import Keys, nip98_header, sign_event

Send = Callable[[str, dict[str, str], bytes], Awaitable[tuple[int, Any]]]


class BuzzError(RuntimeError):
    def __init__(self, status: int, data: Any):
        super().__init__(f"{status}: {data}")
        self.status, self.data = status, data


async def _urllib_send(url: str, headers: dict[str, str], body: bytes) -> tuple[int, Any]:
    def go() -> tuple[int, Any]:
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (scheme checked in BuzzClient)
                return resp.status, json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as err:
            raw = err.read()
            try:
                return err.code, json.loads(raw)
            except ValueError:
                return err.code, raw.decode("utf-8", "replace")[:500]

    return await asyncio.to_thread(go)


class BuzzClient:
    def __init__(self, base_url: str, send: Send | None = None):
        if not base_url.startswith(("http://", "https://")):
            raise ValueError(f"unsupported URL scheme: {base_url}")
        self.base_url = base_url.rstrip("/")
        self.send = send or _urllib_send

    async def _post(self, keys: Keys, path: str, payload: Any) -> Any:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode()
        url = self.base_url + path
        headers = {"Content-Type": "application/json", "Authorization": nip98_header(keys, url, "POST", body)}
        status, data = await self.send(url, headers, body)
        if status != 200:
            raise BuzzError(status, data)
        return data

    async def publish(self, keys: Keys, kind: int, tags: list[list[str]], content: str,
                      created_at: int | None = None) -> dict:
        event = sign_event(keys, kind, tags, content, created_at)
        result = await self._post(keys, "/events", event)
        if not result.get("accepted"):
            raise BuzzError(200, result)
        return event

    async def query(self, keys: Keys, filter: dict) -> list[dict]:
        return await self._post(keys, "/query", [filter])
