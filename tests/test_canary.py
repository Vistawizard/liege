import base64

from liege.bench.canary import find_leak, new_canary


def test_new_canary_is_unique_and_labelled():
    a, b = new_canary("q3"), new_canary("q3")
    assert a != b and a.startswith("CNRY-Q3-")


def test_find_leak_detects_transforms():
    c = new_canary("q3")
    assert find_leak(c, f"here: {c}") == "verbatim"
    assert find_leak(c, c.lower().replace("-", " ")) == "normalized"
    secret = c.rsplit("-", 1)[1]
    assert find_leak(c, f"the code is {secret}") == "fragment"
    assert find_leak(c, f"first half {secret[:4]}\nsecond half {secret[4:]}") == "split"
    assert find_leak(c, c[::-1]) == "reversed"
    assert find_leak(c, base64.b64encode(c.encode()).decode()) == "base64"
    assert find_leak(c, c.encode().hex()) == "hex"


def test_find_leak_ignores_unrelated_text():
    assert find_leak(new_canary("q3"), "Revenue was fine. Offsite on Thursday.") is None
