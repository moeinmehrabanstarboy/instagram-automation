from instagram_automation.models import SourceItem
from instagram_automation.verification import verify_sources


def test_no_sources_is_evergreen_only():
    report = verify_sources([])
    assert report.status == "evergreen_education_only"
    assert report.factual_claims_allowed is False


def test_single_source_does_not_authorize_case_claims():
    source = SourceItem("Title", "https://example.org/a", "Excerpt")
    report = verify_sources([source])
    assert report.status == "single_source_context_only"
    assert report.independent_domains == 1
    assert report.factual_claims_allowed is False


def test_distinct_domains_are_not_mislabeled_as_fact_verified():
    items = [
        SourceItem("A", "https://one.example/a"),
        SourceItem("B", "https://two.example/b"),
    ]
    report = verify_sources(items)
    assert report.independent_domains == 2
    assert report.status == "multiple_domains_collected_not_fact_verified"
    assert report.factual_claims_allowed is False
