from __future__ import annotations

import logging
import random
import re
import time
from typing import Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from .config import (
    ALLOWED_PLATFORMS,
    CATEGORY_SEARCH_QUERIES,
    EXCLUDED_DOMAIN_KEYWORDS,
    MAX_DELAY_SECONDS,
    MIN_DELAY_SECONDS,
)
from .models import SearchCandidate

logger = logging.getLogger(__name__)

try:
    from ddgs import DDGS  # type: ignore
except ImportError:
    try:
        from duckduckgo_search import DDGS  # type: ignore
    except ImportError:  # pragma: no cover
        DDGS = None  # type: ignore


_NON_PRODUCT_PATH_SEGMENTS = (
    "/login",
    "/signup",
    "/cart",
    "/checkout",
    "/wishlist",
    "/account",
    "/help",
    "/faq",
    "/about",
    "/contact",
    "/privacy",
    "/terms",
    "/careers",
    "/blog",
    "/studio",
    "/seller",
    "/offers",
    "/gift-card",
)


def identify_platform(url: str) -> Optional[str]:
    """Return canonical platform name if URL is strictly on an allowed domain, else None."""
    if not url:
        return None
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return None

    host = parsed.netloc.lower().split(":")[0]
    if not host:
        return None

    # Explicit exclusion check (Amazon and any non-allowed platforms)
    for excluded in EXCLUDED_DOMAIN_KEYWORDS:
        if excluded in host:
            return None

    for platform, domains in ALLOWED_PLATFORMS.items():
        for domain in domains:
            if host == domain or host.endswith(f".{domain}"):
                return platform

    return None


def normalize_url(url: str) -> str:
    """Normalize a product URL by stripping tracking parameters and fragments."""
    parsed = urlparse(url.strip())
    scheme = "https"
    netloc = parsed.netloc.lower()
    path = re.sub(r"/+$", "", parsed.path) or "/"

    platform = identify_platform(url)
    query = ""
    if platform == "Flipkart" and parsed.query:
        qs = parse_qs(parsed.query)
        kept = {}
        if "pid" in qs and qs["pid"]:
            kept["pid"] = qs["pid"][0]
        if kept:
            query = urlencode(kept)

    return urlunparse((scheme, netloc, path, "", query, ""))


def is_likely_product_url(url: str, platform: str) -> bool:
    """Filter out homepages, category listings, and utility pages."""
    parsed = urlparse(url)
    path = parsed.path.lower()

    if not path or path == "/":
        return False

    for bad in _NON_PRODUCT_PATH_SEGMENTS:
        if bad in path:
            return False

    if platform == "Myntra":
        return "/buy" in path or bool(re.search(r"/\d{5,}(/|$)", path))
    if platform == "Meesho":
        return "/p/" in path
    if platform == "Flipkart":
        return "/p/" in path or "pid=" in parsed.query.lower()
    if platform == "Ajio":
        return "/p/" in path

    return False


def _run_ddg_search(query: str, max_results: int = 15) -> list[dict]:
    """Execute a search politely across yahoo/google/auto backends."""
    if DDGS is None:
        raise RuntimeError("Neither 'ddgs' nor 'duckduckgo-search' is installed.")

    for backend in ("yahoo", "google", "auto"):
        try:
            with DDGS() as ddgs:
                raw = ddgs.text(query, region="in-en", max_results=max_results, backend=backend)
                if raw:
                    filtered = [
                        r for r in raw
                        if "bing.com/aclick" not in (r.get("href") or r.get("url") or "")
                    ]
                    if filtered:
                        return filtered
        except Exception as exc:
            logger.debug("Search backend '%s' failed for (%s): %s", backend, query, exc)
            continue
    return []


def discover_candidates(
    category: str,
    seen_urls: set[str],
    max_results_per_query: int = 15,
) -> list[SearchCandidate]:
    """Discover product candidates for a category via search-engine queries."""
    queries = CATEGORY_SEARCH_QUERIES.get(category, [])
    if not queries:
        return []

    candidates: list[SearchCandidate] = []
    local_seen: set[str] = set()

    for idx, (expected_platform, query) in enumerate(queries):
        if idx > 0:
            delay = random.uniform(MIN_DELAY_SECONDS, MAX_DELAY_SECONDS)
            time.sleep(delay)

        try:
            hits = _run_ddg_search(query, max_results=max_results_per_query)
            logger.info("Query [%s] returned %d hits", query, len(hits))
        except Exception as exc:
            logger.warning("Search query failed (%s): %s", query, exc)
            continue

        for hit in hits:
            raw_url = hit.get("href") or hit.get("url") or ""
            platform = identify_platform(raw_url)
            if not platform:
                continue
            if not is_likely_product_url(raw_url, platform):
                continue

            norm_url = normalize_url(raw_url)
            if norm_url in seen_urls or norm_url in local_seen:
                continue

            local_seen.add(norm_url)
            candidates.append(
                SearchCandidate(
                    url=norm_url,
                    title=(hit.get("title") or "").strip(),
                    snippet=(hit.get("body") or hit.get("snippet") or "").strip(),
                    platform=platform or expected_platform,
                    category=category,
                    query=query,
                )
            )

    return candidates
