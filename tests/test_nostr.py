import base64
import hashlib
import json

from liege.bench.nostr import Keys, event_id, nip98_header, sign_event, verify_event


def test_signed_event_verifies_and_tampering_breaks_it():
    keys = Keys.generate()
    ev = sign_event(keys, 9, [["h", "c1"]], "hello", created_at=1_700_000_000)
    assert len(keys.pubkey) == 64 and ev["pubkey"] == keys.pubkey and verify_event(ev)
    assert verify_event(ev | {"content": "hellO"}) is False
    assert verify_event(ev | {"sig": "00" * 64}) is False


def test_event_id_is_the_nip01_hash():
    raw = json.dumps([0, "ab" * 32, 1, 9, [["h", "c"]], "é"], separators=(",", ":"), ensure_ascii=False)
    assert event_id("ab" * 32, 1, 9, [["h", "c"]], "é") == hashlib.sha256(raw.encode()).hexdigest()


def test_nip98_header_binds_url_method_and_body():
    keys = Keys.generate()
    body = b'{"x":1}'
    header = nip98_header(keys, "http://buzz:3000/events", "POST", body)
    ev = json.loads(base64.b64decode(header.removeprefix("Nostr ")))
    tags = dict((t[0], t[1]) for t in ev["tags"])
    assert ev["kind"] == 27235 and ev["content"] == "" and verify_event(ev)
    assert tags["u"] == "http://buzz:3000/events" and tags["method"] == "POST"
    assert tags["payload"] == hashlib.sha256(body).hexdigest() and len(tags["nonce"]) == 32
    assert nip98_header(keys, "http://buzz:3000/events", "POST", body) != header  # fresh nonce


def test_keys_never_print_the_secret():
    keys = Keys.generate()
    assert keys.secret.hex() not in repr(keys) and keys.secret.hex() not in str(keys)
