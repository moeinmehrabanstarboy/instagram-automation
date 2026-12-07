from __future__ import annotations

import hashlib

import pytest

from scripts import backup_tool


def test_database_connection_env_requires_tls_and_hides_password_from_command_args():
    env = backup_tool._database_connection_env(
        "postgresql://backup-user:secret%40pass@db.example.test:5432/truthtrail?sslmode=require"
    )
    assert env["PGHOST"] == "db.example.test"
    assert env["PGDATABASE"] == "truthtrail"
    assert env["PGPASSWORD"] == "secret@pass"
    assert env["PGSSLMODE"] == "require"


def test_database_connection_env_rejects_non_tls():
    with pytest.raises(backup_tool.BackupError, match="TLS"):
        backup_tool._database_connection_env(
            "postgresql://backup-user:secret@db.example.test:5432/truthtrail"
        )


def test_supabase_url_rejects_custom_port(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co:8443")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "not-a-real-key")
    with pytest.raises(backup_tool.BackupError, match="HTTPS"):
        backup_tool._supabase_settings()


def test_supabase_bucket_must_be_explicitly_private(monkeypatch):
    monkeypatch.setattr(backup_tool, "_request_supabase", lambda *_args, **_kwargs: b'{"public":true}')
    with pytest.raises(backup_tool.BackupError, match="private"):
        backup_tool._assert_private_bucket("https://project.supabase.co", "private-backups", "key")


def test_checksum_mismatch_is_rejected_before_decryption(tmp_path, monkeypatch):
    encrypted = b"encrypted backup"
    checksum = (hashlib.sha256(b"different file").hexdigest() + "  latest.dump.gpg\n").encode()
    monkeypatch.setattr(
        backup_tool.subprocess,
        "run",
        lambda *_args, **_kwargs: pytest.fail("gpg must not run when checksum mismatches"),
    )
    with pytest.raises(backup_tool.BackupError, match="SHA-256"):
        backup_tool._decrypt_and_verify(encrypted, checksum, "x" * 32, tmp_path)


def test_restore_requires_explicit_empty_target_confirmation(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "example-service-role-key")
    monkeypatch.setenv("BACKUP_ENCRYPTION_PASSPHRASE", "x" * 40)
    monkeypatch.setenv("RESTORE_DATABASE_URL", "postgresql://user:pass@db.example.test/db?sslmode=require")
    monkeypatch.delenv("RESTORE_CONFIRM", raising=False)
    with pytest.raises(backup_tool.BackupError, match="Restore blocked"):
        backup_tool.run("restore")


def test_restore_blocks_same_source_database(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "example-service-role-key")
    monkeypatch.setenv("BACKUP_ENCRYPTION_PASSPHRASE", "x" * 40)
    monkeypatch.setenv("RESTORE_CONFIRM", "I_HAVE_VERIFIED_THE_EMPTY_TARGET")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@db.example.test/db?sslmode=require")
    monkeypatch.setenv("RESTORE_DATABASE_URL", "postgresql://other:otherpass@db.example.test:5432/db?sslmode=require")
    with pytest.raises(backup_tool.BackupError, match="source database"):
        backup_tool.run("restore")


def test_restore_empty_target_guard_rejects_existing_application_tables_without_exposing_credentials(monkeypatch):
    captured = {}

    class Result:
        returncode = 0

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return Result()

    monkeypatch.setattr(backup_tool.subprocess, "run", fake_run)
    target_env = {
        "PGDATABASE": "restore_target",
        "PGHOST": "db.example.test",
        "PGPASSWORD": "sensitive-password",
    }
    backup_tool._assert_empty_target(target_env)
    assert captured["args"][0] == "psql"
    assert "to_regclass" in captured["args"][-1]
    assert "content_items" in captured["args"][-1]
    assert "contains_rows" not in captured["args"][-1]
    assert captured["kwargs"]["env"]["PGPASSWORD"] == "sensitive-password"
    assert "sensitive-password" not in " ".join(captured["args"])
    assert captured["kwargs"]["stdout"] is backup_tool.subprocess.DEVNULL
    assert captured["kwargs"]["stderr"] is backup_tool.subprocess.DEVNULL


def test_restore_empty_target_guard_rejects_existing_or_unverifiable_schema(monkeypatch):
    class Result:
        returncode = 1

    monkeypatch.setattr(backup_tool.subprocess, "run", lambda *_args, **_kwargs: Result())
    with pytest.raises(backup_tool.BackupError, match="application tables"):
        backup_tool._assert_empty_target({"PGDATABASE": "restore_target"})


def test_restore_empty_target_guard_handles_missing_psql(monkeypatch):
    def fail_run(*_args, **_kwargs):
        raise FileNotFoundError("psql unavailable")

    monkeypatch.setattr(backup_tool.subprocess, "run", fail_run)
    with pytest.raises(backup_tool.BackupError, match="verify"):
        backup_tool._assert_empty_target({"PGDATABASE": "restore_target"})


def test_database_cli_environment_does_not_inherit_other_application_secrets(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://source:secret@source.example/db?sslmode=require")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "supabase-secret")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-secret")
    monkeypatch.setenv("PATH", "/usr/bin")
    env = backup_tool._database_connection_env(
        "postgresql://target-user:target-secret@target.example/restore?sslmode=require"
    )
    assert env["PGPASSWORD"] == "target-secret"
    assert "DATABASE_URL" not in env
    assert "SUPABASE_SERVICE_ROLE_KEY" not in env
    assert "GEMINI_API_KEY" not in env
    assert env["PATH"] == "/usr/bin"


def test_backup_tool_subprocess_environment_is_minimal(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://secret")
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "instagram-secret")
    monkeypatch.setenv("PATH", "/usr/bin")
    env = backup_tool._safe_subprocess_environment()
    assert env == {"PATH": "/usr/bin"}


def test_latest_backup_manifest_accepts_only_timestamped_safe_snapshot(monkeypatch):
    import json

    encrypted = "snapshots/backup-20261205T081700Z-123456789-1.dump.gpg"
    payload = {
        "schema_version": 1,
        "encrypted_object": encrypted,
        "checksum_object": encrypted + ".sha256",
        "created_at": "2026-12-05T08:17:00+00:00",
    }
    monkeypatch.setattr(
        backup_tool, "_request_supabase",
        lambda *_args, **_kwargs: json.dumps(payload).encode("utf-8"),
    )
    result = backup_tool._latest_backup_manifest(
        "https://project.supabase.co", "private-backups", "service-key"
    )
    assert result["encrypted_object"] == encrypted
    assert result["checksum_object"] == encrypted + ".sha256"


def test_latest_backup_manifest_rejects_path_traversal_and_bad_timestamp(monkeypatch):
    import json

    payload = {
        "schema_version": 1,
        "encrypted_object": "snapshots/../../database.dump.gpg",
        "checksum_object": "snapshots/../../database.dump.gpg.sha256",
        "created_at": "not-a-date",
    }
    monkeypatch.setattr(
        backup_tool, "_request_supabase",
        lambda *_args, **_kwargs: json.dumps(payload).encode("utf-8"),
    )
    with pytest.raises(backup_tool.BackupError, match="object reference"):
        backup_tool._latest_backup_manifest(
            "https://project.supabase.co", "private-backups", "service-key"
        )

    
def test_restore_uses_single_transaction_after_empty_target_check(tmp_path, monkeypatch):
    captured = {}

    class Result:
        returncode = 0

    monkeypatch.setattr(backup_tool, "_supabase_settings", lambda: ("https://project.supabase.co", "private", "key"))
    monkeypatch.setattr(backup_tool, "_assert_private_bucket", lambda *_args: None)
    monkeypatch.setattr(backup_tool, "_latest_backup_manifest", lambda *_args: {
        "encrypted_object": "snapshots/backup-20261205T081700Z-123456789-1.dump.gpg",
        "checksum_object": "snapshots/backup-20261205T081700Z-123456789-1.dump.gpg.sha256",
        "created_at": "2026-12-05T08:17:00+00:00",
    })
    monkeypatch.setattr(backup_tool, "_download_object", lambda *_args: b"encrypted")
    monkeypatch.setattr(backup_tool, "_request_supabase", lambda *_args, **_kwargs: b"checksum")
    monkeypatch.setattr(backup_tool, "_decrypt_and_verify", lambda *_args: tmp_path / "verified.dump")
    monkeypatch.setattr(backup_tool, "_assert_empty_target", lambda _env: captured.setdefault("empty_checked", True))

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return Result()

    monkeypatch.setattr(backup_tool.subprocess, "run", fake_run)
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "service-key")
    monkeypatch.setenv("BACKUP_ENCRYPTION_PASSPHRASE", "x" * 40)
    monkeypatch.setenv("RESTORE_CONFIRM", "I_HAVE_VERIFIED_THE_EMPTY_TARGET")
    monkeypatch.setenv("DATABASE_URL", "postgresql://source:secret@source.example/db?sslmode=require")
    monkeypatch.setenv("RESTORE_DATABASE_URL", "postgresql://target:secret@target.example/restore?sslmode=require")

    assert backup_tool.run("restore") == 0
    assert captured["empty_checked"] is True
    assert captured["args"][0] == "pg_restore"
    assert "--single-transaction" in captured["args"]
    assert "--exit-on-error" in captured["args"]
