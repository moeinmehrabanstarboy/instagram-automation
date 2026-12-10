from pathlib import Path

import pytest

from instagram_automation.migrations import Migration, MigrationError, _pending, discover_migrations


def test_discover_migrations_sorts_by_numeric_version(tmp_path: Path):
    (tmp_path / "010_add_indexes.sql").write_text("SELECT 10;", encoding="utf-8")
    (tmp_path / "002_add_tables.sql").write_text("SELECT 2;", encoding="utf-8")
    migrations = discover_migrations(tmp_path)
    assert [item.version for item in migrations] == ["002", "010"]
    assert migrations[0].name == "002_add_tables.sql"
    assert len(migrations[0].checksum) == 64


def test_discover_migrations_rejects_duplicate_versions(tmp_path: Path):
    (tmp_path / "001_initial.sql").write_text("SELECT 1;", encoding="utf-8")
    (tmp_path / "001_second.sql").write_text("SELECT 2;", encoding="utf-8")
    with pytest.raises(MigrationError, match="Duplicate migration version"):
        discover_migrations(tmp_path)


def test_discover_migrations_rejects_unversioned_sql(tmp_path: Path):
    (tmp_path / "initial_schema.sql").write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(MigrationError, match="Invalid migration filename"):
        discover_migrations(tmp_path)


def test_discover_migrations_rejects_empty_file(tmp_path: Path):
    (tmp_path / "001_empty.sql").write_text("  \\n", encoding="utf-8")
    with pytest.raises(MigrationError, match="Migration is empty"):
        discover_migrations(tmp_path)


def test_migration_history_is_private_to_supabase_api_roles():
    from instagram_automation.migrations import _secure_migration_history

    class RecordingConnection:
        def __init__(self):
            self.statements = []

        def execute(self, statement, params=None):
            self.statements.append(" ".join(statement.split()))
            return self

    connection = RecordingConnection()
    _secure_migration_history(connection)
    combined = " ".join(connection.statements)
    assert "ALTER TABLE public.schema_migrations ENABLE ROW LEVEL SECURITY" in combined
    assert "REVOKE ALL ON TABLE public.schema_migrations FROM PUBLIC" in combined
    assert "rolname = 'anon'" in combined
    assert "rolname = 'authenticated'" in combined
    assert "FROM anon" in combined
    assert "FROM authenticated" in combined


def test_applied_history_must_be_a_sequential_prefix():
    migrations = [
        Migration("001", "001_first.sql", "a" * 64, "SELECT 1;"),
        Migration("002", "002_second.sql", "b" * 64, "SELECT 2;"),
    ]
    history = {"002": ("002_second.sql", "b" * 64)}
    with pytest.raises(MigrationError, match="not a sequential prefix"):
        _pending(migrations, history)


def test_checksum_is_stable_across_windows_and_unix_line_endings(tmp_path: Path):
    unix_dir = tmp_path / "unix"
    windows_dir = tmp_path / "windows"
    unix_dir.mkdir()
    windows_dir.mkdir()
    sql = "CREATE TABLE example (id INTEGER);\\n"
    (unix_dir / "001_initial.sql").write_bytes(sql.encode("utf-8"))
    (windows_dir / "001_initial.sql").write_bytes(sql.replace("\\n", "\\r\\n").encode("utf-8"))

    unix_migration = discover_migrations(unix_dir)[0]
    windows_migration = discover_migrations(windows_dir)[0]
    assert unix_migration.checksum == windows_migration.checksum
    assert unix_migration.sql == windows_migration.sql


def test_applied_migration_missing_from_checkout_is_rejected():
    migrations = [Migration("001", "001_initial.sql", "a" * 64, "SELECT 1;")]
    history = {"002": ("002_removed.sql", "b" * 64)}
    with pytest.raises(MigrationError, match="missing from this checkout"):
        _pending(migrations, history)


def test_foreign_key_index_migration_covers_all_unindexed_constraints():
    migration = Path(__file__).parents[1] / "migrations" / "002_index_foreign_keys.sql"
    sql = migration.read_text(encoding="utf-8").lower()
    expected = {
        "research_topics_source_id_idx": "research_topics(source_id)",
        "case_evidence_case_id_idx": "case_evidence(case_id)",
        "case_evidence_source_id_idx": "case_evidence(source_id)",
        "content_items_topic_id_idx": "content_items(topic_id)",
        "publishing_logs_content_id_idx": "publishing_logs(content_id)",
        "publishing_logs_queue_id_idx": "publishing_logs(queue_id)",
        "automation_errors_run_id_idx": "automation_errors(run_id)",
        "usage_events_run_id_idx": "usage_events(run_id)",
    }
    for index_name, table_column in expected.items():
        assert f"create index if not exists {index_name}" in sql
        assert f"on {table_column}" in sql
