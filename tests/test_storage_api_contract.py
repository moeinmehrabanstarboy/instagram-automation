from pathlib import Path


def test_new_supabase_storage_objects_use_post_upload_method():
    source = (
        Path(__file__).resolve().parents[1]
        / ".github"
        / "workflows"
        / "database-backup.yml"
    ).read_text(encoding="utf-8")
    assert source.count("-X POST \\") >= 3
    assert "-X PUT" not in source
    assert '"x-upsert": "true"' in (
        Path(__file__).resolve().parents[1]
        / "src"
        / "instagram_automation"
        / "storage.py"
    ).read_text(encoding="utf-8")
