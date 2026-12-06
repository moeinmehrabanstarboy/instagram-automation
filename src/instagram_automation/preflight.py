from __future__ import annotations

import shutil
from typing import Any

from instagram_automation.config import Settings


def _status(name: str, state: str, detail: str = "") -> dict[str, str]:
    result = {"name": name, "status": state}
    if detail:
        result["detail"] = detail
    return result


def run_preflight(settings: Settings, *, remote: bool = False) -> dict[str, Any]:
    """Report launch prerequisites without exposing credentials or response bodies."""
    checks: list[dict[str, str]] = []
    required_missing = settings.missing_for_publishing()
    checks.append(_status(
        "publishing_configuration",
        "ready" if not required_missing else "missing",
        "All required publishing settings are present" if not required_missing
        else "Missing: " + ", ".join(required_missing),
    ))
    checks.append(_status(
        "publish_switch", "enabled" if settings.publish_enabled and not settings.dry_run else "disabled",
        "Publishing remains off until explicitly enabled with DRY_RUN=false",
    ))
    checks.append(_status(
        "content_generation", "ready" if settings.gemini_api_key else "fallback",
        "Gemini configured" if settings.gemini_api_key else "Local educational fallback is available",
    ))
    checks.append(_status(
        "feed_discovery", "configured" if settings.rss_feeds else "evergreen_fallback",
        f"{len(settings.rss_feeds)} configured feed(s)" if settings.rss_feeds
        else "No RSS feeds configured; evergreen educational topics will be used",
    ))
    checks.append(_status(
        "carousel_renderer", "ready", "Pillow is a required application dependency",
    ))
    reel_renderer_available = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
    reel_state = "ready" if reel_renderer_available else (
        "unavailable" if settings.publish_format == "reel" else "not_required"
    )
    checks.append(_status(
        "reel_renderer", reel_state,
        "ffmpeg and ffprobe detected" if reel_renderer_available else "Reels output requires ffmpeg and ffprobe; carousel mode does not",
    ))

    if not remote:
        checks.extend([
            _status("postgresql_connectivity", "not_checked", "Use --remote to check the live database"),
            _status("supabase_media_bucket", "not_checked", "Use --remote to check the public media bucket"),
            _status("instagram_account", "not_checked", "Use --remote to check Meta account access"),
        ])
    else:
        from instagram_automation.database import PostgresStore
        from instagram_automation.instagram import InstagramPublisher
        from instagram_automation.storage import SupabaseStorage

        try:
            if not settings.database_url:
                raise RuntimeError("DATABASE_URL is not configured")
            store = PostgresStore(settings.database_url)
            connected = store.ping()
            schema = store.schema_ready() if connected else False
            checks.append(_status(
                "postgresql_connectivity", "ready" if connected and schema else "incomplete",
                "Connection and required schema are available" if connected and schema
                else "Database connected but migration is missing or incomplete",
            ))
        except Exception as exc:  # Provider details and credentials must not reach output.
            checks.append(_status("postgresql_connectivity", "unavailable", type(exc).__name__))

        try:
            if not settings.supabase_url or not settings.supabase_service_role_key:
                raise RuntimeError("Supabase settings are not configured")
            bucket = SupabaseStorage(
                settings.supabase_url, settings.supabase_service_role_key, settings.supabase_media_bucket
            ).inspect_public_bucket()
            checks.append(_status(
                "supabase_media_bucket", "ready" if bucket["exists"] and bucket["public"] else "not_public",
                "Bucket exists and is public" if bucket["public"] else "Bucket must exist and be public for Meta media fetches",
            ))
        except Exception as exc:
            checks.append(_status("supabase_media_bucket", "unavailable", type(exc).__name__))

        try:
            if not settings.meta_graph_api_version or not settings.instagram_user_id or not settings.instagram_access_token:
                raise RuntimeError("Meta publishing settings are not configured")
            account = InstagramPublisher(
                settings.meta_graph_api_version, settings.instagram_user_id, settings.instagram_access_token
            ).inspect_account()
            checks.append(_status(
                "instagram_account", "ready",
                f"Read access confirmed for @{account['username']}; publish permission needs a controlled test"
                if account["username"] else
                "Account read access confirmed; publish permission needs a controlled test",
            ))
        except Exception as exc:
            checks.append(_status("instagram_account", "unavailable", type(exc).__name__))

    remote_required = {"postgresql_connectivity", "supabase_media_bucket", "instagram_account"}
    if settings.publish_format == "reel":
        remote_required.add("reel_renderer")
    remote_ok = all(
        item["status"] == "ready" for item in checks if item["name"] in remote_required
    )
    complete_configuration = not required_missing
    prerequisites_passed = bool(remote and remote_ok and complete_configuration)
    ready_for_test_publish = bool(
        prerequisites_passed and settings.publish_enabled and not settings.dry_run
    )
    return {
        "preflight_passed": prerequisites_passed,
        "ready_for_test_publish": ready_for_test_publish,
        "production_publish_verified": False,
        "note": "A controlled test publication is still required to verify Meta publishing permissions and the complete media pipeline.",
        "mode": "live_preflight" if remote else "local_preflight",
        "checks": checks,
        "limits": {
            "max_ai_calls_per_run": settings.max_ai_calls_per_run,
            "max_posts_per_run": settings.max_posts_per_run,
            "max_run_resumes": settings.max_run_resumes,
        },
    }
