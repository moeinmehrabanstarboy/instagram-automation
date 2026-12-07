from __future__ import annotations

import json
import math
import re
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from instagram_automation.migrations import apply_migrations
from instagram_automation.migrations import migration_status as get_migration_status
from instagram_automation.models import ContentPackage, SourceItem


class DatabaseError(RuntimeError):
    pass


class PostgresStore:
    def __init__(self, database_url: str):
        if not database_url:
            raise DatabaseError("DATABASE_URL is not configured")
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise DatabaseError("Install project dependencies: pip install -e .") from exc
        self._psycopg = psycopg
        self._dict_row = dict_row
        self.database_url = database_url

    @contextmanager
    def connection(self) -> Iterator[Any]:
        try:
            with self._psycopg.connect(self.database_url, row_factory=self._dict_row) as conn:
                yield conn
        except self._psycopg.Error as exc:
            raise DatabaseError(f"PostgreSQL operation failed: {type(exc).__name__}") from exc

    @staticmethod
    def _audit(conn: Any, action: str, entity_type: str, entity_id: str | None = None,
               metadata: dict[str, Any] | None = None) -> None:
        conn.execute(
            """INSERT INTO audit_logs(actor,action,entity_type,entity_id,metadata)
               VALUES ('system',%s,%s,%s,%s::jsonb)""",
            (action, entity_type, entity_id, json.dumps(metadata or {}, ensure_ascii=False)),
        )

    def migrate(self, migration_path: Path) -> dict[str, Any]:
        return apply_migrations(self.connection, migration_path)

    def migration_status(self, migration_path: Path) -> dict[str, Any]:
        return get_migration_status(self.connection, migration_path)

    def ping(self) -> bool:
        """Verify database connectivity without returning connection details."""
        with self.connection() as conn:
            row = conn.execute("SELECT 1 AS healthy").fetchone()
        return bool(row and row["healthy"] == 1)

    def schema_ready(self) -> bool:
        required_columns = {
            "sources": {"id", "url", "title", "publisher"},
            "research_topics": {"id", "run_id", "topic", "source_id"},
            "cases": {"id", "case_ref", "status", "public_identity_allowed"},
            "case_evidence": {"id", "case_id", "source_id", "verification_status"},
            "content_items": {"id", "run_id", "safety_status", "status", "slides"},
            "content_versions": {"id", "content_id", "version", "payload"},
            "media_assets": {"id", "content_id", "storage_path", "checksum_sha256"},
            "publishing_accounts": {"id", "external_account_id", "active"},
            "publishing_queue": {"id", "content_id", "status", "attempts", "max_attempts"},
            "publishing_logs": {"id", "queue_id", "content_id", "external_media_id", "status"},
            "analytics": {"content_id", "external_media_id", "metric_name", "metric_value", "captured_at"},
            "automation_runs": {"id", "run_key", "status", "resume_count", "max_resume_count"},
            "job_checkpoints": {"id", "run_id", "stage", "status", "result"},
            "automation_errors": {"id", "run_id", "stage", "error_type"},
            "audit_logs": {"id", "action", "entity_type", "metadata"},
            "system_settings": {"key", "value", "is_secret"},
            "usage_events": {"id", "run_id", "service", "metric", "quantity", "unit", "event_key"},
        }
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT table_name,column_name FROM information_schema.columns "
                "WHERE table_schema='public'"
            ).fetchall()
        present: dict[str, set[str]] = {}
        for row in rows:
            present.setdefault(str(row["table_name"]), set()).add(str(row["column_name"]))
        return all(columns.issubset(present.get(table, set())) for table, columns in required_columns.items())

    def get_run_status(self, run_id: str) -> str | None:
        with self.connection() as conn:
            row = conn.execute("SELECT status FROM automation_runs WHERE id=%s", (run_id,)).fetchone()
        return str(row["status"]) if row else None

    def get_run_resume_count(self, run_id: str) -> int:
        with self.connection() as conn:
            row = conn.execute("SELECT resume_count FROM automation_runs WHERE id=%s", (run_id,)).fetchone()
        return int(row["resume_count"]) if row else 0

    def get_run_current_stage(self, run_id: str) -> str | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT current_stage FROM automation_runs WHERE id=%s", (run_id,)
            ).fetchone()
        return str(row["current_stage"]) if row else None

    def get_resumable_run(
        self, configured_max_resume_count: int | None = None, *, include_paused: bool = True
    ) -> str | None:
        if configured_max_resume_count is not None and not 1 <= configured_max_resume_count <= 10:
            raise ValueError("configured_max_resume_count must be between 1 and 10")
        statuses = "status IN ('failed','paused')" if include_paused else "status='failed'"
        eligible = f"""resume_count < max_resume_count
                    AND ({statuses}
                     OR (status='running' AND updated_at < now() - interval '10 minutes'))"""
        params: tuple[int, ...] = ()
        if configured_max_resume_count is not None:
            eligible += " AND resume_count < %s"
            params = (configured_max_resume_count,)
        # Claim under row lock so concurrent workers cannot select the same run.
        query = f"""WITH candidate AS (
                       SELECT id FROM automation_runs
                       WHERE {eligible}
                       ORDER BY updated_at DESC LIMIT 1
                       FOR UPDATE SKIP LOCKED
                    )
                    UPDATE automation_runs AS run
                    SET status='running', resume_count=run.resume_count+1,
                        error_summary=NULL, updated_at=now()
                    FROM candidate WHERE run.id=candidate.id
                    RETURNING run.id"""
        with self.connection() as conn:
            row = conn.execute(query, params).fetchone()
        return str(row["id"]) if row else None

    def begin_run(self, run_id: str | None = None, max_resume_count: int = 5) -> str:
        identifier = run_id or str(uuid.uuid4())
        run_key = identifier
        if isinstance(max_resume_count, bool) or not 1 <= max_resume_count <= 10:
            raise ValueError("max_resume_count must be between 1 and 10")
        with self.connection() as conn:
            row = conn.execute(
                """INSERT INTO automation_runs(id, run_key, status, current_stage, max_resume_count)
                   VALUES (%s, %s, 'running', 'initializing', %s)
                   ON CONFLICT (id) DO UPDATE SET
                     status='running',
                     resume_count=automation_runs.resume_count+1,
                     max_resume_count=EXCLUDED.max_resume_count,
                     error_summary=NULL, updated_at=now()
                   WHERE automation_runs.status IN ('failed','paused')
                      OR (automation_runs.status='running'
                          AND automation_runs.updated_at < now() - interval '10 minutes')
                   RETURNING id""",
                (identifier, run_key, max_resume_count),
            ).fetchone()
            if row is None:
                raise DatabaseError("Automation run is already active or has a terminal status")
            self._audit(conn, "automation.run_started", "automation_run", identifier)
        return identifier

    def set_run_stage(self, run_id: str, stage: str) -> None:
        allowed_stages = {
            "discovery", "generation", "persistence", "rendering", "upload", "publishing"
        }
        if stage not in allowed_stages:
            raise ValueError("Unknown automation stage")
        with self.connection() as conn:
            cursor = conn.execute(
                "UPDATE automation_runs SET current_stage=%s,updated_at=now() WHERE id=%s AND status='running'",
                (stage, run_id),
            )
            if cursor.rowcount != 1:
                raise DatabaseError("Automation run is not active; stage transition rejected")

    def checkpoint(self, run_id: str, stage: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT status, result FROM job_checkpoints WHERE run_id=%s AND stage=%s",
                (run_id, stage),
            ).fetchone()
        if row and row["status"] == "completed":
            return row["result"]
        return None

    def save_checkpoint(self, run_id: str, stage: str, status: str, result: dict[str, Any] | None = None) -> None:
        with self.connection() as conn:
            conn.execute(
                """INSERT INTO job_checkpoints(run_id, stage, status, result)
                   VALUES (%s, %s, %s, %s::jsonb)
                   ON CONFLICT(run_id, stage) DO UPDATE
                   SET status=EXCLUDED.status, result=EXCLUDED.result, updated_at=now()""",
                (run_id, stage, status, json.dumps(result or {}, ensure_ascii=False)),
            )
            conn.execute(
                "UPDATE automation_runs SET current_stage=%s, updated_at=now() WHERE id=%s",
                (stage, run_id),
            )

    def finish_run(self, run_id: str, status: str, error: str | None = None) -> None:
        with self.connection() as conn:
            conn.execute(
                """UPDATE automation_runs SET status=%s, error_summary=%s,
                   finished_at=CASE WHEN %s IN ('completed','failed') THEN now() ELSE NULL END,
                   updated_at=now() WHERE id=%s""",
                (status, error, status, run_id),
            )
            self._audit(conn, "automation.run_finished", "automation_run", run_id, {
                "status": status, "has_error": bool(error)
            })

    def save_sources(self, sources: list[SourceItem]) -> None:
        with self.connection() as conn:
            for source in sources:
                conn.execute(
                    """INSERT INTO sources(url,title,publisher,excerpt,published_at)
                       VALUES (%s,%s,%s,%s,%s) ON CONFLICT(url) DO UPDATE SET
                         title=EXCLUDED.title,publisher=EXCLUDED.publisher,excerpt=EXCLUDED.excerpt,
                         published_at=EXCLUDED.published_at""",
                    (source.url, source.title, source.publisher, source.excerpt, source.published_at),
                )
            self._audit(conn, "research.sources_collected", "source_collection", None, {
                "count": len(sources)
            })

    def save_topic(self, run_id: str, topic: str, source_url: str | None = None) -> str:
        with self.connection() as conn:
            row = conn.execute(
                """INSERT INTO research_topics(run_id,topic,source_id,status)
                   VALUES (%s,%s,(SELECT id FROM sources WHERE url=%s),'completed')
                   ON CONFLICT(run_id) DO UPDATE SET updated_at=now() RETURNING id""",
                (run_id, topic, source_url),
            ).fetchone()
            self._audit(conn, "research.topic_created", "research_topic", str(row["id"]))
        return str(row["id"])

    def save_content(
        self, run_id: str, topic_id: str | None, package: ContentPackage,
        safety_status: str, reasons: list[str]
    ) -> str:
        content_id = str(uuid.uuid4())
        with self.connection() as conn:
            conn.execute(
                """INSERT INTO content_items
                   (id,run_id,topic_id,content_type,title_fa,caption_fa,caption_en,reel_script_fa,slides,
                    hashtags_fa,hashtags_en,sources,generation_mode,generation_warning,safety_status,safety_reasons,status)
                   VALUES (%s,%s,%s,'educational',%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s,%s,%s::jsonb,%s)
                   ON CONFLICT(run_id) DO UPDATE SET updated_at=now() RETURNING id""",
                (
                    content_id, run_id, topic_id, package.title_fa, package.caption_fa, package.caption_en,
                    package.reel_script_fa, json.dumps(package.slides, ensure_ascii=False),
                    json.dumps(package.hashtags_fa, ensure_ascii=False),
                    json.dumps(package.hashtags_en, ensure_ascii=False),
                    json.dumps([source.to_dict() for source in package.sources], ensure_ascii=False),
                    package.generation_mode, package.generation_warning,
                    safety_status, json.dumps(reasons, ensure_ascii=False),
                    "blocked" if safety_status != "passed" else "draft",
                ),
            )
            row = conn.execute("SELECT id FROM content_items WHERE run_id=%s", (run_id,)).fetchone()
            content_id = str(row["id"])
            conn.execute(
                """INSERT INTO content_versions(content_id,version,payload) VALUES (%s,1,%s::jsonb)
                   ON CONFLICT(content_id,version) DO NOTHING""",
                (content_id, json.dumps(package.to_dict(), ensure_ascii=False)),
            )
            self._audit(conn, "content.created", "content_item", content_id, {
                "safety_status": safety_status, "source_count": len(package.sources),
                "slide_count": len(package.slides), "generation_mode": package.generation_mode,
            })
        return content_id

    def save_media(
        self, content_id: str,
        paths_and_urls: list[tuple[str, str] | tuple[str, str, str]],
        media_type: str = "image",
    ) -> None:
        if media_type not in {"image", "video"}:
            raise ValueError("media_type must be image or video")
        with self.connection() as conn:
            for item in paths_and_urls:
                if len(item) == 2:
                    object_path, public_url = item
                    checksum = None
                else:
                    object_path, public_url, checksum = item
                if checksum is not None and not re.fullmatch(r"[a-f0-9]{64}", checksum):
                    raise ValueError("Media checksum must be a SHA-256 hex digest")
                conn.execute(
                    """INSERT INTO media_assets(content_id,media_type,storage_path,public_url,checksum_sha256)
                       VALUES (%s,%s,%s,%s,%s) ON CONFLICT(content_id,storage_path)
                       DO UPDATE SET public_url=EXCLUDED.public_url,media_type=EXCLUDED.media_type,
                                     checksum_sha256=EXCLUDED.checksum_sha256""",
                    (content_id, media_type, object_path, public_url, checksum),
                )
            self._audit(conn, "content.media_stored", "content_item", content_id, {
                "media_type": media_type, "asset_count": len(paths_and_urls)
            })

    def block_content_for_safety(self, content_id: str, reasons: list[str]) -> None:
        """Persist a newly failing safety decision and stop any not-yet-published queue item."""
        safe_reasons = [str(reason)[:300] for reason in reasons[:30]]
        with self.connection() as conn:
            content = conn.execute(
                "SELECT status FROM content_items WHERE id=%s FOR UPDATE", (content_id,)
            ).fetchone()
            if not content:
                raise DatabaseError("Safety-blocked content item does not exist")
            if content["status"] == "published":
                conn.execute(
                    "UPDATE content_items SET safety_status='manual_review',safety_reasons=%s::jsonb,updated_at=now() WHERE id=%s",
                    (json.dumps(safe_reasons, ensure_ascii=False), content_id),
                )
            else:
                conn.execute(
                    "UPDATE content_items SET safety_status='blocked',safety_reasons=%s::jsonb,status='blocked',updated_at=now() WHERE id=%s",
                    (json.dumps(safe_reasons, ensure_ascii=False), content_id),
                )
            queue = conn.execute(
                "UPDATE publishing_queue SET status=CASE WHEN status IN ('queued','preparing') THEN 'cancelled' WHEN status='processing' THEN 'manual_review' ELSE status END,updated_at=now() WHERE content_id=%s AND status IN ('queued','preparing','processing') RETURNING id,status",
                (content_id,),
            ).fetchall()
            for item in queue:
                conn.execute(
                    "INSERT INTO publishing_logs(queue_id,content_id,status,details) VALUES (%s,%s,%s,%s::jsonb)",
                    (str(item["id"]), content_id, str(item["status"]),
                     json.dumps({"reason": "Current safety policy blocked this content"})),
                )
            self._audit(conn, "content.blocked_by_safety", "content_item", content_id, {
                "reason_count": len(safe_reasons), "queue_items_updated": len(queue),
            })

    def enqueue(self, content_id: str) -> str:
        with self.connection() as conn:
            content = conn.execute(
                "SELECT safety_status,status FROM content_items WHERE id=%s FOR UPDATE",
                (content_id,),
            ).fetchone()
            if not content:
                raise DatabaseError("Publishing content item does not exist")
            if content["safety_status"] != "passed" or content["status"] == "blocked":
                raise DatabaseError("Content did not pass the publication safety gate")

            existing = conn.execute(
                "SELECT id,status FROM publishing_queue WHERE content_id=%s FOR UPDATE",
                (content_id,),
            ).fetchone()
            if existing:
                # Re-reading an existing queue row is safe; never reset terminal or
                # ambiguous publication states to queued during workflow recovery.
                queue_id = str(existing["id"])
                queue_status = str(existing["status"])
                if queue_status == "queued" and content["status"] not in {"draft", "queued"}:
                    raise DatabaseError("Queue/content state mismatch; refusing an unsafe publication retry")
            else:
                if content["status"] != "draft":
                    raise DatabaseError(
                        "Only a new draft that passed the safety gate can enter the publishing queue"
                    )
                row = conn.execute(
                    """INSERT INTO publishing_queue(content_id,status)
                       VALUES (%s,'queued') RETURNING id,status""",
                    (content_id,),
                ).fetchone()
                queue_id = str(row["id"])
                queue_status = str(row["status"])

            # Never overwrite a terminal content status when a resumed run re-reads the queue.
            if queue_status == "queued":
                conn.execute(
                    "UPDATE content_items SET status='queued',updated_at=now() WHERE id=%s AND status <> 'published'",
                    (content_id,),
                )
            self._audit(conn, "publishing.queued", "publishing_queue", queue_id, {
                "queue_status": queue_status
            })
        return queue_id

    def get_queue_status(self, queue_id: str) -> str | None:
        with self.connection() as conn:
            row = conn.execute("SELECT status FROM publishing_queue WHERE id=%s", (queue_id,)).fetchone()
        return str(row["status"]) if row else None

    def start_publish_attempt(self, queue_id: str) -> bool:
        with self.connection() as conn:
            cursor = conn.execute(
                """UPDATE publishing_queue SET status='preparing',attempts=attempts+1,
                   last_error=NULL,updated_at=now()
                   WHERE id=%s AND status='queued' AND attempts < max_attempts""",
                (queue_id,),
            )
            return cursor.rowcount == 1

    def mark_publish_processing(self, queue_id: str) -> None:
        with self.connection() as conn:
            cursor = conn.execute(
                """UPDATE publishing_queue SET status='processing',updated_at=now()
                   WHERE id=%s AND status='preparing'""",
                (queue_id,),
            )
            if cursor.rowcount != 1:
                raise DatabaseError("Publishing queue state changed before the publish request")

    def retry_publish_attempt(self, queue_id: str, safe_error: str) -> None:
        with self.connection() as conn:
            row = conn.execute(
                """UPDATE publishing_queue SET
                   status=CASE WHEN attempts >= max_attempts THEN 'failed' ELSE 'queued' END,
                   last_error=%s,updated_at=now() WHERE id=%s AND status='preparing'
                   RETURNING content_id,status""",
                (safe_error[:500], queue_id),
            ).fetchone()
            if row:
                if row["status"] == "failed":
                    conn.execute(
                        "UPDATE content_items SET status='failed',updated_at=now() WHERE id=%s AND status <> 'published'",
                        (str(row["content_id"]),),
                    )
                details = {"error": safe_error[:300], "next_status": row["status"]}
                conn.execute(
                    """INSERT INTO publishing_logs(queue_id,content_id,status,details)
                       VALUES (%s,%s,'retry_scheduled',%s::jsonb)""",
                    (queue_id, str(row["content_id"]), json.dumps(details)),
                )
                self._audit(conn, "publishing.retry_scheduled", "publishing_queue", queue_id, details)

    def mark_published(self, queue_id: str, content_id: str, media_id: str) -> None:
        if not media_id or len(media_id) > 256:
            raise ValueError("media_id must contain 1 to 256 characters")
        with self.connection() as conn:
            claimed = conn.execute(
                """UPDATE publishing_queue SET status='published',updated_at=now()
                   WHERE id=%s AND content_id=%s AND status='processing' RETURNING id""",
                (queue_id, content_id),
            ).fetchone()
            if not claimed:
                raise DatabaseError("Publishing queue was not in processing state; duplicate completion rejected")
            updated = conn.execute(
                "UPDATE content_items SET status='published',updated_at=now() WHERE id=%s RETURNING id",
                (content_id,),
            ).fetchone()
            if not updated:
                raise DatabaseError("Published content item no longer exists")
            conn.execute(
                "INSERT INTO publishing_logs(queue_id,content_id,external_media_id,status) VALUES (%s,%s,%s,'published')",
                (queue_id, content_id, media_id),
            )
            self._audit(conn, "publishing.published", "content_item", content_id, {
                "platform": "instagram", "external_media_id": media_id
            })

    def mark_publish_failed(self, queue_id: str, content_id: str, safe_error: str) -> None:
        """Record only a known pre-publish failure; processing outcomes are ambiguous."""
        with self.connection() as conn:
            row = conn.execute(
                """UPDATE publishing_queue SET
                   status=CASE WHEN attempts >= max_attempts THEN 'failed' ELSE 'queued' END,
                   last_error=%s,updated_at=now() WHERE id=%s AND content_id=%s
                   AND status='preparing' RETURNING status""",
                (safe_error[:500], queue_id, content_id),
            ).fetchone()
            if not row:
                raise DatabaseError("Only a preparing publication can be marked as safely failed")
            if row["status"] == "failed":
                conn.execute(
                    "UPDATE content_items SET status='failed',updated_at=now() WHERE id=%s AND status <> 'published'",
                    (content_id,),
                )
            conn.execute(
                "INSERT INTO publishing_logs(queue_id,content_id,status,details) VALUES (%s,%s,'failed',%s::jsonb)",
                (queue_id, content_id, json.dumps({"error": safe_error[:300], "next_status": row["status"]})),
            )
            self._audit(conn, "publishing.failed", "publishing_queue", queue_id, {
                "next_status": row["status"]
            })

    def mark_publish_uncertain(self, queue_id: str, content_id: str, safe_error: str) -> None:
        with self.connection() as conn:
            claimed = conn.execute(
                """UPDATE publishing_queue SET status='manual_review',last_error=%s,updated_at=now()
                   WHERE id=%s AND content_id=%s AND status IN ('preparing','processing','failed')
                   RETURNING id""",
                (safe_error[:500], queue_id, content_id),
            ).fetchone()
            if not claimed:
                raise DatabaseError("Queue state does not allow publication reconciliation")
            conn.execute("UPDATE content_items SET status='manual_review',updated_at=now() WHERE id=%s", (content_id,))
            conn.execute(
                "INSERT INTO publishing_logs(queue_id,content_id,status,details) VALUES (%s,%s,'manual_review',%s::jsonb)",
                (queue_id, content_id, json.dumps({"reason": safe_error[:300]})),
            )
            self._audit(conn, "publishing.manual_review", "content_item", content_id)

    def recent_published_media_ids(self, limit: int = 20) -> list[str]:
        with self.connection() as conn:
            rows = conn.execute(
                """SELECT external_media_id FROM (
                       SELECT DISTINCT ON (external_media_id) external_media_id, created_at
                       FROM publishing_logs
                       WHERE status='published' AND external_media_id IS NOT NULL
                       ORDER BY external_media_id, created_at DESC
                   ) AS latest_media
                   ORDER BY created_at DESC LIMIT %s""",
                (max(1, min(limit, 100)),),
            ).fetchall()
        return [str(row["external_media_id"]) for row in rows]

    def save_analytics(self, external_media_id: str, metrics: dict[str, float]) -> None:
        if not external_media_id or len(external_media_id) > 256:
            raise ValueError("external_media_id must be a non-empty value of at most 256 characters")
        for name, value in metrics.items():
            if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", name):
                raise ValueError("Instagram metric names must be lowercase API identifiers")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"Instagram metric {name!r} must be a finite number")

        with self.connection() as conn:
            media = conn.execute(
                """SELECT content_id FROM publishing_logs
                   WHERE external_media_id=%s AND status='published'
                   ORDER BY created_at DESC LIMIT 1""",
                (external_media_id,),
            ).fetchone()
            content_id = str(media["content_id"]) if media and media["content_id"] else None
            for name, value in metrics.items():
                conn.execute(
                    """INSERT INTO analytics
                       (content_id,external_media_id,metric_name,metric_value,captured_at)
                       VALUES (%s,%s,%s,%s,date_trunc('hour',now()))
                       ON CONFLICT (external_media_id,metric_name,captured_at)
                       DO UPDATE SET content_id=COALESCE(EXCLUDED.content_id,analytics.content_id),
                                     metric_value=EXCLUDED.metric_value""",
                    (content_id, external_media_id, name, value),
                )
            self._audit(conn, "analytics.metrics_collected", "instagram_media", external_media_id, {
                "metric_names": list(metrics.keys()), "content_linked": content_id is not None
            })

    def record_usage_event(
        self, run_id: str, service: str, metric: str, quantity: float, unit: str,
        event_key: str, metadata: dict[str, Any] | None = None,
    ) -> None:
        """Store idempotent application-level usage metrics, never provider quota claims."""
        identifier = str(uuid.UUID(run_id))
        for label, value, pattern in (
            ("service", service, r"[a-z][a-z0-9_]{0,40}"),
            ("metric", metric, r"[a-z][a-z0-9_]{0,60}"),
            ("unit", unit, r"[a-z][a-z0-9_]{0,20}"),
        ):
            if not isinstance(value, str) or not re.fullmatch(pattern, value):
                raise ValueError(f"Usage {label} is invalid")
        if isinstance(quantity, bool) or not isinstance(quantity, (int, float)) or not math.isfinite(quantity) or quantity < 0:
            raise ValueError("Usage quantity must be a finite non-negative number")
        if not event_key or len(event_key) > 200:
            raise ValueError("Usage event_key must contain 1 to 200 characters")
        safe_metadata = metadata or {}
        if not isinstance(safe_metadata, dict):
            raise ValueError("Usage metadata must be an object")
        with self.connection() as conn:
            cursor = conn.execute(
                """INSERT INTO usage_events(run_id,service,metric,quantity,unit,event_key,metadata)
                   VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb)
                   ON CONFLICT(event_key) DO NOTHING""",
                (identifier, service, metric, quantity, unit, event_key,
                 json.dumps(safe_metadata, ensure_ascii=False)),
            )
            if cursor.rowcount:
                self._audit(conn, "usage.recorded", "usage_event", event_key, {
                    "service": service, "metric": metric, "unit": unit,
                })

    def record_error(self, run_id: str, stage: str, error: Exception) -> None:
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO automation_errors(run_id,stage,error_type,safe_message) VALUES (%s,%s,%s,%s)",
                (run_id, stage, type(error).__name__, f"{stage} failed: {type(error).__name__}"),
            )
            self._audit(conn, "automation.stage_failed", "automation_run", run_id, {
                "stage": stage, "error_type": type(error).__name__
            })
