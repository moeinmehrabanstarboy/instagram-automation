import pytest

from instagram_automation.instagram import (
    InstagramError,
    InstagramPublisher,
    InstagramPublishUncertain,
)


def test_publish_callback_runs_before_final_publish(monkeypatch):
    monkeypatch.setattr("instagram_automation.instagram.validate_public_https_url", lambda value: "cdn.example")
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    calls = []

    def fake_post(path, fields):
        calls.append((path, fields))
        if path.endswith("/media_publish"):
            return {"id": "900000000000001"}
        return {"id": str(900000000000000 + len(calls))}

    publisher._post = fake_post
    publisher._wait_until_ready = lambda _container_id: None
    publisher.publish_carousel(
        ["https://cdn.example/1.jpg", "https://cdn.example/2.jpg"],
        "caption",
        before_publish=lambda: calls.append(("before_publish", {})),
    )
    assert [item[0] for item in calls][-2:] == ["before_publish", "123456789/media_publish"]


def test_ambiguous_meta_publish_response_is_not_silently_retried(monkeypatch):
    monkeypatch.setattr("instagram_automation.instagram.validate_public_https_url", lambda value: "cdn.example")
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    count = 0

    def fake_post(path, fields):
        nonlocal count
        count += 1
        if path.endswith("/media_publish"):
            raise InstagramError("provider error")
        return {"id": str(900000000000000 + count)}

    publisher._post = fake_post
    publisher._wait_until_ready = lambda _container_id: None
    with pytest.raises(InstagramPublishUncertain):
        publisher.publish_carousel(
            ["https://cdn.example/1.jpg", "https://cdn.example/2.jpg"], "caption"
        )


def test_reel_publish_uses_official_reels_container_and_callback(monkeypatch):
    monkeypatch.setattr("instagram_automation.instagram.validate_public_https_url", lambda value: "cdn.example")
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    calls = []

    def fake_post(path, fields):
        calls.append((path, fields))
        if path.endswith("/media_publish"):
            return {"id": "900000000000003"}
        return {"id": "900000000000004"}

    publisher._post = fake_post
    publisher._wait_until_ready = lambda _container_id, attempts=8: None
    publisher.publish_reel(
        "https://cdn.example/reel.mp4", "caption",
        before_publish=lambda: calls.append(("before_publish", {})),
    )
    assert calls[0][1]["media_type"] == "REELS"
    assert calls[-2][0] == "before_publish"
    assert calls[-1][0] == "123456789/media_publish"


def test_publisher_rejects_non_https_and_local_media_urls():
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    with pytest.raises(InstagramError, match="public HTTPS"):
        publisher.publish_carousel(["http://cdn.example/1.jpg", "https://cdn.example/2.jpg"], "caption")
    with pytest.raises(InstagramError, match="public HTTPS"):
        publisher.publish_reel("https://localhost/reel.mp4", "caption")


def test_publisher_rejects_caption_over_platform_limit(monkeypatch):
    monkeypatch.setattr("instagram_automation.instagram.validate_public_https_url", lambda value: "cdn.example")
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    with pytest.raises(InstagramError, match="2,200"):
        publisher.publish_reel("https://cdn.example/reel.mp4", "x" * 2201)


def test_publisher_rejects_non_numeric_container_ids(monkeypatch):
    monkeypatch.setattr("instagram_automation.instagram.validate_public_https_url", lambda value: "cdn.example")
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    publisher._post = lambda path, fields: {"id": "not-a-real-meta-id"}
    with pytest.raises(InstagramError, match="container ID"):
        publisher.publish_carousel(
            ["https://cdn.example/1.jpg", "https://cdn.example/2.jpg"], "caption"
        )


def test_carousel_sends_per_slide_accessible_alt_text(monkeypatch):
    monkeypatch.setattr("instagram_automation.instagram.validate_public_https_url", lambda value: "cdn.example")
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    calls = []

    def fake_post(path, fields):
        calls.append((path, fields))
        if path.endswith("/media_publish"):
            return {"id": "900000000000010"}
        return {"id": str(900000000000000 + len(calls))}

    publisher._post = fake_post
    publisher._wait_until_ready = lambda _container_id: None
    publisher.publish_carousel(
        ["https://cdn.example/1.jpg", "https://cdn.example/2.jpg"],
        "caption",
        alt_texts=["توضیح جایگزین اسلاید اول", "توضیح جایگزین اسلاید دوم"],
    )
    child_calls = [fields for path, fields in calls if path.endswith("/media") and fields.get("is_carousel_item")]
    assert [item["alt_text"] for item in child_calls] == [
        "توضیح جایگزین اسلاید اول", "توضیح جایگزین اسلاید دوم"
    ]


def test_carousel_rejects_mismatched_alt_text_count(monkeypatch):
    monkeypatch.setattr("instagram_automation.instagram.validate_public_https_url", lambda value: "cdn.example")
    publisher = InstagramPublisher("v1.0", "123456789", "token")
    with pytest.raises(InstagramError, match="alt text"):
        publisher.publish_carousel(
            ["https://cdn.example/1.jpg", "https://cdn.example/2.jpg"],
            "caption",
            alt_texts=["فقط یک توضیح"],
        )


def test_publisher_validates_api_configuration_before_network():
    with pytest.raises(ValueError, match="API version"):
        InstagramPublisher("v1.0/redirect", "123456789", "token")
    with pytest.raises(ValueError, match="user ID"):
        InstagramPublisher("v1.0", "account-name", "token")
    with pytest.raises(ValueError, match="access token"):
        InstagramPublisher("v1.0", "123456789", "")


def test_meta_redirect_handler_refuses_redirects():
    from instagram_automation.instagram import _RejectRedirect

    assert _RejectRedirect().redirect_request(
        None, None, 302, "Found", {}, "https://attacker.example/collect"
    ) is None


def test_meta_response_json_reader_rejects_oversized_and_non_object_payloads():
    class Response:
        def __init__(self, value, headers=None):
            self.value = value
            self.headers = headers or {}

        def read(self, limit):
            return self.value[:limit]

    publisher = InstagramPublisher("v1.0", "123456789", "token")
    with pytest.raises(InstagramError, match="size limit"):
        publisher._read_json(Response(b"{}", {"Content-Length": "1000001"}))
    with pytest.raises(InstagramError, match="invalid response structure"):
        publisher._read_json(Response(b"[]"))
