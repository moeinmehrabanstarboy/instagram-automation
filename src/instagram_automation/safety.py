from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlsplit

from instagram_automation.models import ContentPackage

_PHONE = re.compile(r"(?<!\d)(?:\+98|0098|0)?(?:9\d{9}|[1-8]\d{9,10})(?!\d)")
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_LONG_ID = re.compile(r"(?<!\d)\d{10,16}(?!\d)")
_IBAN = re.compile(r"\b(?:IR\d{24}|[A-Z]{2}\d{2}[A-Z0-9]{11,30})\b", re.IGNORECASE)
_HANDLE = re.compile(r"(?<![\w.])@[A-Za-z0-9._]{3,30}")
_PHYSICAL_ADDRESS = re.compile(
    r"(?:نشانی|آدرس)\s*(?:منزل|خانه|محل\s*سکونت)|"
    r"(?:خیابان|کوچه|بلوار)\s+[آ-یA-Za-z0-9‌_-]{2,}(?:\s+[آ-یA-Za-z0-9‌_-]{2,}){0,2}|"
    r"(?:پلاک|واحد)\s*[:：]?\s*\d+", re.IGNORECASE
)

# Conservative block-list. These phrases route content to review instead of auto-publishing.
_ACCUSATION_PATTERNS = (
    re.compile(r"\b(?:کلاهبردار|مجرم|سارق|متهم اصلی)\s*[:：]?\s*[آ-یA-Za-z]{2,}", re.IGNORECASE),
    re.compile(r"\b(?:is a scammer|is a criminal|the perpetrator is)\b", re.IGNORECASE),
    re.compile(r"(?:متهم|مجرم|فرد|شخص)\s+(?:به\s+نام|با\s+نام)\s+[آ-یA-Za-z]{2,}", re.IGNORECASE),
    re.compile(
        r"(?:شرکت|فروشگاه|سایت|مؤسسه|سازمان)\s+[آ-یA-Za-z][آ-یA-Za-z0-9‌._-]{1,}(?:\s+[آ-یA-Za-z][آ-یA-Za-z0-9‌._-]{1,}){0,2}\s+(?:کلاهبردار|مجرم|سارق)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b[A-Z][A-Za-z0-9&._-]*(?:\s+[A-Z][A-Za-z0-9&._-]*){0,2}\s+(?:is|are)\s+(?:a\s+)?(?:scam|fraud|criminal|thief)\b",
        re.IGNORECASE,
    ),
)
_PRIVATE_DATA_PATTERNS = (_PHONE, _EMAIL, _IBAN, _PHYSICAL_ADDRESS)


@dataclass(frozen=True, slots=True)
class SafetyResult:
    allowed: bool
    reasons: tuple[str, ...]


def _normalize_digits(value: str) -> str:
    """Normalize Persian and Arabic-Indic digits before checking identifiers."""
    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789",
    )
    return value.translate(translation).replace("ـ", "")


def inspect_text(text: str, *, require_minimum_length: bool = True) -> list[str]:
    text = _normalize_digits(text)
    reasons: list[str] = []
    if require_minimum_length and len(text.strip()) < 12:
        reasons.append("متن بسیار کوتاه یا ناقص است")
    if any(pattern.search(text) for pattern in _PRIVATE_DATA_PATTERNS) or _LONG_ID.search(text):
        reasons.append("احتمال وجود اطلاعات تماس، شناسه یا داده شناسایی‌کننده")
    if _URL.search(text):
        reasons.append("وجود لینک در محتوای تولیدشده نیازمند بررسی منبع و مقصد است")
    if _HANDLE.search(text):
        reasons.append("شناسه حساب کاربری در محتوای خروجی مجاز نیست")
    if any(pattern.search(text) for pattern in _ACCUSATION_PATTERNS):
        reasons.append("احتمال اتهام‌زنی به شخص مشخص")
    if re.search(r"\b(?:کودک|نوجوان|دانش‌آموز)\b", text) and re.search(
        r"\b(?:نام|آدرس|مدرسه|شماره|تصویر|هویت)\b", text
    ):
        reasons.append("ترکیب اشاره به کودک با اطلاعات هویتی نیازمند بررسی")
    return reasons


def _safe_source_url(value: str) -> bool:
    parsed = urlsplit(value)
    try:
        safe_port = parsed.port in (None, 443)
    except ValueError:
        return False
    sensitive = {"token", "access_token", "api_key", "apikey", "secret", "signature", "session", "auth", "code"}
    return bool(
        parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password
        and not parsed.fragment and safe_port
        and not any(key.casefold() in sensitive for key, _ in parse_qsl(parsed.query, keep_blank_values=True))
    )


def evaluate_package(package: ContentPackage, require_sources: bool = False) -> SafetyResult:
    reasons: list[str] = []
    if len(package.slides) < 3 or len(package.slides) > 10:
        reasons.append("تعداد اسلایدها باید بین ۳ تا ۱۰ باشد")
    # Topic is an internal short keyword; apply privacy and allegation checks without
    # requiring it to look like a full paragraph. All publishable fields keep the length gate.
    for reason in inspect_text(package.topic, require_minimum_length=False):
        reasons.append(f"موضوع: {reason}")
    texts = [package.title_fa, package.caption_fa, package.caption_en, package.reel_script_fa, *package.slides]
    for index, text in enumerate(texts, start=2):
        for reason in inspect_text(text):
            reasons.append(f"بخش {index}: {reason}")
    for tag in [*package.hashtags_fa, *package.hashtags_en]:
        if isinstance(tag, str):
            for reason in inspect_text(tag, require_minimum_length=False):
                reasons.append(f"هشتگ: {reason}")
        else:
            reasons.append("هشتگ دارای قالب نامعتبر است")
    if require_sources and not package.sources:
        reasons.append("برای این مسیر وجود حداقل یک منبع الزامی است")
    for source in package.sources:
        if not _safe_source_url(source.url):
            reasons.append("نشانی منبع امن و عمومی نیست")
        for source_text in (source.title, source.excerpt):
            if not source_text.strip():
                continue
            for reason in inspect_text(source_text, require_minimum_length=False):
                reasons.append(f"اطلاعات منبع: {reason}")
    # Any identifying person/organization allegations require a human/legal process, never auto-publish.
    unique = tuple(dict.fromkeys(reasons))
    return SafetyResult(allowed=not unique, reasons=unique)


def sanitize_source_excerpt(value: str, limit: int = 1200) -> str:
    # Normalize localized digits first so Persian/Arabic-Indic contact details
    # are removed before any source metadata can be reused or persisted.
    value = _normalize_digits(value)
    value = _URL.sub("[لینک حذف شد]", value)
    value = _PHONE.sub("[شماره حذف شد]", value)
    value = _EMAIL.sub("[ایمیل حذف شد]", value)
    value = _LONG_ID.sub("[شناسه حذف شد]", value)
    value = _IBAN.sub("[شناسه بانکی حذف شد]", value)
    value = _HANDLE.sub("[شناسه حساب حذف شد]", value)
    value = _PHYSICAL_ADDRESS.sub("[نشانی حذف شد]", value)
    return value[:limit]
