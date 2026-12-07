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
    (tmp_path / "001_empty.sql").write_text("  \n", encoding="utf-8")
    with pytest.raises(MigrationError, match="Migration is empty"):
        discover_migrations(tmp_path)



def test_applied_history_must_be_a_sequential_prefix():
    migrations = [
        Migration("001", "001_first.sql", "a" * 64, "SELECT 1;"),
        Migration("002", "002_second.sql", "b" * 64, "SELECT 2;"),
    ]
    history = {"002": ("002_second.sql", "b" * 64)}
    with pytest.raises(MigrationError, match="not a sequential prefix"):
        _pending(migrations, history)
