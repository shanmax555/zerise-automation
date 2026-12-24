from __future__ import annotations

import json
import logging
import random
import re
import time
from typing import Any, Optional
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from .config import (
    BAD_IMAGE_PATTERNS,
    MAX_DELAY_SECONDS,
    MAX_PRICE_INR,
    MIN_DELAY_SECONDS,
    MIN_PRICE_INR,
    MIN_RATING,
    REQUEST_TIMEOUT_SECONDS,
    USER_AGENTS,
)
from .discovery import identify_platform
from .models import Product, SearchCandidate

logger = logging.getLogger(__name__)

try:
    from curl_cffi import requests as curl_requests  # type: ignore
except ImportError:  # pragma: no cover
    curl_requests = None  # type: ignore


_IMPERSONATE_PROFILES = ("chrome124", "chrome120", "safari17_0")


def _build_headers() -> dict[str, str]:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate, br",
        "Cache-Control": "no-cache",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
    }


def _polite_sleep() -> None:
    time.sleep(random.uniform(MIN_DELAY_SECONDS, MAX_DELAY_SECONDS))


def fetch_html(url: str, enable_playwright_fallback: bool = False) -> Optional[tuple[str, str]]:
    """Fetch page HTML politely using curl_cffi TLS impersonation, with httpx fallback.

    Returns (final_url, html_text) or None if blocked/failed.
    """
    headers = _build_headers()

    if curl_requests is not None:
        try:
            resp = curl_requests.get(
                url,
                headers=headers,
                impersonate=random.choice(_IMPERSONATE_PROFILES),
                timeout=REQUEST_TIMEOUT_SECONDS,
                allow_redirects=True,
            )
            if resp.status_code == 200 and resp.text:
                return str(resp.url), resp.text
            logger.warning("curl_cffi HTTP %s for %s", resp.status_code, url)
            if resp.status_code in (404, 410):
                return None
        except Exception as exc:
            logger.debug("curl_cffi failed for %s: %s", url, exc)

    try:
        with httpx.Client(follow_redirects=True, timeout=REQUEST_TIMEOUT_SECONDS, headers=headers) as client:
            resp = client.get(url)
            if resp.status_code == 200 and resp.text:
                return str(resp.url), resp.text
            logger.warning("httpx HTTP %s for %s", resp.status_code, url)
    except Exception as exc:
        logger.debug("httpx failed for %s: %s", url, exc)

    if enable_playwright_fallback:
        return _fetch_with_playwright(url)

    return None


def _fetch_with_playwright(url: str) -> Optional[tuple[str, str]]:
    """Optional lightweight headless browser fallback when static fetch is blocked."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError:
        return None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            )
            context = browser.new_context(
                user_agent=random.choice(USER_AGENTS),
                locale="en-IN",
                viewport={"width": 1366, "height": 768},
            )
            page = context.new_page()
            page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            response = page.goto(url, wait_until="domcontentloaded", timeout=20000)
            if not response or response.status >= 400:
                browser.close()
                return None
            page.wait_for_timeout(1500)
            html = page.content()
            final_url = page.url
            browser.close()
            return final_url, html
    except Exception as exc:
        logger.debug("Playwright fallback failed for %s: %s", url, exc)
        return None


def parse_price(value: Any) -> Optional[float]:
    """Parse an INR price from a number or string like '₹1,299' or 'Rs. 499.00'."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        return val if val > 0 else None

    text = str(value).strip()
    if not text:
        return None

    # Prefer explicit currency-prefixed numbers first
    m = re.search(r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)", text, re.IGNORECASE)
    if not m:
        m = re.search(r"([\d,]+(?:\.\d{1,2})?)", text)
    if not m:
        return None

    try:
        val = float(m.group(1).replace(",", ""))
        return val if val > 0 else None
    except ValueError:
        return None


