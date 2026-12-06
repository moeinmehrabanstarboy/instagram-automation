from instagram_automation.config import Settings
from instagram_automation.recovery import recover_pending


def test_recovery_is_a_noop_without_database():
    result = recover_pending(Settings())
    assert result == {"status": "skipped_no_database", "resumed": False}


def test_recovery_pauses_before_upload_when_publish_is_disabled(monkeypatch):
    from instagram_automation import recovery

    class FakeStore:
        def __init__(self, _database_url):
            self.paused = None

        def get_resumable_run(self, _limit, *, include_paused):
            assert include_paused is False
            return "11111111-1111-4111-8111-111111111111"

        def get_run_current_stage(self, _run_id):
            return "publishing"

        def finish_run(self, run_id, status, error):
            self.paused = (run_id, status, error)

    fake = FakeStore("postgresql://db.example.test/postgres?sslmode=require")
    monkeypatch.setattr(recovery, "PostgresStore", lambda _url: fake)
    result = recovery.recover_pending(Settings(
        database_url="postgresql://user:pass@db.example.test/postgres?sslmode=require",
        publish_enabled=False,
        dry_run=True,
    ))
    assert result["status"] == "waiting_for_publish_configuration"
    assert fake.paused[1] == "paused"
