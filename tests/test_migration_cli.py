import sys
from types import SimpleNamespace

import pytest

from instagram_automation import cli


def test_migrate_command_defaults_to_read_only_status(monkeypatch, capsys):
    class FakeStore:
        def __init__(self, _database_url):
            pass

        def migration_status(self, migration_path):
            assert migration_path.name == "migrations"
            return {"applied": 0, "pending": [], "up_to_date": True}

        def migrate(self, _migration_path):
            raise AssertionError("Default migrate command must not apply SQL")

    monkeypatch.setattr(cli.Settings, "from_env", lambda: SimpleNamespace(database_url="test"))
    monkeypatch.setattr(cli, "PostgresStore", FakeStore)
    monkeypatch.setattr(sys, "argv", ["truth-trail", "migrate"])

    assert cli.main() == 0
    assert '"up_to_date": true' in capsys.readouterr().out


def test_migrate_apply_is_rejected_outside_guarded_github_actions(monkeypatch):
    monkeypatch.setattr(cli.Settings, "from_env", lambda: SimpleNamespace(database_url="test"))
    monkeypatch.setattr(sys, "argv", ["truth-trail", "migrate", "--apply"])
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_REF", raising=False)
    monkeypatch.delenv("MIGRATION_APPLY_APPROVED", raising=False)

    def unexpected_store(_database_url):
        pytest.fail("The database must not be opened before the apply guard passes")

    monkeypatch.setattr(cli, "PostgresStore", unexpected_store)
    with pytest.raises(RuntimeError, match="verified GitHub Actions main-branch workflow"):
        cli.main()


def test_migrate_apply_requires_all_three_github_guards(monkeypatch):
    monkeypatch.setattr(cli.Settings, "from_env", lambda: SimpleNamespace(database_url="test"))
    monkeypatch.setattr(sys, "argv", ["truth-trail", "migrate", "--apply"])
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("MIGRATION_APPLY_APPROVED", "false")

    def unexpected_store(_database_url):
        pytest.fail("The database must not be opened without explicit workflow approval")

    monkeypatch.setattr(cli, "PostgresStore", unexpected_store)
    with pytest.raises(RuntimeError, match="verified GitHub Actions main-branch workflow"):
        cli.main()


def test_migrate_apply_uses_authorized_database_path(monkeypatch, capsys):
    class FakeStore:
        def __init__(self, database_url):
            assert database_url == "test"

        def migrate(self, migration_path):
            assert migration_path.name == "migrations"
            return {"applied": ["001_initial_schema.sql"], "up_to_date": False}

    monkeypatch.setattr(cli.Settings, "from_env", lambda: SimpleNamespace(database_url="test"))
    monkeypatch.setattr(cli, "PostgresStore", FakeStore)
    monkeypatch.setattr(sys, "argv", ["truth-trail", "migrate", "--apply"])
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("MIGRATION_APPLY_APPROVED", "true")

    assert cli.main() == 0
    assert '"001_initial_schema.sql"' in capsys.readouterr().out



def test_legacy_migration_script_entrypoint_is_read_only():
    script = (
        __import__("pathlib").Path(__file__).resolve().parents[1]
        / "scripts"
        / "migrate.py"
    ).read_text(encoding="utf-8")
    assert 'main(["migrate"])' in script
    assert "--apply" not in script