def parse_rating(value: Any) -> Optional[float]:
    """Parse a 0.0-5.0 star rating."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        val = float(value)
        return val if 0.0 < val <= 5.0 else None

    m = re.search(r"([0-5](?:\.\d{1,2})?)", str(value).strip())
    if not m:
        return None
    try:
        val = float(m.group(1))
        return val if 0.0 < val <= 5.0 else None
    except ValueError:
        return None


def is_valid_image_candidate(url: str) -> bool:
    """Filter out obvious non-product images (logos, icons, placeholders, SVGs)."""
    if not url or not isinstance(url, str):
        return False
    u = url.strip()
    if u.startswith("data:") or not u.startswith(("http://", "https://", "//")):
        return False
    lower = u.lower()
    if lower.endswith(".svg") or ".svg?" in lower:
        return False
    return not any(pat in lower for pat in BAD_IMAGE_PATTERNS)


def verify_image_url(url: str) -> bool:
    """Verify image URL returns HTTP 200 and Content-Type: image/*."""
    if not is_valid_image_candidate(url):
        return False

    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    }

    def _check_response(status: int, resp_headers: dict[str, str]) -> Optional[bool]:
        if status == 200:
            ct = (resp_headers.get("content-type") or resp_headers.get("Content-Type") or "").lower()
            if not ct.startswith("image/"):
                return False
            cl = resp_headers.get("content-length") or resp_headers.get("Content-Length")
            if cl and cl.isdigit() and int(cl) < 1024:
                return False
            return True
        if status in (403, 405):
            return None  # try GET fallback
        return False

    if curl_requests is not None:
        try:
            resp = curl_requests.head(
                url,
                headers=headers,
                impersonate=random.choice(_IMPERSONATE_PROFILES),
                timeout=10,
                allow_redirects=True,
            )
            res = _check_response(resp.status_code, dict(resp.headers))
            if res is not None:
                return res
            resp = curl_requests.get(
                url,
                headers=headers,
                impersonate=random.choice(_IMPERSONATE_PROFILES),
                timeout=10,
                allow_redirects=True,
                stream=True,
            )
            res = _check_response(resp.status_code, dict(resp.headers))
            return bool(res)
        except Exception:
            pass

    try:
        with httpx.Client(follow_redirects=True, timeout=10, headers=headers) as client:
            resp = client.head(url)
            res = _check_response(resp.status_code, dict(resp.headers))
            if res is not None:
                return res
            with client.stream("GET", url) as g_resp:
                res = _check_response(g_resp.status_code, dict(g_resp.headers))
                return bool(res)
    except Exception:
        return False


def _extract_json_ld_products(soup: BeautifulSoup) -> list[dict[str, Any]]:
    """Extract Product dicts from application/ld+json script tags."""
    found: list[dict[str, Any]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                _walk(item)
        elif isinstance(node, dict):
            node_type = node.get("@type")
            if node_type == "Product" or (isinstance(node_type, list) and "Product" in node_type):
                found.append(node)
            if "@graph" in node:
                _walk(node["@graph"])

    for script in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.I)}):
        raw = script.string or script.get_text() or ""
        raw = raw.strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
            _walk(data)
        except json.JSONDecodeError:
            continue
    return found


def _collect_images_from_ld(ld_prod: dict[str, Any], base_url: str) -> list[str]:
    imgs: list[str] = []
    raw = ld_prod.get("image")
    items = raw if isinstance(raw, list) else [raw]
    for item in items:
        if isinstance(item, str):
            imgs.append(urljoin(base_url, item.strip()))
        elif isinstance(item, dict):
            u = item.get("url") or item.get("contentUrl")
            if isinstance(u, str):
                imgs.append(urljoin(base_url, u.strip()))
    return imgs


def _clean_title(title: str, platform: str) -> str:
    cleaned = re.sub(r"\s+", " ", title).strip()
    # Strip common storefront suffixes
    cleaned = re.sub(
        r"\s*[-|:]\s*(Buy\s+.*?Online.*|Myntra|Meesho|Flipkart\.com|Flipkart|AJIO\.com|AJIO).*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(rf"\s+on\s+{platform}$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()[:140]


def _extract_myntra_state(html: str) -> dict[str, Any]:
    """Extract embedded pdpData from Myntra HTML if present."""
    result: dict[str, Any] = {}
    m = re.search(r'"pdpData"\s*:\s*(\{.*?\})\s*,\s*"(?:seller|breadcrumbs|seo)"', html, re.DOTALL)
    if not m:
        return result
    try:
        data = json.loads(m.group(1))
        if isinstance(data, dict):
            result["title"] = data.get("name")
            price_info = data.get("price") or {}
            result["price"] = price_info.get("discounted") or price_info.get("mrp")
            result["mrp"] = price_info.get("mrp")
            ratings = data.get("ratings") or {}
            result["rating"] = ratings.get("averageRating")
            media = (data.get("media") or {}).get("albums") or []
            imgs = []
            for album in media:
                for img in album.get("images") or []:
                    if img.get("imageURL"):
                        imgs.append(img["imageURL"])
            result["images"] = imgs
    except Exception:
        pass
    return result


def _extract_next_data_meesho(soup: BeautifulSoup) -> dict[str, Any]:
    """Extract embedded __NEXT_DATA__ from Meesho HTML if present."""
    result: dict[str, Any] = {}
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return result
    try:
        data = json.loads(script.string)
        props = data.get("props", {}).get("pageProps", {})
        details = (
            props.get("initialState", {}).get("product", {}).get("details", {})
            or props.get("productDetails", {})
        )
        if isinstance(details, dict) and details:
            result["title"] = details.get("name")
            result["price"] = details.get("min_product_price") or details.get("price")
            result["mrp"] = details.get("mrp")
            rev = details.get("review_summary") or {}
            result["rating"] = rev.get("average_rating")
            imgs = details.get("images") or []
            if isinstance(imgs, list):
                result["images"] = [i for i in imgs if isinstance(i, str)]
    except Exception:
        pass
    return result


def extract_product_from_html(
    html: str,
    url: str,
    platform: str,
    category: str,
    fallback_title: str = "",
    fallback_snippet: str = "",
    verify_images: bool = True,
) -> Optional[Product]:
    """Parse HTML into a verified Product, enforcing price, rating, and image rules."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")

    title: Optional[str] = None
    price: Optional[float] = None
    mrp: Optional[float] = None
    rating: Optional[float] = None
    discount_pct: Optional[int] = None
    image_candidates: list[str] = []

    # 1. JSON-LD extraction
    for ld in _extract_json_ld_products(soup):
        if not title and isinstance(ld.get("name"), str):
            title = ld["name"]
        image_candidates.extend(_collect_images_from_ld(ld, url))

        offers = ld.get("offers")
        offer_list = offers if isinstance(offers, list) else ([offers] if isinstance(offers, dict) else [])
        for offer in offer_list:
            if not isinstance(offer, dict):
                continue
            p = parse_price(offer.get("price") or offer.get("lowPrice"))
            if p is not None:
                price = p
                break

        agg = ld.get("aggregateRating")
        if isinstance(agg, dict) and rating is None:
            rating = parse_rating(agg.get("ratingValue"))

    # 2. OpenGraph / Meta tags
    def _meta(prop: str, attr: str = "property") -> Optional[str]:
        tag = soup.find("meta", attrs={attr: prop})
        if tag and tag.get("content"):
            return str(tag["content"]).strip()
        return None

    if not title:
        title = _meta("og:title") or _meta("twitter:title", "name")
        if not title and soup.title and soup.title.string:
            title = soup.title.string.strip()

    for og_key, og_attr in (
        ("og:image:secure_url", "property"),
        ("og:image", "property"),
        ("twitter:image", "name"),
    ):
        og_img = _meta(og_key, og_attr)
        if og_img:
            image_candidates.append(urljoin(url, og_img))

    if price is None:
        for p_key in ("product:price:amount", "og:price:amount"):
            p_val = parse_price(_meta(p_key))
            if p_val is not None:
                price = p_val
                break

    # 3. Platform-specific embedded state
    if platform == "Myntra":
        myntra_data = _extract_myntra_state(html)
        title = title or myntra_data.get("title")
        price = price or parse_price(myntra_data.get("price"))
        mrp = mrp or parse_price(myntra_data.get("mrp"))
        rating = rating if rating is not None else parse_rating(myntra_data.get("rating"))
        image_candidates.extend(myntra_data.get("images") or [])
    elif platform == "Meesho":
        meesho_data = _extract_next_data_meesho(soup)
        title = title or meesho_data.get("title")
        price = price or parse_price(meesho_data.get("price"))
        mrp = mrp or parse_price(meesho_data.get("mrp"))
        rating = rating if rating is not None else parse_rating(meesho_data.get("rating"))
        image_candidates.extend(meesho_data.get("images") or [])

    # 4. Fallback regex on page text / snippet for price & discount
    page_text = soup.get_text(" ", strip=True)
    if price is None:
        m_price = re.search(r"₹\s*([\d,]+)", page_text)
        if m_price:
            price = parse_price(m_price.group(0))
    if price is None and fallback_snippet:
        m_snip = re.search(r"(?:₹|rs\.?)\s*([\d,]+)", fallback_snippet, re.IGNORECASE)
        if m_snip:
            price = parse_price(m_snip.group(0))

    if mrp and price and mrp > price:
        discount_pct = int(round(((mrp - price) / mrp) * 100))
    else:
        m_disc = re.search(r"\b(\d{1,2})%\s*off\b", page_text, re.IGNORECASE)
        if m_disc:
            discount_pct = int(m_disc.group(1))

    # Enforce strict price bounds: ₹100 - ₹2,000 inclusive
    if price is None or price < MIN_PRICE_INR or price > MAX_PRICE_INR:
        logger.debug("Dropped %s due to price=%s", url, price)
        return None

    # Enforce strict rating rule: drop ONLY if clearly shown and < 3.5; else N/A
    if rating is not None and rating < MIN_RATING:
        logger.debug("Dropped %s due to low rating=%s", url, rating)
        return None
    rating_display = f"{rating:.1f}★" if rating is not None else "Rating: N/A"

    # Title cleanup
    final_title = _clean_title(title or fallback_title or "Trending Aesthetic Pick", platform)
    if not final_title:
        return None

    # Deduplicate and verify image URLs
    deduped_imgs: list[str] = []
    seen_img: set[str] = set()
    for img in image_candidates:
        if img.startswith("//"):
            img = "https:" + img
        if img not in seen_img and is_valid_image_candidate(img):
            seen_img.add(img)
            deduped_imgs.append(img)

    verified_image: Optional[str] = None
    for img_url in deduped_imgs[:5]:
        if not verify_images or verify_image_url(img_url):
            verified_image = img_url
            break

    if not verified_image:
        logger.debug("Dropped %s due to no verified product image", url)
        return None

    return Product(
        title=final_title,
        category=category,
        platform=platform,
        price_inr=round(price, 2),
        url=url,
        image_url=verified_image,
        rating=round(rating, 2) if rating is not None else None,
        rating_display=rating_display,
        discount_pct=discount_pct,
    )


def _is_waf_block_page(html_text: str) -> bool:
    """Detect tiny Akamai/Cloudflare block pages (e.g., Myntra 483-byte Site Maintenance)."""
    if len(html_text) < 2000:
        lower = html_text.lower()
        if any(marker in lower for marker in ("site maintenance", "access denied", "attention required", "just a moment")):
            return True
    return False


def _find_image_via_search(title: str, platform: str) -> Optional[str]:
    """Discover and HTTP-200 verify a product image via Bing Image Search when storefront HTML is WAF-blocked."""
    import html as html_lib
    from urllib.parse import quote_plus

    query = f"{title} {platform}".strip()
    search_url = f"https://www.bing.com/images/search?q={quote_plus(query)}"
    headers = _build_headers()
    raw_html = ""

    if curl_requests is not None:
        try:
            resp = curl_requests.get(
                search_url,
                headers=headers,
                impersonate=random.choice(_IMPERSONATE_PROFILES),
                timeout=12,
                allow_redirects=True,
            )
            if resp.status_code == 200:
                raw_html = resp.text
        except Exception:
            pass

    if not raw_html:
        try:
            with httpx.Client(follow_redirects=True, timeout=12, headers=headers) as client:
                resp = client.get(search_url)
                if resp.status_code == 200:
                    raw_html = resp.text
        except Exception:
            return None

    if not raw_html:
        return None

    unescaped = html_lib.unescape(raw_html)
    murls = re.findall(r'"murl"\s*:\s*"(https?://[^"]+)"', unescaped)
    if not murls:
        return None

    # Prioritize platform CDNs, strictly exclude Amazon/non-product images
    cdn_hints = {
        "Myntra": ("myntassets.com",),
        "Meesho": ("meesho.com",),
        "Flipkart": ("flixcart.com",),
        "Ajio": ("ajio.com",),
    }.get(platform, ())

    preferred: list[str] = []
    others: list[str] = []
    for u in murls:
        low = u.lower()
        if "amazon." in low or "media-amazon" in low or "amzn." in low:
            continue
        if not is_valid_image_candidate(u):
            continue
        if any(h in low for h in cdn_hints):
            preferred.append(u)
        else:
            others.append(u)

    for img_url in (preferred + others)[:6]:
        if verify_image_url(img_url):
            return img_url
    return None


def _verify_from_search_metadata(candidate: SearchCandidate) -> Optional[Product]:
    """Fallback when storefront HTML is WAF-blocked on cloud IPs: verify price/rating from snippet and image via search."""
    combined = f"{candidate.title} {candidate.snippet}"
    price = parse_price(combined)
    if price is None or price < MIN_PRICE_INR or price > MAX_PRICE_INR:
        return None

    rating: Optional[float] = None
    m_rat = re.search(r"\b([0-5]\.\d)\s*(?:★|stars?|out of 5|/5)\b", combined, re.IGNORECASE)
    if m_rat:
        rating = parse_rating(m_rat.group(1))
    if rating is not None and rating < MIN_RATING:
        return None
    rating_display = f"{rating:.1f}★" if rating is not None else "Rating: N/A"

    discount_pct: Optional[int] = None
    m_disc = re.search(r"\b(\d{1,2})%\s*off\b", combined, re.IGNORECASE)
    if m_disc:
        discount_pct = int(m_disc.group(1))

    clean_title = _clean_title(candidate.title or "Trending Aesthetic Pick", candidate.platform)
    if not clean_title:
        return None

    verified_image = _find_image_via_search(clean_title, candidate.platform)
    if not verified_image:
        return None

    return Product(
        title=clean_title,
        category=candidate.category,
        platform=candidate.platform,
        price_inr=round(price, 2),
        url=candidate.url,
        image_url=verified_image,
        rating=round(rating, 2) if rating is not None else None,
        rating_display=rating_display,
        discount_pct=discount_pct,
    )


def verify_candidate(
    candidate: SearchCandidate,
    enable_playwright_fallback: bool = False,
) -> Optional[Product]:
    """Fetch and verify a single SearchCandidate politely, falling back to search metadata if WAF-blocked."""
    _polite_sleep()
    fetched = fetch_html(candidate.url, enable_playwright_fallback=enable_playwright_fallback)
    if fetched:
        final_url, html = fetched
        if not _is_waf_block_page(html):
            platform = identify_platform(final_url)
            if platform:
                prod = extract_product_from_html(
                    html=html,
                    url=candidate.url,
                    platform=platform,
                    category=candidate.category,
                    fallback_title=candidate.title,
                    fallback_snippet=candidate.snippet,
                    verify_images=True,
                )
                if prod is not None:
                    return prod

    return _verify_from_search_metadata(candidate)
