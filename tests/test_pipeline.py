from pathlib import Path

from instagram_automation.config import Settings
from instagram_automation.pipeline import run_once


def test_pipeline_produces_dry_run_carousel_without_external_accounts(tmp_path, monkeypatch):
    monkeypatch.setattr("instagram_automation.pipeline.ARTIFACT_ROOT", tmp_path)
    settings = Settings()
    result = run_once(settings)
    assert result["status"] == "ready_for_configuration"
    assert result["published"] is False
    assert len(result["slides"]) == 5
    assert all(Path(path).exists() for path in result["slides"])
    package_path = Path(result["output_dir"], "content-package.json")
    manifest_path = Path(result["output_dir"], "manifest.json")
    assert package_path.exists() and manifest_path.exists()
    import json
    package = json.loads(package_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert package["generation_mode"] == "fallback"
    assert package["caption_fa"].strip() and package["caption_en"].strip()
    assert manifest["content_status"] == "ready"
    assert manifest["automatic_publish_allowed"] is True
    assert len(manifest["assets"]) == 5


def test_pipeline_rejects_manual_publish_during_dry_run():
    import pytest

    settings = Settings(publish_enabled=True, dry_run=True)
    with pytest.raises(ValueError, match="PUBLISH_ENABLED"):
        run_once(settings)


def test_explicit_run_id_is_not_replaced_by_an_older_resumable_run(monkeypatch, tmp_path):
    from instagram_automation import pipeline

    class FakeStore:
        def __init__(self, _database_url):
            pass

        def get_run_status(self, run_id):
            return None

        def get_run_resume_count(self, run_id):
            return 0

        def get_run_current_stage(self, run_id):
            return None

        def get_resumable_run(self, _max_resume_count=None):
            return "older-failed-run"

        def begin_run(self, run_id, max_resume_count=5):
            self.started_run_id = run_id
            self.max_resume_count = max_resume_count

        def set_run_stage(self, _run_id, _stage):
            pass

        def checkpoint(self, _run_id, _stage):
            return None

        def save_sources(self, _sources):
            pass

        def save_checkpoint(self, _run_id, _stage, _status, _result):
            pass

        def save_topic(self, _run_id, _topic, _source_url=None):
            return None

        def save_content(self, _run_id, _topic_id, _package, _status, _reasons):
            return None

        def record_usage_event(self, *_args, **_kwargs):
            pass

        def finish_run(self, *_args, **_kwargs):
            pass

    monkeypatch.setattr(pipeline, "PostgresStore", FakeStore)
    monkeypatch.setattr(pipeline, "ARTIFACT_ROOT", tmp_path)
    requested_id = "11111111-1111-4111-8111-111111111111"
    result = pipeline.run_once(Settings(database_url="postgresql://localhost/unused"), requested_id)
    assert result["run_id"] == requested_id
    assert result["status"] == "ready_for_configuration"


def test_explicit_run_waits_when_publish_stage_is_reached_but_publishing_is_disabled(monkeypatch, tmp_path):
    from instagram_automation import pipeline

    class FakeStore:
        instances = []

        def __init__(self, _database_url):
            self.finished = None
            self.started = False
            self.__class__.instances.append(self)

        def get_run_status(self, _run_id):
            return "failed"

        def get_run_resume_count(self, _run_id):
            return 0

        def get_run_current_stage(self, _run_id):
            return "publishing"

        def begin_run(self, *_args, **_kwargs):
            self.started = True

        def finish_run(self, run_id, status, message):
            self.finished = (run_id, status, message)

    FakeStore.instances.clear()
    monkeypatch.setattr(pipeline, "PostgresStore", FakeStore)
    monkeypatch.setattr(pipeline, "ARTIFACT_ROOT", tmp_path)
    run_id = "22222222-2222-4222-8222-222222222222"
    result = pipeline.run_once(Settings(database_url="postgresql://localhost/unused"), run_id)

    assert result == {
        "run_id": run_id,
        "status": "waiting_for_publish_configuration",
        "published": False,
    }
    assert FakeStore.instances[0].finished == (
        run_id, "paused",
        "Waiting for publishing configuration; media upload and publication are disabled",
    )
    assert FakeStore.instances[0].started is False


def test_pipeline_rejects_non_uuid_run_id_before_writing_files(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr("instagram_automation.pipeline.ARTIFACT_ROOT", tmp_path)
    with pytest.raises(ValueError, match="valid UUID"):
        run_once(Settings(), "../../outside")
    assert list(tmp_path.iterdir()) == []


def test_artifact_checkpoint_cannot_escape_run_directory(tmp_path):
    import pytest

    from instagram_automation.pipeline import _artifact_path

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    safe_file = run_dir / "slide.jpg"
    safe_file.write_bytes(b"image")
    assert _artifact_path(run_dir, str(safe_file)) == safe_file.resolve()
    outside = tmp_path / "outside.txt"
    outside.write_text("do not read", encoding="utf-8")
    with pytest.raises(RuntimeError, match="outside"):
        _artifact_path(run_dir, str(outside))


def test_source_provenance_discards_untrusted_headlines_and_excerpts():
    from instagram_automation.models import SourceItem
    from instagram_automation.pipeline import _provenance_only_sources

    sources = _provenance_only_sources([
        SourceItem(
            title="SECRET PERSON NAME and accusation",
            url="https://www.example.org/private-path?ref=public",
            excerpt="PRIVATE VICTIM DETAILS",
            publisher="Original Publisher",
            published_at="2026-12-05T00:00:00+00:00",
        )
    ])
    assert len(sources) == 1
    assert sources[0].title == "منبع عمومی برای زمینه آموزشی"
    assert sources[0].excerpt == ""
    assert sources[0].publisher == "example.org"
    assert "SECRET PERSON" not in str(sources[0].to_dict())
    assert "PRIVATE VICTIM" not in str(sources[0].to_dict())


def test_artifact_checkpoint_paths_are_portable_and_keep_legacy_hash_compatibility(tmp_path):
    from instagram_automation.pipeline import _artifact_relative_path, _checkpoint_hash

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    asset = run_dir / "carousel" / "slide-01.jpg"
    asset.parent.mkdir()
    asset.write_bytes(b"carousel-image")
    digest = "a" * 64
    relative = _artifact_relative_path(run_dir, asset)
    assert relative == "carousel/slide-01.jpg"
    assert _checkpoint_hash(asset, run_dir, {relative: digest}) == digest
    assert _checkpoint_hash(asset, run_dir, {str(asset): digest}) == digest
    assert _checkpoint_hash(asset, run_dir, None) is None


def test_cached_package_is_rechecked_with_current_safety_policy():
    from instagram_automation.content_templates import select_template
    from instagram_automation.models import ContentPackage
    from instagram_automation.pipeline import _evaluate_package_for_publication

    template = select_template("نشانه‌های پیامک جعلی و لینک‌های فیشینگ")
    package = ContentPackage(
        topic="نشانه‌های پیامک جعلی و لینک‌های فیشینگ",
        title_fa=template["title_fa"],
        caption_fa=template["caption_fa"] + " شماره تماس: 09123456789",
        caption_en=template["caption_en"],
        slides=list(template["slides"]),
        reel_script_fa=template["reel"],
        hashtags_fa=list(template["fa_tags"]),
        hashtags_en=list(template["en_tags"]),
        status="ready",
    )
    allowed, reasons, _quality_issues = _evaluate_package_for_publication(package)
    assert allowed is False
    assert any("اطلاعات تماس" in reason for reason in reasons)
    assert package.status == "blocked"
