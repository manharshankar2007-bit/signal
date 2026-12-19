from app.collectors.urls import canonicalize_url, fingerprint


def test_canonicalize_strips_tracking_and_www():
    url = "https://www.Example.com/path/?utm_source=rss&id=1"
    assert canonicalize_url(url) == "https://example.com/path?id=1"


def test_fingerprint_stable():
    a = fingerprint("https://example.com/a", "Hello")
    b = fingerprint("https://example.com/a", "Different title")
    assert a == b
    assert a != fingerprint("https://example.com/b", "Hello")
