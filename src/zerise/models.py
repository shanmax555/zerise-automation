from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class SearchCandidate:
    """Raw candidate discovered via search engine before page verification."""

    url: str
    title: str
    snippet: str
    platform: str
    category: str
    query: str


@dataclass
class Product:
    """Verified product ready for curation, export, and Telegram delivery."""

    title: str
    category: str
    platform: str
    price_inr: float
    url: str
    image_url: str
    rating: Optional[float] = None
    rating_display: str = "Rating: N/A"
    discount_pct: Optional[int] = None
    aesthetic_score: Optional[int] = None
    aesthetic_note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DailyCopy:
    """Gemini-generated Instagram hooks and captions for Zérise."""

    hooks: list[str] = field(default_factory=list)
    captions: list[str] = field(default_factory=list)
    hashtags: str = ""
