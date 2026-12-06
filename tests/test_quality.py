from instagram_automation.models import ContentPackage
from instagram_automation.providers.gemini import _fallback_package
from instagram_automation.quality import check_content_quality


def test_fallback_package_meets_quality_baseline():
    report = check_content_quality(_fallback_package("آموزش امنیت دیجیتال", []))
    assert report.passed, report.issues


def test_incomplete_caption_is_rejected():
    package = ContentPackage(
        topic="topic", title_fa="عنوان آموزشی", caption_fa="کم", caption_en="Short",
        slides=["این یک اسلاید آموزشی است." for _ in range(5)],
        reel_script_fa="این یک سناریوی آموزشی کامل است که درباره پیشگیری از کلاهبرداری توضیح می‌دهد.",
    )
    report = check_content_quality(package)
    assert not report.passed
    assert any("کپشن" in issue for issue in report.issues)


def test_combined_caption_length_is_checked():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.caption_en = "A" * 1800
    report = check_content_quality(package)
    assert not report.passed
    assert any("نویسه" in issue for issue in report.issues)


def test_duplicate_hashtag_is_rejected_case_insensitively():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.hashtags_en[0] = package.hashtags_fa[0].lower()
    report = check_content_quality(package)
    assert not report.passed
    assert "هشتگ تکراری وجود دارد" in report.issues


def test_malformed_hashtag_is_rejected():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.hashtags_fa[0] = "tag with spaces"
    report = check_content_quality(package)
    assert not report.passed
    assert any("قالب نامعتبر" in issue for issue in report.issues)
