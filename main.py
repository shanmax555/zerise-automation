from __future__ import annotations

import argparse
import logging
import sys
from collections import defaultdict

from dotenv import load_dotenv

from src.zerise.config import CATEGORY_QUOTAS, Settings
from src.zerise.curator import curate_aesthetic_products, generate_daily_copy
from src.zerise.discovery import discover_candidates
from src.zerise.exporter import export_daily_archive
from src.zerise.extractor import verify_candidate
from src.zerise.history import get_seen_urls, load_history, update_history
from src.zerise.models import Product
from src.zerise.telegram_bot import send_daily_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("zerise.main")


def _interleave_by_platform(candidates: list) -> list:
    """Round-robin interleave candidates across platforms so one site doesn't dominate."""
    buckets: dict[str, list] = defaultdict(list)
    for c in candidates:
        buckets[c.platform].append(c)

    interleaved = []
    while any(buckets.values()):
        for plat in list(buckets.keys()):
            if buckets[plat]:
                interleaved.append(buckets[plat].pop(0))
            else:
                del buckets[plat]
    return interleaved


def run_pipeline(settings: Settings, max_results_per_query: int = 15) -> int:
    history = load_history(settings.history_path)
    seen_urls = get_seen_urls(history)
    logger.info("Loaded %d previously seen URLs from %s", len(seen_urls), settings.history_path)

    all_curated: list[Product] = []

    for category, quota in CATEGORY_QUOTAS.items():
        logger.info("=== Discovering category: %s (quota=%d) ===", category, quota)
        candidates = discover_candidates(
            category=category,
            seen_urls=seen_urls,
            max_results_per_query=max_results_per_query,
        )
        candidates = _interleave_by_platform(candidates)
        logger.info("Found %d unique candidates for %s", len(candidates), category)

        # Gather up to 1.4x quota verified products so Gemini has room to curate top aesthetic picks
        buffer_target = int(quota * 1.4) + 2
        verified: list[Product] = []
        for cand in candidates:
            if len(verified) >= buffer_target:
                break
            prod = verify_candidate(
                cand,
                enable_playwright_fallback=settings.enable_playwright_fallback,
            )
            if prod is not None:
                verified.append(prod)
                seen_urls.add(prod.url)
                logger.info(
                    "Verified [%d/%d] (%s) %s — ₹%.0f (%s)",
                    len(verified),
                    quota,
                    prod.platform,
                    prod.title[:50],
                    prod.price_inr,
                    prod.rating_display,
                )

        curated = curate_aesthetic_products(
            products=verified,
            target_count=quota,
            gemini_api_key=settings.gemini_api_key,
        )
        logger.info("Curated %d/%d items for %s", len(curated), quota, category)
        all_curated.extend(curated)

    if not all_curated:
        logger.error("No products verified in this run; skipping Telegram delivery & history update.")
        return 1

    copy = generate_daily_copy(all_curated, settings.gemini_api_key)
    json_path, csv_path = export_daily_archive(all_curated, copy, settings.output_dir)
    logger.info("Exported daily archive: %s and %s", json_path, csv_path)

    if settings.dry_run:
        logger.info("Dry-run enabled: skipping Telegram delivery and history.json commit update.")
        return 0

    sent = send_daily_report(
        token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
        products=all_curated,
        copy=copy,
        csv_path=csv_path,
    )
    if not sent:
        logger.error("Telegram delivery failed; history.json will not be updated.")
        return 1

    update_history(settings.history_path, history, all_curated)
    logger.info("Updated %s with %d new products.", settings.history_path, len(all_curated))
    return 0


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Zérise Daily Fashion & Lifestyle Affiliate Automation")
    parser.add_argument("--dry-run", action="store_true", help="Run discovery & export without sending to Telegram or mutating history.json")
    parser.add_argument("--max-results-per-query", type=int, default=15, help="Max DuckDuckGo results per search query")
    args = parser.parse_args()

    settings = Settings.from_env(dry_run=args.dry_run)
    sys.exit(run_pipeline(settings, max_results_per_query=args.max_results_per_query))


if __name__ == "__main__":
    main()
