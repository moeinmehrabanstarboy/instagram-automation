import pytest

from instagram_automation.public_fetch import (
    UnsafeRemoteURL,
    _SameHostHTTPSRedirect,
    validate_public_https_url,
)


def test_public_https_url_accepts_public_ip_literal_without_dns_lookup():
    assert validate_public_https_url("https://8.8.8.8/feed.xml") == "8.8.8.8"


@pytest.mark.parametrize(
    "url",
    [
        "http://8.8.8.8/feed.xml",
        "https://user:pass@example.com/feed.xml",
        "https://example.com:8443/feed.xml",
        "https://example.com/feed.xml#fragment",
        "https://localhost/feed.xml",
        "https://printer.local/feed.xml",
        "https://127.0.0.1/feed.xml",
        "https://10.1.2.3/feed.xml",
        "https://192.168.1.10/feed.xml",
    ],
)
def test_unsafe_feed_targets_are_rejected(url):
    with pytest.raises(UnsafeRemoteURL):
        validate_public_https_url(url)


def test_dns_resolution_to_private_address_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "instagram_automation.public_fetch.socket.getaddrinfo",
        lambda *_args, **_kwargs: [(None, None, None, None, ("192.168.1.20", 443))],
    )
    with pytest.raises(UnsafeRemoteURL, match="non-global"):
        validate_public_https_url("https://rss.example.org/feed.xml")


def test_redirect_cannot_downgrade_to_http():
    handler = _SameHostHTTPSRedirect("8.8.8.8")
    from urllib.request import Request

    with pytest.raises(UnsafeRemoteURL, match="HTTPS"):
        handler.redirect_request(
            Request("https://8.8.8.8/feed.xml"), None, 301, "Moved", {}, "http://8.8.8.8/feed.xml"
        )


def test_redirect_cannot_change_host():
    handler = _SameHostHTTPSRedirect("8.8.8.8")
    from urllib.request import Request

    with pytest.raises(UnsafeRemoteURL, match="Cross-host"):
        handler.redirect_request(
            Request("https://8.8.8.8/feed.xml"), None, 302, "Found", {}, "https://1.1.1.1/feed.xml"
        )
