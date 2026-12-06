from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import datetime
from uuid import UUID

from instagram_automation.public_fetch import (
    UnsafeRemoteURL,
    _SameHostHTTPSRedirect,
    validate_public_https_url,
)


_ALLOWED_FIELDS = {
    "event", "run_id", "status", "stage", "workflow", "repository",
    "workflow_run_id", "attempt", "error_type", "occurred_at",
}
_SAFE_VALUE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_SAFE_WORKFLOW = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}$")
_SAFE_REPOSITORY = re.compile(r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}$")
_SAFE_ERROR = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_SAFE_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$")


def _safe_event(event: dict[str, str]) -> dict[str, str] | None:
    """Allow only bounded operational metadata; never send post text or user data."""
    if not isinstance(event, dict) or set(event) - _ALLOWED_FIELDS:
        return None
    if not isinstance(event.get("event"), str) or not _SAFE_VALUE.fullmatch(event["event"]):
        return None

    safe = {"event": event["event"]}
    for key in ("status", "stage"):
        value = event.get(key)
        if value is not None:
            if not isinstance(value, str) or not _SAFE_VALUE.fullmatch(value):
                return None
            safe[key] = value

    run_id = event.get("run_id")
    if run_id is not None:
        if not isinstance(run_id, str):
            return None
        try:
            safe["run_id"] = str(UUID(run_id))
        except (ValueError, TypeError, AttributeError):
            return None

    workflow = event.get("workflow")
    if workflow is not None:
        if not isinstance(workflow, str) or not _SAFE_WORKFLOW.fullmatch(workflow):
            return None
        safe["workflow"] = workflow

    repository = event.get("repository")
    if repository is not None:
        if not isinstance(repository, str) or not _SAFE_REPOSITORY.fullmatch(repository):
            return None
        safe["repository"] = repository

    for key in ("workflow_run_id", "attempt"):
        value = event.get(key)
        if value is not None:
            if not isinstance(value, str) or not value.isdigit() or len(value) > 20:
                return None
            safe[key] = value

    error_type = event.get("error_type")
    if error_type is not None:
        if not isinstance(error_type, str) or not _SAFE_ERROR.fullmatch(error_type):
            return None
        safe["error_type"] = error_type

    occurred_at = event.get("occurred_at")
    if occurred_at is not None:
        if not isinstance(occurred_at, str) or not _SAFE_TIMESTAMP.fullmatch(occurred_at):
            return None
        try:
            datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
        except ValueError:
            return None
        safe["occurred_at"] = occurred_at

    payload = json.dumps(safe, separators=(",", ":")).encode("utf-8")
    if len(payload) > 1024:
        return None
    return safe


def notify(webhook_url: str, event: dict[str, str]) -> bool:
    """Send allowlisted operational metadata; never include post text or user data."""
    if not webhook_url:
        return False
    safe_event = _safe_event(event)
    if safe_event is None:
        return False
    try:
        host = validate_public_https_url(webhook_url)
    except (UnsafeRemoteURL, ValueError):
        return False
    request = urllib.request.Request(
        webhook_url,
        data=json.dumps(safe_event, separators=(",", ":")).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _SameHostHTTPSRedirect(host)
        )
        with opener.open(request, timeout=10) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False
