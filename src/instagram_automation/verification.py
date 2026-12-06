from __future__ import annotations

from dataclasses import asdict, dataclass
from urllib.parse import urlparse

from instagram_automation.models import SourceItem


@dataclass(frozen=True, slots=True)
class VerificationReport:
    source_count: int
    independent_domains: int
    status: str
    factual_claims_allowed: bool
    notes: tuple[str, ...]

    def to_dict(self) -> dict:
        return asdict(self)


def verify_sources(sources: list[SourceItem]) -> VerificationReport:
    """Check provenance and source independence; this is not a truth/credibility verdict."""
    domains: set[str] = set()
    notes: list[str] = []
    for source in sources:
        parsed = urlparse(source.url)
        if parsed.scheme != "https" or not parsed.hostname:
            notes.append("A source URL is not a valid HTTPS URL")
            continue
        domains.add(parsed.hostname.lower().removeprefix("www."))
    if not sources:
        status = "evergreen_education_only"
        notes.append("No external source was collected; publish only general educational guidance")
    elif len(domains) >= 2:
        status = "multiple_domains_collected_not_fact_verified"
        notes.append("Distinct domains were collected; individual claims still require source attribution and review")
    else:
        status = "single_source_context_only"
        notes.append("Only one independent source domain is available; do not make case-specific factual claims")
    return VerificationReport(
        source_count=len(sources),
        independent_domains=len(domains),
        status=status,
        factual_claims_allowed=False,
        notes=tuple(notes),
    )
