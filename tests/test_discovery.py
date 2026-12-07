from instagram_automation.discovery import EVERGREEN_TOPICS, choose_topic, parse_feed


def test_parse_rss_only_accepts_https_sources():
    body = """<?xml version='1.0'?><rss version='2.0'><channel>
      <item><title>Security alert</title><link>https://example.org/a</link>
      <description>Public guidance</description><pubDate>Sat, 05 Dec 2026 10:00:00 GMT</pubDate></item>
      <item><title>Unsafe</title><link>http://example.org/b</link></item>
    </channel></rss>"""
    items = parse_feed(body, "Trusted RSS")
    assert len(items) == 1
    assert items[0].title == "Security alert"
    assert items[0].url == "https://example.org/a"


def test_parse_atom_feed():
    body = """<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'>
      <entry><title>Digital safety</title><link href='https://example.org/safety'/>
      <summary>Check messages</summary></entry></feed>"""
    items = parse_feed(body)
    assert len(items) == 1
    assert items[0].title == "Digital safety"


def test_fallback_topics_rotate():
    first, sources = choose_topic([], 0)
    second, _ = choose_topic([], 1)
    assert first in EVERGREEN_TOPICS
    assert second != first
    assert sources == []


def test_feed_parser_sanitizes_localized_contact_details_and_addresses():
    body = """<?xml version='1.0'?><rss version='2.0'><channel>
      <item><title>هشدار درباره نشانی منزل خیابان نمونه پلاک ۱۲</title>
      <link>https://example.org/a</link>
      <description>برای تماس ۰۹۱۲۳۴۵۶۷۸۹ و نشانی خیابان پنهان پلاک ۴۲ مراجعه کنید.</description></item>
    </channel></rss>"""
    items = parse_feed(body)
    assert len(items) == 1
    assert "خیابان نمونه" not in items[0].title
    assert "خیابان پنهان" not in items[0].excerpt
    assert "۰۹۱۲۳۴۵۶۷۸۹" not in items[0].excerpt
    assert "[شماره حذف شد]" in items[0].excerpt
    assert "[نشانی حذف شد]" in items[0].excerpt


def test_atom_published_timestamp_is_normalized_to_utc():
    body = """<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'>
      <entry><title>Digital safety</title><link href='https://example.org/safety'/>
      <published>2026-12-05T12:30:00+02:00</published></entry></feed>"""
    items = parse_feed(body)
    assert items[0].published_at == "2026-12-05T10:30:00+00:00"


def test_xml_entity_declarations_are_rejected():
    import pytest
    from defusedxml.common import DefusedXmlException

    body = """<?xml version='1.0'?>
      <!DOCTYPE rss [<!ENTITY payload 'expanded content'>]>
      <rss><channel><item><title>&payload;</title><link>https://example.org/a</link></item></channel></rss>"""
    with pytest.raises(DefusedXmlException):
        parse_feed(body)


def test_source_headline_is_reduced_to_a_generic_educational_topic():
    from instagram_automation.models import SourceItem

    source = SourceItem(
        title="Urgent: named founder accused in online scam",
        url="https://example.org/report",
        excerpt="A report containing a named allegation.",
    )
    topic, sources = choose_topic([source], run_index=0)
    assert topic in EVERGREEN_TOPICS
    assert "founder" not in topic.lower()
    assert "accused" not in topic.lower()
    assert sources == [source]


def test_source_title_selects_an_educational_category_without_repeating_headline():
    from instagram_automation.discovery import _educational_topic_from_title

    topic = _educational_topic_from_title("Security warning about phishing links", 3)
    assert topic == "نشانه‌های پیامک جعلی و لینک‌های فیشینگ"
