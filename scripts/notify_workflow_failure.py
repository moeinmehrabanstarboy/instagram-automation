#!/usr/bin/env python3
"""Send a privacy-safe GitHub Actions failure event using only standard library."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone


class _RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def _public_webhook_host(value: str) -> str | None:
    parsed = urllib.parse.urlsplit(value)
    try:
        safe_port = parsed.port in (None, 443)
    except ValueError:
        return None
    host = (parsed.hostname or "").rstrip(".").lower()
    if (
        parsed.scheme != "https" or not host or parsed.username or parsed.password
        or parsed.fragment or not safe_port
        or host in {"localhost", "localhost.localdomain"}
        or host.endswith((".localhost", ".local", ".internal"))
    ):
        return None
    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal]
    except ValueError:
        try:
            addresses = [
                ipaddress.ip_address(item[4][0])
                for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            ]
        except (OSError, ValueError):
            return None
    if not addresses or any(not item.is_global for item in addresses):
        return None
    return host


def _payload(env: dict[str, str]) -> dict[str, str] | None:
    workflow = env.get("GITHUB_WORKFLOW", "")
    repository = env.get("GITHUB_REPOSITORY", "")
    run_id = env.get("GITHUB_RUN_ID", "")
    attempt = env.get("GITHUB_RUN_ATTEMPT", "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}", workflow):
        workflow = "GitHub Actions workflow"
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}", repository):
        repository = "unknown/unknown"
    if not re.fullmatch(r"\d{1,20}", run_id) or not re.fullmatch(r"\d{1,4}", attempt):
        return None
    return {
        "event": "workflow_failed",
        "status": "failed",
        "workflow": workflow,
        "repository": repository,
        "workflow_run_id": run_id,
        "attempt": attempt,
        "occurred_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }


def notify(webhook_url: str, env: dict[str, str] | None = None) -> bool:
    if not webhook_url:
        return False
    host = _public_webhook_host(webhook_url)
    payload = _payload(dict(os.environ) if env is None else env)
    if host is None or payload is None:
        return False
    request = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _RejectRedirect())
    try:
        with opener.open(request, timeout=8) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def main() -> int:
    sent = notify(os.environ.get("NOTIFICATION_WEBHOOK_URL", ""))
    if os.environ.get("NOTIFICATION_WEBHOOK_URL") and not sent:
        print("Operational failure notification could not be delivered.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
