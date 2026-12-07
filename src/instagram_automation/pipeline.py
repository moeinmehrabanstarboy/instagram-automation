from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from instagram_automation.config import Settings
from instagram_automation.database import PostgresStore
from instagram_automation.discovery import choose_topic, collect_sources
from instagram_automation.instagram import InstagramPublisher, InstagramPublishUncertain
from instagram_automation.models import ContentPackage, SourceItem
from instagram_automation.notifier import notify
from instagram_automation.providers.gemini import generate_content
from instagram_automation.quality import check_content_quality
from instagram_automation.render import (
    render_carousel,
    render_reel,
    validate_carousel,
    validate_reel,
)
from instagram_automation.safety import evaluate_package
from instagram_automation.storage import SupabaseStorage
from instagram_automation.verification import verify_sources

log = logging.getLogger("truth_trail")
ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "migrations" / "001_initial_schema.sql"
MIGRATIONS_DIR = ROOT / "migrations"
ARTIFACT_ROOT = ROOT / ".artifacts"


def _sources_from_dict(items: list[dict[str, Any]]) -> list[SourceItem]:
    return [SourceItem(**item) for item in items]


def _package_from_dict(value: dict[str, Any]) -> ContentPackage:
    data = dict(value)
    data["sources"] = _sources_from_dict(data.get("sources", []))
    return ContentPackage(**data)


def _evaluate_package_for_publication(package: ContentPackage) -> tuple[bool, list[str], list[str]]:
    """Apply current safety and quality policy, including to packages loaded from checkpoints."""
    safety = evaluate_package(package, require_sources=False)
    quality = check_content_quality(package)
    allowed = safety.allowed and quality.passed
    reasons = list(safety.reasons) + list(quality.issues)
    package.status = "ready" if allowed else "blocked"
    package.safety_reasons = reasons
    return allowed, reasons, list(quality.issues)


def _provenance_only_sources(sources: list[SourceItem]) -> list[SourceItem]:
    """Keep source URLs for private provenance; discard headlines and excerpts that may identify people."""
    safe: list[SourceItem] = []
    for source in sources:
        host = (urlsplit(source.url).hostname or "").lower().removeprefix("www.")
        safe.append(SourceItem(
            title="منبع عمومی برای زمینه آموزشی",
            url=source.url,
            excerpt="",
            publisher=host,
            published_at=source.published_at,
        ))
    return safe


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _artifact_path(root: Path, stored_path: str) -> Path:
    """Resolve a checkpoint path while preventing reads outside this run directory."""
    base = root.resolve()
    candidate = Path(stored_path)
    resolved = (candidate if candidate.is_absolute() else base / candidate).resolve()
    if base not in resolved.parents:
        raise RuntimeError("Stored artifact checkpoint points outside the current run directory")
    return resolved


def _artifact_relative_path(root: Path, path: Path) -> str:
    """Store portable run-relative paths so checkpoints survive new hosted runners."""
    return str(path.resolve().relative_to(root.resolve()))


def _checkpoint_hash(path: Path, root: Path, hashes: Any) -> str | None:
    if not isinstance(hashes, dict):
        return None
    relative = _artifact_relative_path(root, path)
    # Accept legacy absolute-path checkpoints while writing only relative paths now.
    return hashes.get(relative) or hashes.get(str(path))


