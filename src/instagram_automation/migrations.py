from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, ContextManager

MIGRATION_TABLE = "schema_migrations"
MIGRATION_LOCK_KEY = 731946205
_FILENAME = re.compile(r"^(?P<version>[0-9]{3,})_[a-z0-9_]+\.sql$")


class MigrationError(RuntimeError):
    """Raised when the local migration set and database history disagree."""


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    checksum: str
    sql: str


def discover_migrations(source: Path) -> list[Migration]:
    """Load one migration file or every ordered SQL migration in a directory."""
    if source.is_file():
        paths = [source]
    elif source.is_dir():
        paths = sorted(source.glob("*.sql"))
    else:
        raise MigrationError("Migration path does not exist")

    migrations: list[Migration] = []
    seen_versions: set[int] = set()
    for path in paths:
        match = _FILENAME.fullmatch(path.name)
        if not match:
            raise MigrationError(f"Invalid migration filename: {path.name}")
        version_number = int(match.group("version"))
        if version_number in seen_versions:
            raise MigrationError(f"Duplicate migration version: {match.group('version')}")
        seen_versions.add(version_number)
        try:
            raw = path.read_bytes()
            decoded = raw.decode("utf-8")
            # Git may check out LF as CRLF on Windows; checksum the portable LF form.
            sql = decoded.replace("\r\n", "\n").replace("\r", "\n")
            raw = sql.encode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise MigrationError(f"Unable to read migration: {path.name}") from exc
        if not sql.strip():
            raise MigrationError(f"Migration is empty: {path.name}")
        migrations.append(Migration(
            version=match.group("version"),
            name=path.name,
            checksum=hashlib.sha256(raw).hexdigest(),
            sql=sql,
        ))

    migrations.sort(key=lambda item: int(item.version))
    if not migrations:
        raise MigrationError("No SQL migrations were found")
    return migrations


def _read_history(connection: Any) -> dict[str, tuple[str, str]]:
    exists = connection.execute(
        "SELECT to_regclass('public.schema_migrations') AS table_name"
    ).fetchone()
    if not exists or not exists["table_name"]:
        return {}
    rows = connection.execute(
        "SELECT version, name, checksum FROM public.schema_migrations ORDER BY version"
    ).fetchall()
    return {
        str(row["version"]): (str(row["name"]), str(row["checksum"]))
        for row in rows
    }


_APPLICATION_TABLES = (
    "sources", "research_topics", "cases", "case_evidence", "content_items",
    "content_versions", "media_assets", "publishing_accounts", "publishing_queue",
    "publishing_logs", "analytics", "automation_runs", "job_checkpoints",
    "automation_errors", "audit_logs", "system_settings", "usage_events",
)


def _existing_application_tables(connection: Any) -> list[str]:
    names = ", ".join(f"'{name}'" for name in _APPLICATION_TABLES)
    rows = connection.execute(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema='public' AND table_type='BASE TABLE' "
        f"AND table_name IN ({names}) ORDER BY table_name"
    ).fetchall()
    return [str(row["table_name"]) for row in rows]


def _pending(migrations: list[Migration], history: dict[str, tuple[str, str]]) -> list[Migration]:
    local = {item.version: item for item in migrations}
    for version, (name, _checksum) in history.items():
        if version not in local:
            raise MigrationError(
                f"Database contains migration {version} ({name}) missing from this checkout"
            )

    pending: list[Migration] = []
    first_pending_seen = False
    for migration in migrations:
        recorded = history.get(migration.version)
        if recorded is None:
            first_pending_seen = True
            pending.append(migration)
            continue
        if first_pending_seen:
            raise MigrationError(
                "Database migration history is not a sequential prefix; "
                f"version {migration.version} is applied after an earlier pending version"
            )
        name, checksum = recorded
        if migration.name != name or migration.checksum != checksum:
            raise MigrationError(
                f"Applied migration {migration.version} differs from the checked-in file; "
                "create a new migration instead of editing an applied migration"
            )
    return pending


def migration_status(
    connection_factory: Callable[[], ContextManager[Any]], source: Path
) -> dict[str, Any]:
    """Read migration state without creating tables or changing the database."""
    migrations = discover_migrations(source)
    with connection_factory() as connection:
        history = _read_history(connection)
        existing_tables = _existing_application_tables(connection) if not history else []
    if existing_tables:
        names = ", ".join(existing_tables)
        raise MigrationError(
            "Existing application tables were found without migration history "
            f"({names}); refusing automatic baseline adoption. Review the live schema "
            "and create an explicit, verified baseline before applying migrations."
        )
    pending = _pending(migrations, history)
    return {
        "applied": len(history),
        "pending": [{"version": item.version, "name": item.name} for item in pending],
        "up_to_date": not pending,
    }


def _secure_migration_history(connection: Any) -> None:
    """Keep internal migration metadata away from Supabase public API roles."""
    connection.execute(
        "ALTER TABLE public.schema_migrations ENABLE ROW LEVEL SECURITY"
    )
    connection.execute(
        "REVOKE ALL ON TABLE public.schema_migrations FROM PUBLIC"
    )
    # Supabase roles are absent in a plain PostgreSQL CI service, so revoke
    # conditionally rather than requiring Supabase roles in local/test PostgreSQL.
    connection.execute(
        """
        DO $migration_history_security$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                EXECUTE 'REVOKE ALL ON TABLE public.schema_migrations FROM anon';
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                EXECUTE 'REVOKE ALL ON TABLE public.schema_migrations FROM authenticated';
            END IF;
        END;
        $migration_history_security$;
        """
    )


def apply_migrations(
    connection_factory: Callable[[], ContextManager[Any]], source: Path
) -> dict[str, Any]:
    """Apply pending migrations atomically under a transaction-scoped advisory lock."""
    migrations = discover_migrations(source)
    applied_now: list[str] = []
    with connection_factory() as connection:
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK_KEY,))
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS public.schema_migrations (
                version TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                checksum TEXT NOT NULL CHECK (checksum ~ '^[0-9a-f]{64}$'),
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        _secure_migration_history(connection)
        history = _read_history(connection)
        if not history:
            existing_tables = _existing_application_tables(connection)
            if existing_tables:
                names = ", ".join(existing_tables)
                raise MigrationError(
                    "Existing application tables were found without migration history "
                    f"({names}); refusing automatic baseline adoption. Review the live schema "
                    "and create an explicit, verified baseline before applying migrations."
                )
        pending = _pending(migrations, history)
        for migration in pending:
            # prepare=False keeps PostgreSQL's simple-query handling for multi-statement SQL files.
            connection.execute(migration.sql, prepare=False)
            connection.execute(
                """
                INSERT INTO public.schema_migrations(version, name, checksum)
                VALUES (%s, %s, %s)
                """,
                (migration.version, migration.name, migration.checksum),
            )
            applied_now.append(migration.name)

    return {"applied": applied_now, "up_to_date": not applied_now}
