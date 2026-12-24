from __future__ import annotations

import json
import logging
import re
from typing import Optional

from .config import BRAND_NAME
from .models import DailyCopy, Product

logger = logging.getLogger(__name__)

try:
    from google import genai  # type: ignore
    from google.genai import types  # type: ignore
except ImportError:  # pragma: no cover
    genai = None  # type: ignore
    types = None  # type: ignore

_GEMINI_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash")


def _extract_json_block(text: str) -> Optional[dict]:
    """Extract JSON object from raw LLM response (handles ```json fences)."""
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _call_gemini(prompt: str, api_key: str) -> Optional[str]:
    if not api_key or genai is None:
        return None

    client = genai.Client(api_key=api_key)
    for model_name in _GEMINI_MODELS:
        try:
            config = (
                types.GenerateContentConfig(response_mime_type="application/json", temperature=0.7)
                if types is not None
                else None
            )
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=config,
            )
            if response and response.text:
                return response.text
        except Exception as exc:
            logger.warning("Gemini model %s failed: %s", model_name, exc)
            continue
    return None


def curate_aesthetic_products(
    products: list[Product],
    target_count: int,
    gemini_api_key: str,
) -> list[Product]:
    """Rank and filter candidates for aesthetic / Pinterest-worthy appeal via Gemini."""
    if not products:
        return []

    if not gemini_api_key or genai is None:
        logger.info("Gemini API key not configured; keeping %d verified products.", min(len(products), target_count))
        return products[:target_count]

    payload = [
        {
            "index": i,
            "title": p.title,
            "category": p.category,
            "platform": p.platform,
            "price_inr": p.price_inr,
        }
        for i, p in enumerate(products)
    ]

    prompt = (
        f"You are the fashion & lifestyle creative director for {BRAND_NAME}, an aesthetic Indian "
        "Pinterest-inspired affiliate brand.\n"
        "Score each product from 1 to 10 on aesthetic, trendy, Pinterest-worthy appeal for Gen-Z and "
        "millennial shoppers in India.\n"
        "Return ONLY valid JSON in this exact format:\n"
        '{"scores": [{"index": 0, "score": 9, "note": "short 4-word vibe"}]}\n\n'
        f"Products:\n{json.dumps(payload, ensure_ascii=False)}"
    )

    raw = _call_gemini(prompt, gemini_api_key)
    if not raw:
        return products[:target_count]

    parsed = _extract_json_block(raw)
    if not parsed or not isinstance(parsed.get("scores"), list):
        return products[:target_count]

    score_map: dict[int, tuple[int, str]] = {}
    for entry in parsed["scores"]:
        if isinstance(entry, dict) and isinstance(entry.get("index"), int):
            idx = entry["index"]
            sc = entry.get("score", 7)
            try:
                sc_int = int(sc)
            except (TypeError, ValueError):
                sc_int = 7
            note = str(entry.get("note", "")).strip()[:60]
            score_map[idx] = (sc_int, note)

    for i, p in enumerate(products):
        if i in score_map:
            p.aesthetic_score, p.aesthetic_note = score_map[i]
        else:
            p.aesthetic_score = 7

    ranked = sorted(products, key=lambda x: (x.aesthetic_score or 0), reverse=True)
    return ranked[:target_count]


def _fallback_copy(products: list[Product]) -> DailyCopy:
    min_p = int(min((p.price_inr for p in products), default=199))
    max_p = int(max((p.price_inr for p in products), default=1999))
    return DailyCopy(
        hooks=[
            f"Pinterest-worthy finds under ₹{max_p} you didn't know you needed",
            f"Building an aesthetic wardrobe starting at just ₹{min_p}",
            "Save this before these trendy pieces sell out",
            "Minimal, effortless & budget-friendly — today's Zérise edit",
        ],
        captions=[
            (
                f"Curated for your soft-aesthetic era. From everyday kurtis to clean streetwear "
                f"and desk details, every piece in today's {BRAND_NAME} edit is under ₹{max_p}. "
                "Comment 'LINK' to get yours."
            ),
            (
                "Good taste doesn't need a luxury price tag. Swipe through today's handpicked "
                f"Myntra, Ajio, Meesho & Flipkart gems (₹{min_p}–₹{max_p})."
            ),
            (
                f"Your daily dose of wearable aesthetics by {BRAND_NAME}. "
                "Save for your next outfit inspo & comment 'WANT' for direct links."
            ),
        ],
        hashtags=(
            "#Zerise #AestheticFinds #IndianFashion #BudgetFashionIndia #PinterestInspired "
            "#KurtiEdit #StreetwearIndia #MinimalAesthetic #AffordableStyle #OOTDIndia"
        ),
    )


def generate_daily_copy(products: list[Product], gemini_api_key: str) -> DailyCopy:
    """Generate 3-5 Reel/Carousel hooks and 3 aesthetic Instagram captions for Zérise."""
    if not products or not gemini_api_key or genai is None:
        return _fallback_copy(products)

    sample = [
        {
            "title": p.title,
            "category": p.category,
            "platform": p.platform,
            "price_inr": p.price_inr,
        }
        for p in products[:25]
    ]

    prompt = (
        f"You are the social media copywriter for {BRAND_NAME}, an aesthetic Indian fashion & lifestyle "
        "affiliate brand on Instagram.\n"
        "Based on today's curated finds (₹100–₹2,000), write:\n"
        "1. 'hooks': 4 punchy, scroll-stopping Reel/Carousel hooks tailored to today's items.\n"
        "2. 'captions': 3 aesthetic Instagram captions (minimal, classy, Gen-Z friendly, mentioning "
        f"{BRAND_NAME} and inviting viewers to comment for links).\n"
        "3. 'hashtags': 10-12 relevant niche hashtags as a single string.\n\n"
        "Return ONLY valid JSON with keys: hooks (list of strings), captions (list of strings), hashtags (string).\n\n"
        f"Today's finds sample:\n{json.dumps(sample, ensure_ascii=False)}"
    )

    raw = _call_gemini(prompt, gemini_api_key)
    if not raw:
        return _fallback_copy(products)

    parsed = _extract_json_block(raw)
    if not parsed:
        return _fallback_copy(products)

    hooks = [str(h).strip() for h in (parsed.get("hooks") or []) if str(h).strip()][:5]
    captions = [str(c).strip() for c in (parsed.get("captions") or []) if str(c).strip()][:3]
    hashtags = str(parsed.get("hashtags") or "").strip()

    if not hooks or not captions:
        return _fallback_copy(products)

    return DailyCopy(hooks=hooks, captions=captions, hashtags=hashtags)
