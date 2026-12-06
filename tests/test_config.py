import pytest

from instagram_automation.config import Settings


def test_publish_and_dry_run_cannot_both_be_enabled(monkeypatch):
    monkeypatch.setenv("PUBLISH_ENABLED", "true")
    monkeypatch.setenv("DRY_RUN", "true")
    with pytest.raises(ValueError):
        Settings.from_env()


def test_defaults_do_not_publish(monkeypatch):
    monkeypatch.delenv("PUBLISH_ENABLED", raising=False)
    monkeypatch.delenv("DRY_RUN", raising=False)
    settings = Settings.from_env()
    assert settings.publish_enabled is False
    assert settings.dry_run is True


def test_invalid_boolean_value_fails_closed(monkeypatch):
    monkeypatch.setenv("PUBLISH_ENABLED", "treu")
    with pytest.raises(ValueError, match="PUBLISH_ENABLED"):
        Settings.from_env()


def test_invalid_timezone_is_rejected(monkeypatch):
    monkeypatch.setenv("TIMEZONE", "Not/A_Timezone")
    with pytest.raises(ValueError, match="TIMEZONE"):
        Settings.from_env()


def test_rss_feed_must_be_https(monkeypatch):
    monkeypatch.setenv("RSS_FEEDS", "http://example.com/feed.xml")
    with pytest.raises(ValueError, match="RSS_FEEDS"):
        Settings.from_env()


def test_publishing_rejects_database_url_without_ssl(monkeypatch):
    monkeypatch.setenv("PUBLISH_ENABLED", "true")
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@db.example.com:5432/postgres")
    monkeypatch.setenv("GEMINI_API_KEY", "example")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "example")
    monkeypatch.setenv("META_GRAPH_API_VERSION", "v99.0")
    monkeypatch.setenv("INSTAGRAM_USER_ID", "123456")
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "example")
    with pytest.raises(ValueError, match="SSL mode"):
        Settings.from_env()


def test_publishing_accepts_ssl_database_url(monkeypatch):
    monkeypatch.setenv("PUBLISH_ENABLED", "true")
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@db.example.com:5432/postgres?sslmode=require")
    monkeypatch.setenv("GEMINI_API_KEY", "example")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "example")
    monkeypatch.setenv("META_GRAPH_API_VERSION", "v99.0")
    monkeypatch.setenv("INSTAGRAM_USER_ID", "123456")
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN", "example")
    settings = Settings.from_env()
    assert settings.publish_enabled is True


def test_gemini_api_key_is_optional_when_publishing_configuration_is_complete(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    settings = Settings(
        database_url="postgresql://user:pass@db.example.com:5432/postgres?sslmode=require",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="example",
        meta_graph_api_version="v99.0",
        instagram_user_id="123456",
        instagram_access_token="example",
        publish_enabled=True,
        dry_run=False,
    )
    assert settings.missing_for_publishing() == []


def test_v1_allows_only_one_ai_generation_request_per_run():
    with pytest.raises(ValueError, match="MAX_AI_CALLS_PER_RUN must be 1"):
        Settings(max_ai_calls_per_run=2).validate()
