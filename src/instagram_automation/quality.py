from __future__ import annotations

import re
from dataclasses import dataclass

from instagram_automation.models import ContentPackage

# Instagram caption maximum is 2,200 characters. Keep a little headroom for
# platform-side normalization and future attribution text.
MAX_CAPTION_LENGTH = 2_100
_HASHTAG = re.compile(r"^#[\w\u200c]+$", re.UNICODE)


@dataclass(frozen=True, slots=True)
class QualityReport:
    passed: bool
    issues: tuple[str, ...]


def combined_caption(package: ContentPackage) -> str:
    """Build the exact bilingual caption that the publisher will submit."""
    sections = [
        package.caption_fa.strip(),
        " ".join(tag.strip() for tag in package.hashtags_fa),
        package.caption_en.strip(),
        " ".join(tag.strip() for tag in package.hashtags_en),
    ]
    return "\n\n".join(section for section in sections if section)


def check_content_quality(package: ContentPackage) -> QualityReport:
    issues: list[str] = []
    if not 6 <= len(package.title_fa) <= 100:
        issues.append("عنوان فارسی باید بین ۶ تا ۱۰۰ نویسه باشد")
    if len(package.caption_fa.strip()) < 60:
        issues.append("کپشن فارسی کوتاه یا ناقص است")
    if len(package.caption_en.strip()) < 60:
        issues.append("کپشن انگلیسی کوتاه یا ناقص است")
    if len(combined_caption(package)) > MAX_CAPTION_LENGTH:
        issues.append(f"کپشن دوزبانه نباید از {MAX_CAPTION_LENGTH} نویسه بیشتر شود")
    if not 5 <= len(package.slides) <= 10:
        issues.append("تعداد اسلایدها باید بین ۵ تا ۱۰ باشد")
    if any(not isinstance(slide, str) or not 12 <= len(slide.strip()) <= 220 for slide in package.slides):
        issues.append("حداقل یکی از اسلایدها طول یا قالب نامناسب دارد")
    if len(package.reel_script_fa.strip()) < 60:
        issues.append("سناریوی ریلز کوتاه یا ناقص است")

    all_tags: list[str] = []
    for language, tags in (("فارسی", package.hashtags_fa), ("انگلیسی", package.hashtags_en)):
        if not isinstance(tags, list) or not 3 <= len(tags) <= 12:
            issues.append(f"تعداد هشتگ‌های {language} باید بین ۳ تا ۱۲ باشد")
            continue
        if any(not isinstance(tag, str) or not _HASHTAG.fullmatch(tag.strip()) or len(tag.strip()) > 40 for tag in tags):
            issues.append(f"حداقل یکی از هشتگ‌های {language} قالب نامعتبر دارد")
        all_tags.extend(tag.strip().casefold() for tag in tags if isinstance(tag, str))

    if len(all_tags) != len(set(all_tags)):
        issues.append("هشتگ تکراری وجود دارد")
    return QualityReport(passed=not issues, issues=tuple(issues))
