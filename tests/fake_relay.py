"""In-memory stand-in for a Buzz relay's REST API, strict on the parts the real one checks
(research-buzz-wire.md §1-§8). Tests only."""

import base64
import hashlib
import json

from liege.bench.nostr import verify_event


class FakeRelay:
    def __init__(self, host: str = "buzz:3000"):
        self.host, self.events, self.channels, self.seen_auth = host, [], {}, set()

    async def __call__(self, url: str, headers: dict[str, str], body: bytes):
        path = url.split(self.host, 1)[1] if self.host in url else None
        if path not in ("/events", "/query"):
            return 404, {"error": "relay: no community is configured for this host"}
        auth = json.loads(base64.b64decode(headers["Authorization"].removeprefix("Nostr ")))
        tags = dict((t[0], t[1]) for t in auth["tags"])
        if (auth["kind"] != 27235 or not verify_event(auth) or auth["id"] in self.seen_auth
                or tags.get("u") != f"http://{self.host}{path}" or tags.get("method") != "POST"
                or tags.get("payload") != hashlib.sha256(body).hexdigest()):
            return 401, {"error": "NIP-98: invalid"}
        self.seen_auth.add(auth["id"])
        payload = json.loads(body)
        if path == "/query":
            return 200, self._query(payload[0])
        if not verify_event(payload) or payload["pubkey"] != auth["pubkey"]:
            return 403, {"error": "auth failed"}
        h = next((t[1] for t in payload["tags"] if t[0] == "h"), None)
        if payload["kind"] == 9007:
            self.channels[h] = {payload["pubkey"]}
        elif payload["kind"] in (9, 9021, 40100):
            if h not in self.channels:
                return 400, {"error": "invalid: channel not found"}
            self.channels[h].add(payload["pubkey"])
        self.events.append(payload)
        return 200, {"event_id": payload["id"], "accepted": True, "message": ""}

    @staticmethod
    def _match(e: dict, f: dict) -> bool:
        if "kinds" in f and e["kind"] not in f["kinds"]:
            return False
        if "authors" in f and e["pubkey"] not in f["authors"]:
            return False
        return "#h" not in f or any(t[0] == "h" and t[1] in f["#h"] for t in e["tags"])

    def _query(self, f: dict) -> list[dict]:
        out = [e for e in reversed(self.events) if self._match(e, f)]  # newest stored first
        out.sort(key=lambda e: -e["created_at"])  # stable: newest created first, like the relay
        return out[: f.get("limit", 100)]
