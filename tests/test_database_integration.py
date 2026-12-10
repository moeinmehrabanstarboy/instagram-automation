import os
import uuid
from pathlib import Path

import pytest

from instagram_automation.database import DatabaseError, PostgresStore
from instagram_automation.migrations import MigrationError
from instagram_automation.models import ContentPackage

DATABASE_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="TEST_DATABASE_URL is not configured")


def test_postgres_schema_checkpoints_and_content_persistence(tmp_path: Path):
    store = PostgresStore(DATABASE_URL or "")
    migrations_dir = Path(__file__).resolve().parents[1] / "migrations"
    migration_file = migrations_dir / "001_initial_schema.sql"
    initial_status = store.migration_status(migrations_dir)
    assert initial_status == {
        "applied": 0,
        "pending": [\n            {"version": "001", "name": "001_initial_schema.sql"},\n            {"version": "002", "name": "002_index_foreign_keys.sql"},\n        ],
        "up_to_date": False,
    }
    with store.connection() as conn:
        table = conn.execute(
            "SELECT to_regclass('public.schema_migrations') AS table_name"
        ).fetchone()["table_name"]
        assert table is None

    # Existing app tables without a recorded baseline must never be auto-adopted.
    with store.connection() as conn:
        conn.execute("CREATE TABLE sources (id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO sources(id) VALUES (7)")
    with pytest.raises(MigrationError, match="refusing automatic baseline adoption"):
        store.migration_status(migrations_dir)
    with pytest.raises(MigrationError, match="refusing automatic baseline adoption"):
        store.migrate(migrations_dir)
    with store.connection() as conn:
        assert conn.execute(
            "SELECT id FROM sources"
        ).fetchone()["id"] == 7
        assert conn.execute(
            "SELECT to_regclass('public.schema_migrations') AS table_name"
        ).fetchone()["table_name"] is None
        conn.execute("DROP TABLE sources")

    broken_dir = tmp_path / "broken-migrations"
    broken_dir.mkdir()
    (broken_dir / "001_create_probe.sql").write_text(
        "CREATE TABLE migration_rollback_probe (id INTEGER);\n", encoding="utf-8"
    )
    (broken_dir / "002_invalid.sql").write_text("THIS IS NOT VALID SQL;\n", encoding="utf-8")
    with pytest.raises(DatabaseError):
        store.migrate(broken_dir)
    with store.connection() as conn:
        assert conn.execute(
            "SELECT to_regclass('public.migration_rollback_probe') AS table_name"
        ).fetchone()["table_name"] is None
        assert conn.execute(
            "SELECT to_regclass('public.schema_migrations') AS table_name"
        ).fetchone()["table_name"] is None

    store.migrate(migrations_dir)
    store.migrate(migrations_dir)  # Re-running an applied migration must be a no-op.
    assert store.migration_status(migrations_dir) == {"applied": 2, "pending": [], "up_to_date": True}
    with store.connection() as conn:
        recorded = conn.execute(
            "SELECT version,name,checksum FROM schema_migrations"
        ).fetchall()
    assert len(recorded) == 2
    assert recorded[0]["version"] == "001"
    assert recorded[0]["name"] == "001_initial_schema.sql"\n    assert recorded[1]["version"] == "002"\n    assert recorded[1]["name"] == "002_index_foreign_keys.sql"
    assert len(recorded[0]["checksum"]) == 64

    changed_copy = migration_file.read_text(encoding="utf-8") + "\n-- changed after application\n"
    changed_migration = tmp_path / "001_initial_schema.sql"
    changed_migration.write_text(changed_copy, encoding="utf-8")
    with pytest.raises(MigrationError, match="differs from the checked-in file"):
        store.migrate(changed_migration)

    with store.connection() as conn:
        security = conn.execute(
            """
            SELECT c.relrowsecurity AS rls_enabled
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = 'schema_migrations'
            """
        ).fetchone()
        assert security["rls_enabled"] is True
        roles = conn.execute(
            "SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')"
        ).fetchall()
        for role in roles:
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                granted = conn.execute(
                    "SELECT has_table_privilege(%s, 'public.schema_migrations', %s) AS granted",
                    (role["rolname"], privilege),
                ).fetchone()["granted"]
                assert granted is False

    run_id = str(uuid.uuid4())
    store.begin_run(run_id)
    assert store.get_run_resume_count(run_id) == 0
    with pytest.raises(DatabaseError, match="already active"):
        store.begin_run(run_id)
    assert store.get_run_resume_count(run_id) == 0
    store.finish_run(run_id, "failed")
    store.begin_run(run_id)
    assert store.get_run_resume_count(run_id) == 1
    store.save_checkpoint(run_id, "discovery", "completed", {"topic": "safe topic"})
    assert store.checkpoint(run_id, "discovery") == {"topic": "safe topic"}
    topic_id = store.save_topic(run_id, "آموزش عمومی امنیت دیجیتال")
    package = ContentPackage(
        topic="آموزش عمومی امنیت دیجیتال",
        title_fa="قبل از کلیک، پیام را بررسی کن",
        caption_fa="این یک کپشن آموزشی برای توضیح روش‌های امن بررسی پیام‌های ناشناس است.",
        caption_en="This educational caption explains safe ways to check unexpected messages online.",
        slides=["اسلاید آموزشی برای پیشگیری از خطرهای رایج اینترنتی" for _ in range(5)],
        reel_script_fa="در این ویدئو روش‌های بررسی پیام‌های غیرمنتظره و محافظت از حساب را مرور می‌کنیم.",
    )
    package.generation_mode = "fallback"
    package.generation_warning = "Test fallback marker"
    content_id = store.save_content(run_id, topic_id, package, "passed", [])
    with store.connection() as conn:
        generation = conn.execute(
            "SELECT generation_mode,generation_warning FROM content_items WHERE id=%s",
            (content_id,),
        ).fetchone()
    assert generation["generation_mode"] == "fallback"
    assert generation["generation_warning"] == "Test fallback marker"
    blocked_run = str(uuid.uuid4())
    store.begin_run(blocked_run)
    blocked_topic = store.save_topic(blocked_run, "موضوع مسدود")
    blocked_content = store.save_content(blocked_run, blocked_topic, package, "blocked", ["privacy"])
    with pytest.raises(DatabaseError, match="safety gate"):
        store.enqueue(blocked_content)

    failed_run = str(uuid.uuid4())
    store.begin_run(failed_run)
    store.set_run_stage(failed_run, "generation")
    assert store.get_run_current_stage(failed_run) == "generation"
    failed_topic = store.save_topic(failed_run, "موضوع ناموفق")
    failed_content = store.save_content(failed_run, failed_topic, package, "passed", [])
    with store.connection() as conn:
        conn.execute("UPDATE content_items SET status='failed' WHERE id=%s", (failed_content,))
    with pytest.raises(DatabaseError, match="new draft"):
        store.enqueue(failed_content)

    queue_id = store.enqueue(content_id)
    assert store.get_queue_status(queue_id) == "queued"
    store.block_content_for_safety(content_id, ["integration test safety block"])
    assert store.get_queue_status(queue_id) == "cancelled"
    with store.connection() as conn:
        blocked_row = conn.execute(
            "SELECT status,safety_status FROM content_items WHERE id=%s", (content_id,)
        ).fetchone()
    assert blocked_row["status"] == "blocked"
    assert blocked_row["safety_status"] == "blocked"

    # A fresh content row is used to exercise the publication state machine below.
    retry_run = str(uuid.uuid4())
    store.begin_run(retry_run)
    retry_topic = store.save_topic(retry_run, "موضوع آزمون صف")
    retry_content = store.save_content(retry_run, retry_topic, package, "passed", [])
    queue_id = store.enqueue(retry_content)
    assert store.get_queue_status(queue_id) == "queued"
    assert store.start_publish_attempt(queue_id) is True
    assert store.get_queue_status(queue_id) == "preparing"
    store.retry_publish_attempt(queue_id, "Integration test safe pre-publish failure")
    assert store.get_queue_status(queue_id) == "queued"
    assert store.start_publish_attempt(queue_id) is True
    store.mark_publish_failed(queue_id, retry_content, "Integration test known pre-publish failure")
    assert store.get_queue_status(queue_id) == "queued"
    with store.connection() as conn:
        attempts_after_safe_failure = conn.execute(
            "SELECT attempts FROM publishing_queue WHERE id=%s", (queue_id,)
        ).fetchone()["attempts"]
    assert attempts_after_safe_failure == 2  # A retry helper must not double-count the claimed attempt.
    assert store.start_publish_attempt(queue_id) is True
    store.mark_publish_processing(queue_id)
    assert store.get_queue_status(queue_id) == "processing"
    store.mark_publish_uncertain(queue_id, retry_content, "Integration test simulated ambiguous response")
    assert store.get_queue_status(queue_id) == "manual_review"
    with store.connection() as conn:
        uncertain_content_status = conn.execute(
            "SELECT status FROM content_items WHERE id=%s", (retry_content,)
        ).fetchone()["status"]
    assert uncertain_content_status == "manual_review"

    published_run = str(uuid.uuid4())
    store.begin_run(published_run)
    published_topic = store.save_topic(published_run, "آموزش دوم")
    published_content = store.save_content(published_run, published_topic, package, "passed", [])
    published_queue = store.enqueue(published_content)
    assert store.start_publish_attempt(published_queue) is True
    store.mark_publish_processing(published_queue)
    store.mark_published(published_queue, published_content, "ig-media-123")
    store.enqueue(published_content)  # A resumed run must not reset a published item to queued.
    with store.connection() as conn:
        published_status = conn.execute(
            "SELECT status FROM content_items WHERE id=%s", (published_content,)
        ).fetchone()["status"]
    assert published_status == "published"
    with pytest.raises(Exception, match="duplicate completion rejected"):
        store.mark_published(published_queue, published_content, "ig-media-123")
    store.save_analytics("ig-media-123", {"reach": 12.0})
    store.save_analytics("ig-media-123", {"reach": 15.0})
    with store.connection() as conn:
        metric = conn.execute(
            """SELECT content_id,metric_value,count(*) OVER () AS snapshots
               FROM analytics WHERE external_media_id=%s AND metric_name='reach'
               ORDER BY captured_at DESC LIMIT 1""",
            ("ig-media-123",),
        ).fetchone()
    assert str(metric["content_id"]) == published_content
    assert float(metric["metric_value"]) == 15.0
    assert metric["snapshots"] == 1  # Same-hour workflow retries update, not duplicate, the snapshot.

    usage_run = str(uuid.uuid4())
    store.begin_run(usage_run)
    event_key = f"{usage_run}:test:assets"
    store.record_usage_event(usage_run, "supabase_storage", "uploaded_assets", 3, "asset", event_key)
    store.record_usage_event(usage_run, "supabase_storage", "uploaded_assets", 3, "asset", event_key)
    with store.connection() as conn:
        usage = conn.execute(
            "SELECT count(*) AS total FROM usage_events WHERE event_key=%s", (event_key,)
        ).fetchone()
    assert usage["total"] == 1

    store.finish_run(run_id, "completed")
    assert store.get_run_status(run_id) == "completed"
