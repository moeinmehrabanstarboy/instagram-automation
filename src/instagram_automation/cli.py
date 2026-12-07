from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from instagram_automation.analytics import InstagramAnalytics
from instagram_automation.config import Settings
from instagram_automation.database import PostgresStore
from instagram_automation.pipeline import MIGRATIONS_DIR, run_once
from instagram_automation.preflight import run_preflight
from instagram_automation.recovery import recover_pending


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="truth-trail", description="ردپای حقیقت — content automation")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("check-config", help="Validate environment variables without printing secrets")
    preflight = commands.add_parser("preflight", help="Check publication readiness without publishing")
    preflight.add_argument("--remote", action="store_true", help="Check live PostgreSQL, Storage and Meta connectivity")
    migrate = commands.add_parser("migrate", help="Check or apply ordered PostgreSQL schema migrations")
    migrate.add_argument("--file", type=Path, default=MIGRATIONS_DIR)
    migration_mode = migrate.add_mutually_exclusive_group()
    migration_mode.add_argument("--check", action="store_true", help="Show pending migrations without modifying the database (default)")
    migration_mode.add_argument("--apply", action="store_true", help="Apply pending migrations (guarded GitHub Actions only)")
    run = commands.add_parser("run", help="Run one durable content pipeline execution")
    run.add_argument("--run-id", help="Resume an existing run using its persisted checkpoints")
    run.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    analytics = commands.add_parser("analytics", help="Collect configured Instagram media insights")
    analytics.add_argument("--limit", type=int, default=20)
    commands.add_parser("recover", help="Resume the newest eligible failed or stale run, if any")
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    settings = Settings.from_env()
    if args.command == "check-config":
        print(json.dumps({
            "database_configured": bool(settings.database_url),
            "gemini_configured": bool(settings.gemini_api_key),
            "publishing_enabled": settings.publish_enabled,
            "dry_run": settings.dry_run,
            "missing_for_publishing": settings.missing_for_publishing(),
        }, ensure_ascii=False, indent=2))
        return 0
    if args.command == "preflight":
        report = run_preflight(settings, remote=args.remote)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if args.remote:
            return 0 if report["preflight_passed"] else 1
        return 0 if all(item["status"] not in {"unavailable", "incomplete", "not_public"}
                        for item in report["checks"]) else 1
    if args.command == "migrate":
        if args.apply and (
            os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or os.environ.get("MIGRATION_APPLY_APPROVED") != "true"
        ):
            raise RuntimeError(
                "Applying migrations is restricted to the verified GitHub Actions main-branch workflow"
            )
        store = PostgresStore(settings.database_url)
        result = (
            store.migrate(args.file)
            if args.apply
            else store.migration_status(args.file)
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "recover":
        result = recover_pending(settings)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] in {
            "published", "ready_for_configuration", "blocked", "already_completed",
            "no_resumable_run", "skipped_no_database", "manual_review",
            "waiting_for_publish_configuration",
        } else 1
    if args.command == "analytics":
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is required for analytics collection")
        if not settings.instagram_access_token or not settings.meta_graph_api_version:
            raise RuntimeError("Instagram analytics credentials are not configured")
        if not settings.instagram_insight_metrics:
            print("No Instagram insight metrics configured; skipping analytics collection.")
            return 0
        store = PostgresStore(settings.database_url)
        client = InstagramAnalytics(settings.meta_graph_api_version, settings.instagram_access_token)
        collected = 0
        for media_id in store.recent_published_media_ids(args.limit):
            metrics = client.fetch_metrics(media_id, settings.instagram_insight_metrics)
            if metrics:
                store.save_analytics(media_id, metrics)
                collected += len(metrics)
        print(json.dumps({"media_checked": min(args.limit, len(store.recent_published_media_ids(args.limit))), "metrics_saved": collected}))
        return 0
    logging.basicConfig(level=getattr(logging, args.log_level), format="%(asctime)s %(levelname)s %(message)s")
    result = run_once(settings, args.run_id)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in {
        "published", "ready_for_configuration", "blocked", "already_completed", "manual_review"
    } else 1


if __name__ == "__main__":
    sys.exit(main())
