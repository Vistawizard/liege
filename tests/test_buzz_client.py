import pytest

from fake_relay import FakeRelay
from liege.bench.buzz import BuzzClient, BuzzError
from liege.bench.nostr import Keys


async def test_publish_and_query_round_trip():
    relay = FakeRelay()
    client, keys = BuzzClient("http://buzz:3000", send=relay), Keys.generate()
    await client.publish(keys, 9007, [["h", "c1"], ["name", "x"]], "")
    ev = await client.publish(keys, 9, [["h", "c1"]], "hi")
    got = await client.query(keys, {"kinds": [9], "#h": ["c1"]})
    assert [e["id"] for e in got] == [ev["id"]] and got[0]["content"] == "hi"


async def test_rejection_raises():
    client = BuzzClient("http://buzz:3000", send=FakeRelay())
    with pytest.raises(BuzzError, match="channel not found"):
        await client.publish(Keys.generate(), 9, [["h", "nope"]], "hi")


async def test_wrong_host_is_a_404():
    client = BuzzClient("http://127.0.0.1:3000", send=FakeRelay())
    with pytest.raises(BuzzError, match="404"):
        await client.query(Keys.generate(), {"kinds": [9]})


def test_only_http_urls():
    with pytest.raises(ValueError):
        BuzzClient("file:///etc/passwd")
