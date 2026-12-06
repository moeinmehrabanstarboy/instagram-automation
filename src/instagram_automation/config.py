from __future__ import annotations

import os
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be one of true/false, 1/0, yes/no, on/off")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_media_bucket: str = "truth-trail-media"
    publish_format: str = "carousel"
    meta_graph_api_version: str = ""
    instagram_user_id: str = ""
    instagram_access_token: str = ""
    instagram_insight_metrics: tuple[str, ...] = ()
    notification_webhook_url: str = ""
    rss_feeds: tuple[str, ...] = ()
    max_ai_calls_per_run: int = 1
    max_posts_per_run: int = 1
    max_run_resumes: int = 5
    publish_enabled: bool = False
    dry_run: bool = True
    timezone: str = "Europe/Berlin"

    @classmethod
    def from_env(cls) -> "Settings":
        feeds = tuple(item.strip() for item in os.getenv("RSS_FEEDS", "").split(",") if item.strip())
        metrics = tuple(item.strip() for item in os.getenv("INSTAGRAM_INSIGHT_METRICS", "").split(",") if item.strip())
        settings = cls(
            database_url=os.getenv("DATABASE_URL", "").strip(),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
            supabase_url=os.getenv("SUPABASE_URL", "").rstrip("/"),
            supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
            supabase_media_bucket=os.getenv("SUPABASE_MEDIA_BUCKET", "truth-trail-media").strip(),
            publish_format=os.getenv("PUBLISH_FORMAT", "carousel").strip().lower(),
            meta_graph_api_version=os.getenv("META_GRAPH_API_VERSION", "").strip(),
            instagram_user_id=os.getenv("INSTAGRAM_USER_ID", "").strip(),
            instagram_access_token=os.getenv("INSTAGRAM_ACCESS_TOKEN", "").strip(),
            instagram_insight_metrics=metrics,
            notification_webhook_url=os.getenv("NOTIFICATION_WEBHOOK_URL", "").strip(),
            rss_feeds=feeds,
            max_ai_calls_per_run=_int("MAX_AI_CALLS_PER_RUN", 1),
            max_posts_per_run=_int("MAX_POSTS_PER_RUN", 1),
            max_run_resumes=_int("MAX_RUN_RESUMES", 5),
            publish_enabled=_bool("PUBLISH_ENABLED", False),
            dry_run=_bool("DRY_RUN", True),
            timezone=os.getenv("TIMEZONE", "Europe/Berlin").strip(),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.publish_enabled and self.dry_run:
            raise ValueError("PUBLISH_ENABLED=true cannot be combined with DRY_RUN=true")
        if self.publish_format not in {"carousel", "reel"}:
            raise ValueError("PUBLISH_FORMAT must be carousel or reel")
        if not re.fullmatch(r"[a-zA-Z0-9._-]{3,63}", self.supabase_media_bucket):
            raise ValueError("SUPABASE_MEDIA_BUCKET contains unsupported characters")
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", self.gemini_model):
            raise ValueError("GEMINI_MODEL contains unsupported characters")
        for name, value in (("MAX_AI_CALLS_PER_RUN", self.max_ai_calls_per_run),
                             ("MAX_POSTS_PER_RUN", self.max_posts_per_run),
                             ("MAX_RUN_RESUMES", self.max_run_resumes)):
            if value < 1:
                raise ValueError(f"{name} must be at least 1")
        if self.max_ai_calls_per_run != 1:
            raise ValueError("Version 1 generates both languages in one provider request; MAX_AI_CALLS_PER_RUN must be 1")
        if self.max_run_resumes > 10:
            raise ValueError("MAX_RUN_RESUMES exceeds the safe application bound of 10")
        if self.max_posts_per_run != 1:
            raise ValueError("Version 1 creates one content package per run; MAX_POSTS_PER_RUN must be 1")
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("TIMEZONE must be a valid IANA timezone") from exc
        if self.database_url:
            parsed_db = urlparse(self.database_url)
            if parsed_db.scheme not in {"postgres", "postgresql"} or not parsed_db.hostname:
                raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL")
            sslmode = parse_qs(parsed_db.query).get("sslmode", [""])[0].lower()
            local_hosts = {"localhost", "127.0.0.1", "::1"}
            if parsed_db.hostname.lower() not in local_hosts and sslmode not in {"require", "verify-ca", "verify-full"}:
                raise ValueError("Remote PostgreSQL connections require an explicit SSL mode (sslmode=require, verify-ca or verify-full)")
        if self.supabase_url:
            parsed = urlparse(self.supabase_url)
            try:
                safe_port = parsed.port in (None, 443)
            except ValueError:
                safe_port = False
            if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                    or parsed.query or parsed.fragment or parsed.path not in {"", "/"} or not safe_port):
                raise ValueError("SUPABASE_URL must be a root HTTPS URL without credentials or custom port")
        if len(self.rss_feeds) > 20:
            raise ValueError("RSS_FEEDS may contain at most 20 trusted feeds")
        for feed in self.rss_feeds:
            parsed = urlparse(feed)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("RSS_FEEDS entries must be HTTPS URLs without embedded credentials")
        if self.meta_graph_api_version and not re.fullmatch(r"v\d+\.\d+", self.meta_graph_api_version):
            raise ValueError("META_GRAPH_API_VERSION must look like vNN.N")
        if self.instagram_user_id and not self.instagram_user_id.isdigit():
            raise ValueError("INSTAGRAM_USER_ID must contain only digits")
        for metric in self.instagram_insight_metrics:
            if not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", metric):
                raise ValueError("INSTAGRAM_INSIGHT_METRICS contains an invalid API identifier")
        if len(self.instagram_insight_metrics) > 20 or len(set(self.instagram_insight_metrics)) != len(self.instagram_insight_metrics):
            raise ValueError("INSTAGRAM_INSIGHT_METRICS must contain at most 20 unique metric names")
        if self.notification_webhook_url:
            parsed = urlparse(self.notification_webhook_url)
            try:
                safe_port = parsed.port in (None, 443)
            except ValueError:
                safe_port = False
            if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                    or parsed.fragment or not safe_port):
                raise ValueError("NOTIFICATION_WEBHOOK_URL must be HTTPS without credentials or custom port")

    def missing_for_publishing(self) -> list[str]:
        required = {
            "DATABASE_URL": self.database_url,
            "SUPABASE_URL": self.supabase_url,
            "SUPABASE_SERVICE_ROLE_KEY": self.supabase_service_role_key,
            "META_GRAPH_API_VERSION": self.meta_graph_api_version,
            "INSTAGRAM_USER_ID": self.instagram_user_id,
            "INSTAGRAM_ACCESS_TOKEN": self.instagram_access_token,
        }
        return [name for name, value in required.items() if not value]
