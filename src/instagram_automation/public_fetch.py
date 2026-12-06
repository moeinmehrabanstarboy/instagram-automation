from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request


class UnsafeRemoteURL(ValueError):
    """Raised when a configured public fetch target is not safe to request."""


def validate_public_https_url(value: str, *, expected_host: str | None = None) -> str:
    """Validate an HTTPS public host and reject private, local, or unusual targets.

    This is intended for administrator-configured public RSS feeds. Redirects are
    restricted to the same hostname to prevent a trusted feed URL from redirecting
    the worker into a different network location.
    """
    parsed = urllib.parse.urlsplit(value)
    host = (parsed.hostname or "").rstrip(".").lower()
    if parsed.scheme.lower() != "https" or not host:
        raise UnsafeRemoteURL("Only absolute HTTPS URLs are permitted")
    if parsed.username or parsed.password or parsed.fragment:
        raise UnsafeRemoteURL("Credentials and URL fragments are not permitted")
    if parsed.port not in (None, 443):
        raise UnsafeRemoteURL("Only the standard HTTPS port is permitted")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise UnsafeRemoteURL("Local network hostnames are not permitted")
    if expected_host is not None and host != expected_host:
        raise UnsafeRemoteURL("Cross-host redirects are not permitted")

    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]
        except (OSError, ValueError) as exc:
            raise UnsafeRemoteURL("Feed hostname could not be resolved safely") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise UnsafeRemoteURL("Private, reserved, and non-global IP addresses are not permitted")
    return host


class _SameHostHTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, expected_host: str):
        super().__init__()
        self.expected_host = expected_host

    def redirect_request(self, request, fp, code, message, headers, new_url):
        validate_public_https_url(new_url, expected_host=self.expected_host)
        return super().redirect_request(request, fp, code, message, headers, new_url)


def open_public_feed(url: str, *, timeout: int = 12, max_bytes: int = 1_000_000):
    host = validate_public_https_url(url)
    # Ignore ambient HTTP(S)_PROXY variables so a proxy cannot redirect this
    # request into an internal network after local DNS validation.
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _SameHostHTTPSRedirect(host)
    )
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "TruthTrailResearchBot/0.2 (+public-source-reader)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.1",
        },
    )
    response = opener.open(request, timeout=timeout)
    content_length = response.headers.get("Content-Length")
    if content_length:
        try:
            if int(content_length) > max_bytes:
                response.close()
                raise UnsafeRemoteURL("RSS feed exceeds the configured response size limit")
        except ValueError:
            response.close()
            raise UnsafeRemoteURL("RSS feed returned an invalid Content-Length") from None
    return response