def run_once(settings: Settings | None = None, run_id: str | None = None) -> dict[str, Any]:
    settings = settings or Settings.from_env()
    settings.validate()
    if run_id is not None:
        try:
            run_id = str(uuid.UUID(run_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("run_id must be a valid UUID") from exc
    store = PostgresStore(settings.database_url) if settings.database_url else None
    if store is not None:
        # An explicit deterministic daily ID must never be replaced by an older
        # failed run; only an invocation without an ID requests global recovery.
        if run_id is None:
            run_id = store.get_resumable_run(
                settings.max_run_resumes, include_paused=settings.publish_enabled and not settings.dry_run
            )
        if run_id and store.get_run_status(run_id) == "completed":
            return {"run_id": run_id, "status": "already_completed", "published": False}
        if run_id and not (settings.publish_enabled and not settings.dry_run):
            stage = store.get_run_current_stage(run_id)
            if stage in {"upload", "publishing"}:
                store.finish_run(
                    run_id,
                    "paused",
                    "Waiting for publishing configuration; media upload and publication are disabled",
                )
                return {
                    "run_id": run_id,
                    "status": "waiting_for_publish_configuration",
                    "published": False,
                }
        if run_id and store.get_run_resume_count(run_id) >= settings.max_run_resumes:
            notify(settings.notification_webhook_url, {
                "event": "run_resume_limit_reached", "run_id": run_id, "status": "paused"
            })
            return {"run_id": run_id, "status": "resume_limit_reached", "published": False}
    run_id = run_id or str(uuid.uuid4())
    if settings.publish_enabled:
        missing = settings.missing_for_publishing()
        if missing:
            raise RuntimeError("Publishing configuration is incomplete: " + ", ".join(missing))
        if store is None:
            raise RuntimeError("DATABASE_URL is required when publishing is enabled")

    # Explicit IDs were normalized above; automatically recovered IDs originate in PostgreSQL.
    run_id = str(uuid.UUID(run_id))
    output_dir = ARTIFACT_ROOT / run_id
    output_dir.mkdir(parents=True, exist_ok=True)

    if store:
        store.begin_run(run_id, settings.max_run_resumes)

    current_stage = "discovery"
    try:
        if store:
            store.set_run_stage(run_id, current_stage)
        cached = store.checkpoint(run_id, "discovery") if store else None
        if cached:
            sources = _sources_from_dict(cached["sources"])
            topic = str(cached["topic"])
        else:
            sources = collect_sources(settings.rss_feeds)
            # Convert untrusted headlines to a generic lesson before persisting any source metadata.
            topic, sources = choose_topic(sources, run_index=datetime.now(timezone.utc).timetuple().tm_yday)
        sources = _provenance_only_sources(sources)
        if store:
            # Upsert also scrubs source headlines/excerpts that may have been stored by an older run.
            store.save_sources(sources)
            store.save_checkpoint(run_id, "discovery", "completed", {
                "topic": topic, "sources": [source.to_dict() for source in sources]
            })
        verification = verify_sources(sources)
        _write_json(output_dir / "discovery.json", {
            "topic": topic, "sources": [s.to_dict() for s in sources],
            "source_review": verification.to_dict(),
        })

        current_stage = "generation"
        if store:
            store.set_run_stage(run_id, current_stage)
        cached = store.checkpoint(run_id, "generation") if store else None
        if cached:
            package = _package_from_dict(cached["package"])
        else:
            package = generate_content(settings.gemini_api_key, settings.gemini_model, topic, sources)
            if store:
                # Count the provider request whenever a key was configured, even if a
                # timeout or provider error caused the deterministic fallback to run.
                if settings.gemini_api_key:
                    store.record_usage_event(
                        run_id, "gemini", "generation_requests", 1, "request",
                        f"{run_id}:generation:provider",
                        {"model": settings.gemini_model},
                    )
                if package.generation_mode == "fallback":
                    store.record_usage_event(
                        run_id, "local_pipeline", "fallback_generations", 1, "item",
                        f"{run_id}:generation:fallback",
                        {"reason_present": bool(package.generation_warning)},
                    )

        # Re-run the current safety and quality rules for every resume. Never trust a
        # cached `allowed` boolean created by an older application version.
        allowed, reasons, quality_issues = _evaluate_package_for_publication(package)
        if store:
            store.save_checkpoint(run_id, "generation", "completed", {
                "package": package.to_dict(), "allowed": allowed, "reasons": reasons,
                "quality_issues": quality_issues, "source_review": verification.to_dict()
            })
        package.sources = _provenance_only_sources(package.sources)
        _write_json(output_dir / "content-package.json", package.to_dict())

        current_stage = "persistence"
        if store:
            store.set_run_stage(run_id, current_stage)
        cached = store.checkpoint(run_id, "persistence") if store else None
        if cached:
            content_id = cached.get("content_id")
        elif store:
            topic_id = store.save_topic(run_id, topic, sources[0].url if sources else None)
            content_id = store.save_content(run_id, topic_id, package, "passed" if allowed else "blocked", reasons)
            store.save_checkpoint(run_id, "persistence", "completed", {
                "content_id": content_id, "topic_id": topic_id
            })
        else:
            content_id = None

        if store and content_id and not allowed:
            store.block_content_for_safety(content_id, reasons)

        current_stage = "rendering"
        if store:
            store.set_run_stage(run_id, current_stage)
        cached = store.checkpoint(run_id, "rendering") if store else None
        if cached:
            paths = [_artifact_path(output_dir, item) for item in cached.get("paths", [])]
            reel_path = _artifact_path(output_dir, cached["reel_path"]) if cached.get("reel_path") else None
            saved_hashes = cached.get("sha256", {})
            paths_invalid = not paths or any(
                not path.is_file()
                or not _checkpoint_hash(path, output_dir, saved_hashes)
                or _sha256_file(path) != _checkpoint_hash(path, output_dir, saved_hashes)
                for path in paths
            )
            reel_hash = _checkpoint_hash(reel_path, output_dir, saved_hashes) if reel_path else None
            reel_invalid = reel_path is not None and (
                not reel_path.is_file() or not reel_hash or _sha256_file(reel_path) != reel_hash
            )
            # GitHub-hosted runners are ephemeral. Rebuild local files if a previous
            # workflow checkpoint survived but its runner workspace did not or changed.
            if allowed and paths_invalid:
                paths = render_carousel(package.slides, output_dir / "carousel")
            if allowed and settings.publish_format == "reel" and (
                reel_invalid or reel_path is None
            ):
                reel_path = render_reel(
                    package.slides, output_dir / "reel.mp4", reel_script=package.reel_script_fa
                )
            elif settings.publish_format != "reel":
                reel_path = None
        else:
            if allowed:
                paths = render_carousel(package.slides, output_dir / "carousel")
                reel_path = (
                    render_reel(package.slides, output_dir / "reel.mp4", reel_script=package.reel_script_fa)
                    if settings.publish_format == "reel" else None
                )
            else:
                paths, reel_path = [], None
        if allowed:
            # Cached files from prior workflow runners must pass the same checks as fresh exports.
            validate_carousel(paths)
            if settings.publish_format == "reel":
                if reel_path is None:
                    raise RuntimeError("Reel format is selected but no Reel output was generated")
                validate_reel(reel_path)
        if store:
            store.save_checkpoint(run_id, "rendering", "completed", {
                "paths": [_artifact_relative_path(output_dir, path) for path in paths],
                "reel_path": _artifact_relative_path(output_dir, reel_path) if reel_path else None,
                "sha256": {
                    _artifact_relative_path(output_dir, path): _sha256_file(path)
                    for path in [*paths, *([reel_path] if reel_path else [])]
                    if path.is_file()
                },
            })
        manifest_assets = []
        for path in paths:
            manifest_assets.append({
                "type": "image", "path": str(path.relative_to(output_dir)),
                "size_bytes": path.stat().st_size, "sha256": _sha256_file(path),
            })
        if reel_path is not None and reel_path.is_file():
            manifest_assets.append({
                "type": "video", "path": str(reel_path.relative_to(output_dir)),
                "size_bytes": reel_path.stat().st_size, "sha256": _sha256_file(reel_path),
            })
        _write_json(output_dir / "manifest.json", {
            "run_id": run_id,
            "content_id": content_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "topic": topic,
            "content_status": "ready" if allowed else "blocked",
            "source_review": verification.to_dict(),
            "safety_reasons": reasons,
            "assets": manifest_assets,
            "automatic_publish_allowed": bool(allowed),
        })

        if not allowed:
            result = {
                "run_id": run_id, "status": "blocked", "topic": topic,
                "safety_reasons": reasons, "content_id": content_id,
                "output_dir": str(output_dir), "published": False,
            }
            _write_json(output_dir / "result.json", result)
            if store:
                store.finish_run(run_id, "completed", "Content stopped by automated safety checks")
            notify(settings.notification_webhook_url, {
                "event": "content_blocked", "run_id": run_id, "status": "blocked"
            })
            return result

        media_urls: list[str] = []
        if settings.publish_enabled and store:
            current_stage = "upload"
            store.set_run_stage(run_id, current_stage)
            upload_checkpoint = store.checkpoint(run_id, "upload")
            media_type = "video" if settings.publish_format == "reel" else "image"
            if upload_checkpoint:
                checkpoint_format = upload_checkpoint.get("publish_format") or (
                    "reel" if upload_checkpoint.get("media_type") == "video" else "carousel"
                )
                if checkpoint_format != settings.publish_format:
                    raise RuntimeError(
                        "PUBLISH_FORMAT changed during a resumable run; use a new run ID to avoid media mismatch"
                    )
                media_urls = list(upload_checkpoint.get("urls", []))
                media_type = str(upload_checkpoint.get("media_type", media_type))
            else:
                storage = SupabaseStorage(
                    settings.supabase_url, settings.supabase_service_role_key, settings.supabase_media_bucket
                )
                path_url_pairs: list[tuple[str, str, str]] = []
                if settings.publish_format == "reel":
                    if reel_path is None or not reel_path.exists():
                        raise RuntimeError("PUBLISH_FORMAT=reel requires ffmpeg-generated reel.mp4")
                    object_path = f"{run_id}/reel.mp4"
                    media_urls.append(storage.upload_public(reel_path, object_path))
                    path_url_pairs.append((object_path, media_urls[-1], _sha256_file(reel_path)))
                else:
                    for index, path in enumerate(paths):
                        object_path = f"{run_id}/slide-{index + 1:02d}.jpg"
                        url = storage.upload_public(path, object_path)
                        media_urls.append(url)
                        path_url_pairs.append((object_path, url, _sha256_file(path)))
                store.save_media(content_id, path_url_pairs, media_type)
                uploaded_bytes = sum(path.stat().st_size for path in (
                    [reel_path] if settings.publish_format == "reel" and reel_path else paths
                ))
                store.record_usage_event(
                    run_id, "supabase_storage", "uploaded_bytes", uploaded_bytes, "byte",
                    f"{run_id}:storage:uploaded_bytes", {"media_type": media_type, "asset_count": len(path_url_pairs)},
                )
                store.record_usage_event(
                    run_id, "supabase_storage", "uploaded_assets", len(path_url_pairs), "asset",
                    f"{run_id}:storage:uploaded_assets", {"media_type": media_type},
                )
                store.save_checkpoint(run_id, "upload", "completed", {
                    "urls": media_urls, "media_type": media_type, "publish_format": settings.publish_format
                })

            current_stage = "publishing"
            store.set_run_stage(run_id, current_stage)
            publish_checkpoint = store.checkpoint(run_id, "publishing")
            if publish_checkpoint:
                published = True
            else:
                queue_id = store.enqueue(content_id)
                queue_status = store.get_queue_status(queue_id)
                if queue_status == "preparing":
                    # The prior worker stopped before calling media_publish; that stage is safe to retry.
                    store.retry_publish_attempt(queue_id, "Recovered an interrupted pre-publish preparation attempt")
                    queue_status = store.get_queue_status(queue_id)
                if queue_status in {"manual_review", "processing", "failed", "cancelled"}:
                    if queue_status in {"processing", "failed"}:
                        store.mark_publish_uncertain(
                            queue_id, content_id,
                            "Previous publication could not be safely retried; reconcile the Instagram account.",
                        )
                    result = {
                        "run_id": run_id, "status": "manual_review", "topic": topic,
                        "content_id": content_id, "published": False,
                        "message": "Check the Instagram account before retrying this publication.",
                    }
                    _write_json(output_dir / "result.json", result)
                    store.finish_run(run_id, "completed", "Publication requires manual reconciliation or retry limit was reached")
                    notify(settings.notification_webhook_url, {
                        "event": "publication_needs_review", "run_id": run_id, "status": "manual_review"
                    })
                    return result
                if queue_status == "published":
                    published = True
                    store.save_checkpoint(run_id, "publishing", "completed", {"already_published": True})
                else:
                    if not store.start_publish_attempt(queue_id):
                        store.mark_publish_uncertain(
                            queue_id, content_id, "Publishing retry limit reached or queue claim failed safely."
                        )
                        result = {
                            "run_id": run_id, "status": "manual_review", "topic": topic,
                            "content_id": content_id, "published": False,
                            "message": "Publishing retries are exhausted; inspect the queue and account.",
                        }
                        _write_json(output_dir / "result.json", result)
                        store.finish_run(run_id, "completed", "Publishing retry limit reached")
                        notify(settings.notification_webhook_url, {
                            "event": "publication_needs_review",
                            "run_id": run_id,
                            "status": "manual_review",
                        })
                        return result
                    publisher = InstagramPublisher(
                        settings.meta_graph_api_version,
                        settings.instagram_user_id,
                        settings.instagram_access_token,
                    )
                    try:
                        caption = (
                            package.caption_fa
                            + "\n\n"
                            + " ".join(package.hashtags_fa)
                            + "\n\n"
                            + package.caption_en
                            + "\n\n"
                            + " ".join(package.hashtags_en)
                        )
                        if settings.publish_format == "reel":
                            media_id = publisher.publish_reel(
                                media_urls[0], caption,
                                before_publish=lambda: store.mark_publish_processing(queue_id),
                            )
                        else:
                            media_id = publisher.publish_carousel(
                                media_urls, caption,
                                before_publish=lambda: store.mark_publish_processing(queue_id),
                                alt_texts=package.slides,
                            )
                    except InstagramPublishUncertain:
                        store.mark_publish_uncertain(
                            queue_id, content_id,
                            "Meta publish response was ambiguous; account reconciliation is required.",
                        )
                        store.save_checkpoint(run_id, "publishing", "failed", {"manual_review": True})
                        store.finish_run(run_id, "completed", "Publication outcome requires manual reconciliation")
                        notify(settings.notification_webhook_url, {
                            "event": "publication_needs_review", "run_id": run_id, "status": "manual_review"
                        })
                        result = {
                            "run_id": run_id, "status": "manual_review", "topic": topic,
                            "content_id": content_id, "published": False,
                        }
                        _write_json(output_dir / "result.json", result)
                        return result
                    except Exception as exc:
                        store.retry_publish_attempt(queue_id, f"Pre-publish step failed: {type(exc).__name__}")
                        raise
                    store.mark_published(queue_id, content_id, media_id)
                    store.record_usage_event(
                        run_id, "instagram_graph_api", "published_media", 1, "media",
                        f"{run_id}:instagram:published_media", {"format": settings.publish_format},
                    )
                    store.save_checkpoint(run_id, "publishing", "completed", {"media_id": media_id})
                    published = True
        else:
            published = False
            if settings.publish_enabled and not store:
                raise RuntimeError("Database is required for publishing")

        result = {
            "run_id": run_id,
            "status": "published" if published else "ready_for_configuration",
            "topic": topic,
            "content_id": content_id,
            "slides": [str(path) for path in paths],
            "reel": str(output_dir / "reel.mp4") if (output_dir / "reel.mp4").exists() else None,
            "published": published,
            "publish_format": settings.publish_format,
            "safety_reasons": reasons,
            "output_dir": str(output_dir),
        }
        _write_json(output_dir / "result.json", result)
        if store:
            store.finish_run(run_id, "completed")
        notify(settings.notification_webhook_url, {
            "event": "pipeline_completed", "run_id": run_id, "status": result["status"]
        })
        return result
    except Exception as exc:
        log.error("Pipeline failed at stage %s (%s)", current_stage, type(exc).__name__)
        notify(settings.notification_webhook_url, {
            "event": "pipeline_failed", "run_id": run_id,
            "status": "failed", "stage": current_stage
        })
        if store:
            try:
                store.record_error(run_id, current_stage, exc)
                store.finish_run(run_id, "failed", f"{current_stage}: {type(exc).__name__}")
                store.save_checkpoint(run_id, current_stage, "failed", {"error_type": type(exc).__name__})
            except Exception:
                log.exception("Unable to persist failure state")
        raise
