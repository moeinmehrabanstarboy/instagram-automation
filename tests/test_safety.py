from instagram_automation.models import ContentPackage
from instagram_automation.providers.gemini import _fallback_package
from instagram_automation.safety import evaluate_package, inspect_text, sanitize_source_excerpt


def test_fallback_package_passes_safety():
    package = _fallback_package("آموزش تشخیص پیام‌های مشکوک", [])
    result = evaluate_package(package)
    assert result.allowed, result.reasons


def test_personal_phone_is_blocked():
    reasons = inspect_text("برای اطلاعات بیشتر با 09123456789 تماس بگیرید")
    assert any("اطلاعات تماس" in reason for reason in reasons)


def test_personal_email_is_blocked():
    reasons = inspect_text("برای پیگیری user@example.com را ببینید")
    assert any("اطلاعات تماس" in reason for reason in reasons)


def test_accusation_of_named_person_is_blocked():
    package = ContentPackage(
        topic="topic",
        title_fa="گزارش مهم درباره یک موضوع عمومی",
        caption_fa="این فرد کلاهبردار علی است و باید شناخته شود.",
        caption_en="This is general educational information for public awareness.",
        slides=["این اسلاید درباره یک روش پیشگیری مهم توضیح می‌دهد." for _ in range(3)],
        reel_script_fa="در این ویدئو درباره روش‌های امن پیشگیری و بررسی پیام‌های ناشناس صحبت می‌کنیم.",
    )
    result = evaluate_package(package)
    assert not result.allowed
    assert any("اتهام‌زنی" in reason for reason in result.reasons)


def test_source_excerpt_removes_contact_details():
    output = sanitize_source_excerpt("شماره 09123456789 و user@example.com")
    assert "09123456789" not in output
    assert "user@example.com" not in output


def test_source_excerpt_removes_persian_digit_phone_numbers():
    output = sanitize_source_excerpt("برای تماس با ما ۰۹۱۲۳۴۵۶۷۸۹ تماس بگیرید")
    assert "۰۹۱۲۳۴۵۶۷۸۹" not in output
    assert "[شماره حذف شد]" in output


def test_source_excerpt_removes_physical_addresses():
    output = sanitize_source_excerpt("نشانی منزل: خیابان نمونه پلاک ۱۲، واحد ۳")
    assert "خیابان نمونه" not in output
    assert "پلاک 12" not in output
    assert "[نشانی حذف شد]" in output


def test_generated_publication_blocks_urls_and_social_handles():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.caption_fa += "\nبرای اطلاعات بیشتر به https://example.com مراجعه کنید"
    package.caption_en += " @example_user"
    result = evaluate_package(package)
    assert not result.allowed
    assert any("لینک" in reason for reason in result.reasons)
    assert any("شناسه حساب" in reason for reason in result.reasons)


def test_generated_publication_blocks_long_identifiers():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.caption_fa += " شناسه نمونه 1234567890123456"
    result = evaluate_package(package)
    assert not result.allowed
    assert any("شناسه" in reason for reason in result.reasons)


def test_source_metadata_can_have_empty_excerpt_without_blocking_education():
    from instagram_automation.models import SourceItem

    package = _fallback_package(
        "نشانه‌های پیامک جعلی و لینک‌های فیشینگ",
        [SourceItem(title="Security alert", url="https://example.org/advisory", excerpt="")],
    )
    result = evaluate_package(package)
    assert result.allowed, result.reasons


def test_source_with_private_address_is_blocked():
    from instagram_automation.models import SourceItem

    package = _fallback_package(
        "روش‌های امن نگهداری شواهد کلاهبرداری اینترنتی",
        [SourceItem(
            title="Security alert from public source",
            url="https://example.org/advisory",
            excerpt="گزارش حاوی نشانی منزل خیابان نمونه پلاک ۱۲ است.",
        )],
    )
    result = evaluate_package(package)
    assert not result.allowed
    assert any("اطلاعات منبع" in reason for reason in result.reasons)


def test_unsafe_source_url_is_rejected_by_publication_gate():
    from instagram_automation.models import SourceItem

    package = _fallback_package(
        "روش‌های امن نگهداری شواهد کلاهبرداری اینترنتی",
        [SourceItem(title="Security alert", url="https://example.org/advisory?access_token=secret")],
    )
    result = evaluate_package(package)
    assert not result.allowed
    assert any("نشانی منبع امن" in reason for reason in result.reasons)


def test_persian_digit_phone_number_is_blocked():
    reasons = inspect_text("برای اطلاعات بیشتر با ۰۹۱۲۳۴۵۶۷۸۹ تماس بگیرید")
    assert any("اطلاعات تماس" in reason for reason in reasons)


def test_arabic_indic_long_identifier_is_blocked():
    reasons = inspect_text("شناسه پرونده ١٢٣٤٥٦٧٨٩٠١٢٣٤٥٦")
    assert any("شناسه" in reason for reason in reasons)


def test_named_company_accusation_is_blocked_in_both_languages():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.caption_fa += " شرکت نمونه کلاهبردار است."
    package.caption_en += " Acme Example is a fraud."
    result = evaluate_package(package)
    assert not result.allowed
    assert any("اتهام‌زنی" in reason for reason in result.reasons)


def test_private_identifier_inside_hashtag_is_blocked():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.hashtags_fa.append("#09123456789")
    result = evaluate_package(package)
    assert not result.allowed
    assert any("هشتگ" in reason and "اطلاعات تماس" in reason for reason in result.reasons)


def test_url_inside_hashtag_is_blocked():
    package = _fallback_package("آموزش امنیت دیجیتال", [])
    package.hashtags_en.append("#https://example.com")
    result = evaluate_package(package)
    assert not result.allowed
    assert any("هشتگ" in reason and "لینک" in reason for reason in result.reasons)
