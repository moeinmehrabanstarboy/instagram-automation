from __future__ import annotations

import json
from urllib.request import Request

from scripts import notify_workflow_failure


def _env() -> dict[str, str]:
    return {
        "GITHUB_WORKFLOW": "Encrypted PostgreSQL backup",
        "GITHUB_REPOSITORY": "owner/instagram-automation",
        "GITHUB_RUN_ID": "123456789",
        "GITHUB_RUN_ATTEMPT": "2",
        "DATABASE_URL": "postgresql://private-user:private-password@db.example/db",
        "INSTAGRAM_ACCESS_TOKEN": "private-instagram-token",
    }


def test_workflow_notification_contains_only_allowlisted_metadata(monkeypatch):
    captured = {}

    class Response:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class Opener:
        def open(self, request, timeout):
            captured["request"] = request
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(notify_workflow_failure, "_public_webhook_host", lambda _url: "notify.example")
    monkeypatch.setattr(notify_workflow_failure.urllib.request, "build_opener", lambda *_args: Opener())
    assert notify_workflow_failure.notify("https://notify.example/hook", _env()) is True
    payload = json.loads(captured["request"].data)
    assert payload["event"] == "workflow_failed"
    assert payload["repository"] == "owner/instagram-automation"
    assert "private-password" not in json.dumps(payload)
    assert "private-instagram-token" not in json.dumps(payload)
    assert captured["timeout"] == 8
    assert isinstance(captured["request"], Request)


def test_workflow_notification_refuses_bad_metadata_and_private_webhook(monkeypatch):
    monkeypatch.setattr(notify_workflow_failure, "_public_webhook_host", lambda _url: None)
    assert notify_workflow_failure.notify("http://localhost/hook", _env()) is False
    assert notify_workflow_failure._payload({}) is None


def test_workflow_notification_refuses_redirects():
    redirect = notify_workflow_failure._RejectRedirect()
    assert redirect.redirect_request(
        None, None, 302, "Found", {}, "https://attacker.example/collect"
    ) is None
