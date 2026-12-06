from __future__ import annotations

from typing import Any

from instagram_automation.config import Settings
from instagram_automation.database import PostgresStore
from instagram_automation.pipeline import run_once


def recover_pending(settings: Settings | None = None) -> dict[str, Any]:
    """Resume one eligible failed/stale run without creating a new content run."""
    settings = settings or Settings.from_env()
    settings.validate()
    if not settings.database_url:
        return {"status": "skipped_no_database", "resumed": False}
    store = PostgresStore(settings.database_url)
    run_id = store.get_resumable_run(
        settings.max_run_resumes, include_paused=settings.publish_enabled and not settings.dry_run
    )
    if not run_id:
        return {"status": "no_resumable_run", "resumed": False}
    stage = store.get_run_current_stage(run_id)
    if stage in {"upload", "publishing"} and not (settings.publish_enabled and not settings.dry_run):
        store.finish_run(
            run_id, "paused",
            "Waiting for publishing credentials and explicit PUBLISH_ENABLED=true with DRY_RUN=false",
        )
        return {"status": "waiting_for_publish_configuration", "run_id": run_id, "resumed": False}
    result = run_once(settings, run_id)
    result["resumed"] = True
    return result
