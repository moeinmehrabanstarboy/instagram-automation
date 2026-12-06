import sys

from instagram_automation.config import Settings
from instagram_automation.preflight import run_preflight


def _live_settings():
    return Settings(
        database_url="postgresql://user:pass@db.example.org:5432/postgres?sslmode=require",
        supabase_url="https://project.supabase.co",
        supabase_service_role_key="fake-key",
        supabase_media_bucket="truth-trail-media",
        meta_graph_api_version="v99.0",
        instagram_user_id="123456789",
        instagram_access_token="fake-token",
        publish_enabled=True,
        dry_run=False,
    )


def test_live_preflight_reports_test_ready_but_never_claims_production_verified(monkeypatch):
    from instagram_automation import database, instagram, storage

    class FakeStore:
        def __init__(self, _url):
            pass

        def ping(self):
            return True

        def schema_ready(self):
            return True

    class FakeStorage:
        def __init__(self, *_args):
            pass

        def inspect_public_bucket(self):
            return {"exists": True, "public": True}

    class FakePublisher:
        def __init__(self, *_args):
            pass

        def inspect_account(self):
            return {"id": "123456789", "username": "truthtrail"}

    monkeypatch.setattr(database, "PostgresStore", FakeStore)
    monkeypatch.setattr(storage, "SupabaseStorage", FakeStorage)
    monkeypatch.setattr(instagram, "InstagramPublisher", FakePublisher)

    report = run_preflight(_live_settings(), remote=True)
    assert report["preflight_passed"] is True
    assert report["ready_for_test_publish"] is True
    assert report["production_publish_verified"] is False
    assert all(item["status"] == "ready" for item in report["checks"] if item["name"] in {
        "postgresql_connectivity", "supabase_media_bucket", "instagram_account"
    })


def test_remote_preflight_fails_closed_when_configuration_is_missing():
    report = run_preflight(Settings(), remote=True)
    assert report["preflight_passed"] is False
    assert report["ready_for_test_publish"] is False
    assert report["production_publish_verified"] is False


def test_cli_remote_preflight_exit_code_fails_when_report_is_not_ready(monkeypatch, capsys):
    from instagram_automation import cli

    monkeypatch.setattr(sys, "argv", ["truth-trail", "preflight", "--remote"])
    monkeypatch.setattr(cli.Settings, "from_env", lambda: Settings())
    monkeypatch.setattr(cli, "run_preflight", lambda *_args, **_kwargs: {
        "preflight_passed": False,
        "ready_for_test_publish": False,
        "production_publish_verified": False,
        "checks": [{"name": "publishing_configuration", "status": "missing"}],
    })
    assert cli.main() == 1
    assert '"preflight_passed": false' in capsys.readouterr().out


def test_reel_preflight_requires_ffmpeg_and_ffprobe_for_live_readiness(monkeypatch):
    from dataclasses import replace
    from instagram_automation import database, instagram, storage
    from instagram_automation import preflight

    class FakeStore:
        def __init__(self, _url):
            pass

        def ping(self):
            return True

        def schema_ready(self):
            return True

    class FakeStorage:
        def __init__(self, *_args):
            pass

        def inspect_public_bucket(self):
            return {"exists": True, "public": True}

    class FakePublisher:
        def __init__(self, *_args):
            pass

        def inspect_account(self):
            return {"id": "123456789", "username": "truthtrail"}

    monkeypatch.setattr(database, "PostgresStore", FakeStore)
    monkeypatch.setattr(storage, "SupabaseStorage", FakeStorage)
    monkeypatch.setattr(instagram, "InstagramPublisher", FakePublisher)
    monkeypatch.setattr(preflight.shutil, "which", lambda command: "/usr/bin/ffmpeg" if command == "ffmpeg" else None)

    report = run_preflight(replace(_live_settings(), publish_format="reel"), remote=True)
    checks = {item["name"]: item["status"] for item in report["checks"]}
    assert checks["reel_renderer"] == "unavailable"
    assert report["preflight_passed"] is False
    assert report["ready_for_test_publish"] is False
