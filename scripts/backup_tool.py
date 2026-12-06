#!/usr/bin/env python3
"""Verify or restore the encrypted private Supabase PostgreSQL backup."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

MAX_BACKUP_BYTES = 500 * 1024 * 1024
BUCKET_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
SHA256_RE = re.compile(r"^[a-fA-F0-9]{64}$")
BACKUP_OBJECT_RE = re.compile(r"^snapshots/backup-[0-9]{8}T[0-9]{6}Z-[0-9]{1,20}-[0-9]{1,4}\.dump\.gpg$")


class BackupError(RuntimeError):
    pass


class _SameHostHTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, host: str):
        super().__init__()
        self.host = host.lower()

    def redirect_request(self, request, fp, code, message, headers, new_url):
        parsed = urllib.parse.urlsplit(new_url)
        try:
            safe_port = parsed.port in (None, 443)
        except ValueError:
            safe_port = False
        if (
            parsed.scheme != "https"
            or (parsed.hostname or "").lower() != self.host
            or parsed.username
            or parsed.password
            or not safe_port
        ):
            raise BackupError("Backup download redirect was rejected")
        return super().redirect_request(request, fp, code, message, headers, new_url)


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise BackupError(f"Required setting is missing: {name}")
    return value


def _supabase_settings() -> tuple[str, str, str]:
    base = _required("SUPABASE_URL")
    parsed = urllib.parse.urlsplit(base)
    try:
        safe_port = parsed.port in (None, 443)
    except ValueError:
        safe_port = False
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or not safe_port
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise BackupError("SUPABASE_URL must be a plain HTTPS project URL")
    bucket = os.environ.get("SUPABASE_BACKUP_BUCKET", "truth-trail-private-backups").strip()
    if not BUCKET_RE.fullmatch(bucket):
        raise BackupError("SUPABASE_BACKUP_BUCKET has an invalid name")
    key = _required("SUPABASE_SERVICE_ROLE_KEY")
    return base.rstrip("/"), bucket, key


def _request_supabase(base: str, key: str, path: str, *, max_bytes: int = 32_000) -> bytes:
    url = f"{base}/storage/v1/{path.lstrip('/')}"
    parsed = urllib.parse.urlsplit(url)
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {key}", "apikey": key},
        method="GET",
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _SameHostHTTPSRedirect(parsed.hostname or "")
    )
    try:
        with opener.open(request, timeout=30) as response:
            declared = response.headers.get("Content-Length")
            if declared and int(declared) > max_bytes:
                raise BackupError("Supabase response exceeds the configured size limit")
            data = response.read(max_bytes + 1)
    except BackupError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise BackupError("Could not retrieve the private backup from Supabase") from exc
    if len(data) > max_bytes:
        raise BackupError("Supabase response exceeds the configured size limit")
    return data


def _assert_private_bucket(base: str, bucket: str, key: str) -> None:
    payload = _request_supabase(base, key, f"bucket/{urllib.parse.quote(bucket, safe='')}")
    try:
        metadata = json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BackupError("Supabase backup bucket metadata is invalid") from exc
    if not isinstance(metadata, dict) or metadata.get("public") is not False:
        raise BackupError("Backup bucket must exist and be explicitly private")


def _download_object(base: str, bucket: str, key: str, object_name: str) -> bytes:
    if not BACKUP_OBJECT_RE.fullmatch(object_name):
        raise BackupError("Backup object name is invalid")
    return _request_supabase(
        base,
        key,
        f"object/{urllib.parse.quote(bucket, safe='')}/{urllib.parse.quote(object_name, safe='/')}",
        max_bytes=MAX_BACKUP_BYTES,
    )


def _latest_backup_manifest(base: str, bucket: str, key: str) -> dict[str, str]:
    raw = _request_supabase(
        base, key,
        f"object/{urllib.parse.quote(bucket, safe='')}/latest.json",
        max_bytes=16_384,
    )
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BackupError("Latest backup manifest is malformed") from exc
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise BackupError("Latest backup manifest has an unsupported schema")
    encrypted_object = value.get("encrypted_object")
    checksum_object = value.get("checksum_object")
    if (
        not isinstance(encrypted_object, str)
        or not BACKUP_OBJECT_RE.fullmatch(encrypted_object)
        or not isinstance(checksum_object, str)
        or checksum_object != encrypted_object + ".sha256"
    ):
        raise BackupError("Latest backup manifest contains an invalid object reference")
    created_at = value.get("created_at")
    if not isinstance(created_at, str) or len(created_at) > 40:
        raise BackupError("Latest backup manifest timestamp is invalid")
    try:
        parsed_created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise BackupError("Latest backup manifest timestamp is invalid") from exc
    if parsed_created_at.tzinfo is None:
        raise BackupError("Latest backup manifest timestamp must include a timezone")
    return {
        "encrypted_object": encrypted_object,
        "checksum_object": checksum_object,
        "created_at": created_at,
    }


def _safe_subprocess_environment() -> dict[str, str]:
    """Keep OS/runtime variables but do not inherit application/API credentials."""
    allowed = {
        "PATH", "TMPDIR", "TEMP", "TMP", "SYSTEMROOT", "WINDIR",
        "GNUPGHOME", "PGSSLROOTCERT", "PGSERVICEFILE",
    }
    return {key: value for key, value in os.environ.items() if key.upper() in allowed}


def _database_connection_env(database_url: str) -> dict[str, str]:
    parsed = urllib.parse.urlsplit(database_url)
    try:
        port = parsed.port
        safe_port = port is None or 1 <= port <= 65535
    except ValueError:
        safe_port = False
    if (
        parsed.scheme not in {"postgres", "postgresql"}
        or not parsed.hostname
        or not parsed.path.strip("/")
        or not parsed.username
        or not parsed.password
        or not safe_port
        or parsed.fragment
    ):
        raise BackupError("Restore target must be a valid PostgreSQL connection URL")
    query = urllib.parse.parse_qs(parsed.query)
    if set(query) - {"sslmode"}:
        raise BackupError("Restore target URL supports only the sslmode query parameter")
    sslmode = query.get("sslmode", [""])[0]
    if sslmode not in {"require", "verify-ca", "verify-full"}:
        raise BackupError("Restore target must require PostgreSQL TLS")
    env = _safe_subprocess_environment()
    env.update(
        {
            "PGHOST": parsed.hostname,
            "PGPORT": str(parsed.port or 5432),
            "PGUSER": urllib.parse.unquote(parsed.username or ""),
            "PGDATABASE": urllib.parse.unquote(parsed.path.lstrip("/")),
            "PGSSLMODE": sslmode,
            "PGCONNECT_TIMEOUT": "15",
        }
    )
    if parsed.password is not None:
        env["PGPASSWORD"] = urllib.parse.unquote(parsed.password)
    return env


def _assert_empty_target(target_env: dict[str, str]) -> None:
    """Refuse restore when any existing application table already contains rows."""
    application_tables = [
        "sources", "research_topics", "cases", "case_evidence", "content_items",
        "content_versions", "media_assets", "publishing_accounts", "publishing_queue",
        "publishing_logs", "analytics", "automation_runs", "job_checkpoints",
        "automation_errors", "usage_events", "audit_logs", "system_settings",
    ]
    table_array = ", ".join("'" + name + "'" for name in application_tables)
    sql = f"""DO $restore_guard$
