import math

import pytest

from instagram_automation.database import PostgresStore


@pytest.fixture
def unconnected_store():
    # Invalid values must be rejected before any database connection is attempted.
    return object.__new__(PostgresStore)


def test_analytics_metric_name_must_be_safe_identifier(unconnected_store):
    with pytest.raises(ValueError, match="metric names"):
        unconnected_store.save_analytics("media-123", {"reach&select=*": 10})


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), -float("inf"), "10"])
def test_analytics_value_must_be_finite_number(unconnected_store, value):
    with pytest.raises(ValueError, match="finite number"):
        unconnected_store.save_analytics("media-123", {"reach": value})


def test_analytics_media_id_must_be_bounded(unconnected_store):
    with pytest.raises(ValueError, match="external_media_id"):
        unconnected_store.save_analytics("", {"reach": 10})
    with pytest.raises(ValueError, match="external_media_id"):
        unconnected_store.save_analytics("x" * 257, {"reach": 10})
