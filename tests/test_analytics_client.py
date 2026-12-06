import json
from unittest.mock import patch

import pytest

from instagram_automation.analytics import AnalyticsError, InstagramAnalytics


class FakeResponse:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    @property
    def headers(self):
        return {}

    def read(self, limit=None):
        data = json.dumps(self.value).encode("utf-8")
        return data if limit is None else data[:limit]


class FakeOpener:
    def __init__(self, response):
        self.response = response

    def open(self, request, timeout):
        assert request.full_url.startswith("https://graph.facebook.com/")
        assert timeout == 30
        return self.response


def test_analytics_client_extracts_only_finite_requested_metrics():
    response = FakeResponse({"data": [
        {"name": "reach", "values": [{"value": 123}]},
        {"name": "likes", "values": [{"value": True}]},
        {"name": "saves", "values": [{"value": float("inf")}]},
        {"name": "unrequested", "values": [{"value": 999}]},
    ]})
    with patch("instagram_automation.analytics.urllib.request.build_opener", return_value=FakeOpener(response)):
        result = InstagramAnalytics("v1.0", "token").fetch_metrics("123456789", ("reach", "likes", "saves"))
    assert result == {"reach": 123.0}


def test_analytics_client_rejects_invalid_media_and_metric_identifiers_before_network():
    client = InstagramAnalytics("v1.0", "token")
    with pytest.raises(ValueError, match="media ID"):
        client.fetch_metrics("media-123", ("reach",))
    with pytest.raises(ValueError, match="invalid identifier"):
        client.fetch_metrics("123456789", ("reach&select=*",))
    with pytest.raises(ValueError, match="unique"):
        client.fetch_metrics("123456789", ("reach", "reach"))


def test_analytics_client_rejects_malformed_response_shape():
    with patch(
        "instagram_automation.analytics.urllib.request.build_opener",
        return_value=FakeOpener(FakeResponse([])),
    ):
        with pytest.raises(AnalyticsError, match="invalid response structure"):
            InstagramAnalytics("v1.0", "token").fetch_metrics("123456789", ("reach",))


def test_analytics_client_rejects_bad_api_configuration():
    with pytest.raises(ValueError, match="API version"):
        InstagramAnalytics("v1.0/redirect", "token")
    with pytest.raises(ValueError, match="access token"):
        InstagramAnalytics("v1.0", "")


def test_analytics_client_rejects_oversized_response():
    class LargeResponse(FakeResponse):
        @property
        def headers(self):
            return {"Content-Length": "300000"}

    with patch(
        "instagram_automation.analytics.urllib.request.build_opener",
        return_value=FakeOpener(LargeResponse({"data": []})),
    ):
        with pytest.raises(AnalyticsError, match="size limit"):
            InstagramAnalytics("v1.0", "token").fetch_metrics("123456789", ("reach",))
