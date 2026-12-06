from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class SourceItem:
    title: str
    url: str
    excerpt: str = ""
    publisher: str = ""
    published_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ContentPackage:
    topic: str
    title_fa: str
    caption_fa: str
    caption_en: str
    slides: list[str]
    reel_script_fa: str
    hashtags_fa: list[str] = field(default_factory=list)
    hashtags_en: list[str] = field(default_factory=list)
    sources: list[SourceItem] = field(default_factory=list)
    generation_mode: str = "gemini"
    generation_warning: str = ""
    status: str = "draft"
    safety_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["sources"] = [source.to_dict() for source in self.sources]
        return result
