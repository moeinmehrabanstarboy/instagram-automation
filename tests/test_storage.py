from pathlib import Path

import pytest

from instagram_automation.storage import StorageError, SupabaseStorage


def test_storage_requires_https_and_valid_bucket():
    with pytest.raises(StorageError, match="HTTPS"):
        SupabaseStorage("http://example.supabase.co", "secret", "bucket")
    with pytest.raises(StorageError, match="bucket"):
        SupabaseStorage("https://example.supabase.co", "secret", "../bucket")


def test_storage_rejects_path_traversal_and_missing_file(tmp_path):
    storage = SupabaseStorage("https://example.supabase.co", "secret", "truth-trail-media")
    file_path = tmp_path / "sample.jpg"
    file_path.write_bytes(b"\xff\xd8\xff" + b"valid image bytes")
    with pytest.raises(StorageError, match="path"):
        storage.upload_public(file_path, "../private.txt")
    with pytest.raises(StorageError, match="does not exist"):
        storage.upload_public(tmp_path / "missing.jpg", "run/file.jpg")


def test_storage_upload_uses_auth_header_and_public_object_path(tmp_path, monkeypatch):
    file_path = tmp_path / "slide.jpg"
    file_path.write_bytes(b"\xff\xd8\xff" + b"image bytes")
    seen = {}

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class FakeOpener:
        def open(self, request, timeout):
            seen["url"] = request.full_url
            seen["authorization"] = request.get_header("Authorization")
            seen["timeout"] = timeout
            seen["method"] = request.get_method()
            seen["upsert"] = request.get_header("X-upsert")
            return Response()

    monkeypatch.setattr("urllib.request.build_opener", lambda *_handlers: FakeOpener())
    storage = SupabaseStorage("https://example.supabase.co", "test-secret", "truth-trail-media")
    monkeypatch.setattr(storage, "inspect_public_bucket", lambda: {"exists": True, "public": True})
    storage._public_bucket_confirmed = True
    public_url = storage.upload_public(file_path, "run-id/slide-01.jpg")
    assert "test-secret" not in seen["url"]
    assert seen["authorization"] == "Bearer test-secret"
    assert seen["method"] == "POST"
    assert seen["upsert"] == "true"
    assert public_url.endswith("/truth-trail-media/run-id/slide-01.jpg")


def test_storage_rejects_non_root_urls_and_nonstandard_ports():
    for value in (
        "https://example.supabase.co/custom-path",
        "https://example.supabase.co:8443",
        "https://example.supabase.co?redirect=elsewhere",
    ):
        with pytest.raises(StorageError, match="root HTTPS"):
            SupabaseStorage(value, "secret", "truth-trail-media")


def test_storage_redirect_handler_rejects_cross_host_credential_forwarding():
    from urllib.request import Request
    from instagram_automation.storage import _SameHostHTTPSRedirect

    redirect = _SameHostHTTPSRedirect("project.supabase.co")
    request = Request("https://project.supabase.co/storage/v1/object/bucket/file")
    with pytest.raises(StorageError, match="redirect was rejected"):
        redirect.redirect_request(
            request, None, 302, "Found", {}, "https://attacker.example/collect"
        )


def test_bucket_inspection_rejects_oversized_response(monkeypatch):
    class Response:
        status = 200
        headers = {"Content-Length": "65000"}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, limit):
            return b"{}"

    storage = SupabaseStorage("https://project.supabase.co", "service-key", "truth-trail-media")
    monkeypatch.setattr(storage, "_open", lambda *_args, **_kwargs: Response())
    with pytest.raises(StorageError, match="size limit"):
        storage.inspect_public_bucket()


def test_upload_refuses_bucket_that_is_not_confirmed_public(tmp_path, monkeypatch):
    file_path = tmp_path / "slide.jpg"
    file_path.write_bytes(b"\xff\xd8\xff" + b"image bytes")
    storage = SupabaseStorage("https://example.supabase.co", "service-key", "truth-trail-media")
    monkeypatch.setattr(storage, "inspect_public_bucket", lambda: {"exists": True, "public": False})
    with pytest.raises(StorageError, match="confirmed public bucket"):
        storage.upload_public(file_path, "run-id/slide-01.jpg")


def test_storage_rejects_non_media_and_mismatched_magic_bytes(tmp_path, monkeypatch):
    storage = SupabaseStorage("https://example.supabase.co", "service-key", "truth-trail-media")
    monkeypatch.setattr(storage, "inspect_public_bucket", lambda: {"exists": True, "public": True})
    storage._public_bucket_confirmed = True
    bad_jpeg = tmp_path / "not-really.jpg"
    bad_jpeg.write_bytes(b"not a jpeg")
    with pytest.raises(StorageError, match="verified JPEG"):
        storage.upload_public(bad_jpeg, "run-id/not-really.jpg")
    text_file = tmp_path / "private.txt"
    text_file.write_text("private notes", encoding="utf-8")
    with pytest.raises(StorageError, match="verified JPEG"):
        storage.upload_public(text_file, "run-id/private.txt")
