from __future__ import annotations

import re
import urllib.error
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlsplit

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from instagram_automation.models import SourceItem
from instagram_automation.public_fetch import UnsafeRemoteURL, open_public_feed
from instagram_automation.safety import sanitize_source_excerpt

# Safe, evergreen subjects are used when no trusted feeds are configured or reachable.
EVERGREEN_TOPICS = [
    "نشانه‌های پیامک جعلی و لینک‌های فیشینگ",
    "روش تشخیص آگهی استخدام جعلی",
    "هشدار درباره درخواست رمز یک‌بارمصرف و کد ورود",
    "نشانه‌های صفحات فروشگاهی تقلبی",
    "روش‌های امن نگهداری شواهد کلاهبرداری اینترنتی",
    "جلوگیری از جعل هویت در پیام‌رسان‌ها",
    "هشدار درباره وعده سود تضمینی و سرمایه‌گذاری پرریسک",
    "امنیت حساب‌های کودکان و نوجوانان در اینترنت",
]


def _text(element: ET.Element | None) -> str:
    if element is None:
        return ""
    return re.sub(r"\s+", " ", " ".join(element.itertext())).strip()


def _date(value: str) -> str | None:
    if not value:
        return None
    try:
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        return None


def _safe_article_url(value: str) -> bool:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        return False
    try:
        if parsed.port not in (None, 443):
            return False
    except ValueError:
        return False
    sensitive_keys = {"token", "access_token", "api_key", "apikey", "secret", "signature", "session", "auth", "code"}
    return not any(key.lower() in sensitive_keys for key, _ in parse_qsl(parsed.query, keep_blank_values=True))


def parse_feed(xml_text: str, publisher: str = "") -> list[SourceItem]:
    """Parse basic RSS 2.0 and Atom feeds without executing embedded markup."""
    root = ET.fromstring(xml_text)
    items: list[SourceItem] = []
    for node in root.findall(".//item"):
        title = sanitize_source_excerpt(_text(node.find("title")), limit=300)
        url = _text(node.find("link"))
        excerpt = sanitize_source_excerpt(_text(node.find("description")), limit=1200)
        date = _date(_text(node.find("pubDate")))
        if title and _safe_article_url(url):
            items.append(SourceItem(title, url, excerpt, publisher, date))

    atom_ns = "{http://www.w3.org/2005/Atom}"
    for node in root.findall(f".//{atom_ns}entry"):
        title = sanitize_source_excerpt(_text(node.find(f"{atom_ns}title")), limit=300)
        link_node = node.find(f"{atom_ns}link")
        url = link_node.attrib.get("href", "") if link_node is not None else ""
        excerpt = sanitize_source_excerpt(_text(node.find(f"{atom_ns}summary")), limit=1200)
        date_value = _text(node.find(f"{atom_ns}published")) or _text(node.find(f"{atom_ns}updated"))
        date = _date(date_value)
        if title and _safe_article_url(url):
            items.append(SourceItem(title, url, excerpt, publisher, date))
    return items


def collect_sources(feed_urls: tuple[str, ...], timeout: int = 12) -> list[SourceItem]:
    collected: list[SourceItem] = []
    seen: set[str] = set()
    for feed_url in feed_urls[:20]:
        try:
            with open_public_feed(feed_url, timeout=timeout, max_bytes=1_000_000) as response:
                body = response.read(1_000_001)
            if len(body) > 1_000_000:
                continue
            feed_host = (urlsplit(feed_url).hostname or "").lower()
            for item in parse_feed(body.decode("utf-8", errors="replace"), publisher=feed_host):
                if item.url not in seen:
                    seen.add(item.url)
                    collected.append(item)
                    if len(collected) >= 50:
                        return collected
        except (urllib.error.URLError, TimeoutError, ET.ParseError, DefusedXmlException, ValueError, UnsafeRemoteURL):
            # A single unavailable or unsafe feed must not abort the daily run.
            continue
    return collected


def _educational_topic_from_title(title: str, run_index: int = 0) -> str:
    """Map a public headline to a generic lesson; never publish the headline itself."""
    value = title.casefold()
    categories = (
        (("phish", "فیشینگ", "پیامک", "لینک", "sms"), "نشانه‌های پیامک جعلی و لینک‌های فیشینگ"),
        (("job", "employment", "استخدام", "کاریابی"), "روش تشخیص آگهی استخدام جعلی"),
        (("otp", "one-time", "رمز یکبارمصرف", "رمز یک‌بارمصرف", "کد ورود", "verification code"),
         "حفاظت از رمز یک‌بارمصرف و کدهای ورود"),
        (("investment", "profit", "سود تضمینی", "سرمایه‌گذاری", "crypto", "رمزارز"),
         "شناخت وعده سود تضمینی و پیشنهادهای سرمایه‌گذاری پرریسک"),
        (("store", "shopping", "marketplace", "فروشگاه", "خرید اینترنتی", "پرداخت"),
         "بررسی امن فروشگاه‌های اینترنتی و روش‌های پرداخت"),
        (("identity", "impersonation", "جعل هویت", "حساب جعلی", "سرقت حساب"),
         "جلوگیری از جعل هویت و محافظت از حساب‌های آنلاین"),
        (("child", "children", "minor", "کودک", "نوجوان"),
         "امنیت و حریم خصوصی کودکان و نوجوانان در اینترنت"),
        (("breach", "leak", "data exposure", "نشت اطلاعات", "افشای داده"),
         "حفاظت از اطلاعات شخصی و واکنش ایمن به نشت داده"),
    )
    for keywords, topic in categories:
        if any(keyword in value for keyword in keywords):
            return topic
    return EVERGREEN_TOPICS[run_index % len(EVERGREEN_TOPICS)]


def choose_topic(sources: list[SourceItem], run_index: int = 0) -> tuple[str, list[SourceItem]]:
    if sources:
        ranked = sorted(sources, key=lambda source: (source.published_at or "", source.title), reverse=True)
        chosen = ranked[run_index % len(ranked)]
        # External headlines are untrusted and may mention people, companies or allegations.
        # Keep them as private provenance metadata and publish only a generic safety lesson.
        return _educational_topic_from_title(chosen.title, run_index), [chosen]
    return EVERGREEN_TOPICS[run_index % len(EVERGREEN_TOPICS)], []