DECLARE
    table_name TEXT;
    contains_rows BOOLEAN;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[{table_array}] LOOP
        IF to_regclass(format('%I.%I', 'public', table_name)) IS NOT NULL THEN
            EXECUTE format('SELECT EXISTS (SELECT 1 FROM %I.%I LIMIT 1)', 'public', table_name)
                INTO contains_rows;
            IF contains_rows THEN
                RAISE EXCEPTION 'Restore target contains application data';
            END IF;
        END IF;
    END LOOP;
END
$restore_guard$;"""
    try:
        result = subprocess.run(
            ["psql", "--no-psqlrc", "--set", "ON_ERROR_STOP=1", "--dbname", target_env["PGDATABASE"], "--command", sql],
            env=target_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BackupError("Could not verify that the restore target is empty") from exc
    if result.returncode != 0:
        raise BackupError("Restore target is not empty or its emptiness could not be verified")


def _decrypt_and_verify(encrypted: bytes, checksum_text: bytes, passphrase: str, workdir: Path) -> Path:
    parts = checksum_text.decode("ascii", errors="strict").strip().split()
    if not parts or not SHA256_RE.fullmatch(parts[0]):
        raise BackupError("Backup checksum file is malformed")
    if hashlib.sha256(encrypted).hexdigest().lower() != parts[0].lower():
        raise BackupError("Encrypted backup SHA-256 verification failed")

    encrypted_path = workdir / "latest.dump.gpg"
    dump_path = workdir / "latest.dump"
    encrypted_path.write_bytes(encrypted)
    encrypted_path.chmod(0o600)
    result = subprocess.run(
        [
            "gpg", "--batch", "--yes", "--pinentry-mode", "loopback",
            "--passphrase-fd", "0", "--output", str(dump_path), "--decrypt", str(encrypted_path),
        ],
        input=(passphrase + "\n").encode("utf-8"),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=_safe_subprocess_environment(),
        check=False,
        timeout=120,
    )
    if result.returncode != 0 or not dump_path.is_file() or dump_path.stat().st_size == 0:
        raise BackupError("GPG could not decrypt the backup; check the passphrase and file")
    dump_path.chmod(0o600)
    listing = subprocess.run(
        ["pg_restore", "--list", str(dump_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=_safe_subprocess_environment(),
        check=False,
        timeout=60,
    )
    if listing.returncode != 0:
        raise BackupError("Decrypted file is not a valid PostgreSQL custom-format dump")
    return dump_path


def run(mode: str) -> int:
    if mode not in {"verify", "restore"}:
        raise BackupError("Usage: python scripts/backup_tool.py verify|restore")
    base, bucket, key = _supabase_settings()
    passphrase = _required("BACKUP_ENCRYPTION_PASSPHRASE")
    if len(passphrase) < 32:
        raise BackupError("BACKUP_ENCRYPTION_PASSPHRASE must contain at least 32 characters")
    if mode == "restore":
        if os.environ.get("RESTORE_CONFIRM") != "I_HAVE_VERIFIED_THE_EMPTY_TARGET":
            raise BackupError("Restore blocked: set RESTORE_CONFIRM only after verifying an empty target database")
        source_env = _database_connection_env(_required("DATABASE_URL"))
        target_env = _database_connection_env(_required("RESTORE_DATABASE_URL"))
        source_identity = (source_env["PGHOST"].lower(), source_env["PGPORT"], source_env["PGDATABASE"])
        target_identity = (target_env["PGHOST"].lower(), target_env["PGPORT"], target_env["PGDATABASE"])
        if source_identity == target_identity:
            raise BackupError("Restore blocked: target database is the source database")
    _assert_private_bucket(base, bucket, key)
    manifest = _latest_backup_manifest(base, bucket, key)
    encrypted = _download_object(base, bucket, key, manifest["encrypted_object"])
    checksum = _request_supabase(
        base, key,
        f"object/{urllib.parse.quote(bucket, safe='')}/{urllib.parse.quote(manifest['checksum_object'], safe='/')}",
        max_bytes=1024,
    )
    with tempfile.TemporaryDirectory(prefix="truth-trail-restore-") as temp:
        workdir = Path(temp)
        os.chmod(workdir, 0o700)
        dump_path = _decrypt_and_verify(encrypted, checksum, passphrase, workdir)
        if mode == "restore":
            _assert_empty_target(target_env)
            restored = subprocess.run(
                [
                    "pg_restore", "--exit-on-error", "--no-owner", "--no-acl",
                    "--dbname", target_env["PGDATABASE"], str(dump_path),
                ],
                env=target_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=900,
            )
            if restored.returncode != 0:
                raise BackupError("PostgreSQL restore failed; inspect the target database and rerun safely")
    print("Backup verification successful." if mode == "verify" else "Database restore completed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run(sys.argv[1] if len(sys.argv) == 2 else ""))
    except (BackupError, subprocess.TimeoutExpired, UnicodeError) as exc:
        message = str(exc) if isinstance(exc, BackupError) else "Backup utility timed out or received invalid data"
        print(f"ERROR: {message}", file=sys.stderr)
        sys.exit(1)
