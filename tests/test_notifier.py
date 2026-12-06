import pytest

from instagram_automation.notifier import notify


def test_notification_is_noop_without_webhook():
    assert notify("", {"event": "test", "run_id": "safe-id"}) is False


def test_notification_rejects_unexpected_or_free_text_fields(monkeypatch):
    monkeypatch.setattr(
        "instagram_automation.notifier.validate_public_https_url",
        lambda _url: "notify.example",
    )
    monkeypatch.setattr(
        "instagram_automation.notifier.urllib.request.build_opener",
        lambda *_args, **_kwargs: pytest.fail("webhook must not be called for unsafe metadata"),
    )
    assert notify("https://notify.example/hook", {
        "event": "pipeline_failed",
        "run_id": "00000000-0000-4000-8000-000000000001",
        "message": "private draft content must not be sent",
    }) is False


def test_notification_normalizes_only_allowlisted_metadata(monkeypatch):
    import json

    captured = {}
    monkeypatch.setattr(
        "instagram_automation.notifier.validate_public_https_url",
        lambda _url: "notify.example",
    )

    class Response:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class Opener:
        def open(self, request, timeout):
            captured["body"] = request.data
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(
        "instagram_automation.notifier.urllib.request.build_opener",
        lambda *_args, **_kwargs: Opener(),
    )
    assert notify("https://notify.example/hook", {
        "event": "pipeline_completed",
        "run_id": "00000000-0000-4000-8000-000000000001",
        "status": "published",
    }) is True
    payload = json.loads(captured["body"])
    assert payload == {
        "event": "pipeline_completed",
        "run_id": "00000000-0000-4000-8000-000000000001",
        "status": "published",
    }
    assert captured["timeout"] == 10


def test_notification_accepts_valid_github_failure_metadata(monkeypatch):
    import json

    captured = {}
    monkeypatch.setattr(
        "instagram_automation.notifier.validate_public_https_url",
        lambda _url: "notify.example",
    )

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class Opener:
        def open(self, request, timeout):
            captured["body"] = request.data
            return Response()

    monkeypatch.setattr(
        "instagram_automation.notifier.urllib.request.build_opener",
        lambda *_args, **_kwargs: Opener(),
    )
    assert notify("https://notify.example/hook", {
        "event": "workflow_failed",
        "status": "failed",
        "workflow": "Content pipeline",
        "repository": "owner/instagram-automation",
        "workflow_run_id": "1234567890",
        "attempt": "2",
    }) is True
    assert json.loads(captured["body"]) == {
        "event": "workflow_failed",
        "status": "failed",
        "workflow": "Content pipeline",
        "repository": "owner/instagram-automation",
        "workflow_run_id": "1234567890",
        "attempt": "2",
    }


def test_notification_rejects_unsafe_operational_metadata(monkeypatch):
    monkeypatch.setattr(
        "instagram_automation.notifier.validate_public_https_url",
        lambda _url: "notify.example",
    )
    monkeypatch.setattr(
        "instagram_automation.notifier.urllib.request.build_opener",
        lambda *_args, **_kwargs: pytest.fail("webhook must not receive unsafe metadata"),
    )
    base = {"event": "workflow_failed", "status": "failed"}
    assert notify("https://notify.example/hook", {
        **base, "repository": "owner/repo?payload=private",
    }) is False
    assert notify("https://notify.example/hook", {
        **base, "workflow_run_id": "not-a-number",
    }) is False
    assert notify("https://notify.example/hook", {
        **base, "occurred_at": "2026-99-99T99:99:99Z",
    }) is False
