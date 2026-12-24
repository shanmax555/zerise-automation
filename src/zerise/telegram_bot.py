from __future__ import annotations

import html
import json
import logging
import time
from pathlib import Path
from typing import Optional

import httpx

from .config import BRAND_NAME, TELEGRAM_MEDIA_GROUP_SIZE, TELEGRAM_SAFE_CHUNK_CHARS
from .models import DailyCopy, Product

logger = logging.getLogger(__name__)


def _tg_request(
    client: httpx.Client,
    token: str,
    method: str,
    *,
    json_body: Optional[dict] = None,
    data: Optional[dict] = None,
    files: Optional[dict] = None,
    max_retries: int = 3,
) -> Optional[dict]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    for attempt in range(max_retries):
        try:
            resp = client.post(url, json=json_body, data=data, files=files, timeout=30)
            payload = resp.json()
            if resp.status_code == 200 and payload.get("ok"):
                return payload
            if resp.status_code == 429:
                retry_after = int((payload.get("parameters") or {}).get("retry_after") or 5)
                logger.warning("Telegram 429 rate limit on %s; sleeping %ds", method, retry_after + 1)
                time.sleep(retry_after + 1)
                continue
            logger.warning("Telegram %s failed (HTTP %s): %s", method, resp.status_code, payload)
            return None
        except Exception as exc:
            logger.warning("Telegram %s error (attempt %d): %s", method, attempt + 1, exc)
            time.sleep(2)
    return None


def format_product_entry(idx: int, product: Product) -> str:
    """Format a single product entry in HTML for Telegram."""
    price_str = f"₹{int(product.price_inr):,}" if product.price_inr.is_integer() else f"₹{product.price_inr:,.2f}"
    discount_str = f" ({product.discount_pct}% OFF)" if product.discount_pct else ""
    esc_title = html.escape(product.title)
    esc_cat = html.escape(product.category)
    esc_plat = html.escape(product.platform)
    esc_rat = html.escape(product.rating_display)
    esc_url = html.escape(product.url)
    esc_img = html.escape(product.image_url)

    return (
        f"<b>{idx}. {esc_title}</b>\n"
        f"• Category: {esc_cat} | Platform: <b>{esc_plat}</b>\n"
        f"• Price: <b>{price_str}</b>{discount_str} | Rating: {esc_rat}\n"
        f"• Link: {esc_url}\n"
        f"• Image: {esc_img}"
    )


def chunk_entries(entries: list[str], header: str = "", max_chars: int = TELEGRAM_SAFE_CHUNK_CHARS) -> list[str]:
    """Split formatted entries into chunks strictly under Telegram's 4,096-char limit."""
    chunks: list[str] = []
    current = header.strip()

    for entry in entries:
        separator = "\n\n" if current else ""
        candidate = f"{current}{separator}{entry}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            # If a single entry somehow exceeds max_chars, hard-slice safely
            if len(entry) > max_chars:
                for start in range(0, len(entry), max_chars):
                    chunks.append(entry[start : start + max_chars])
                current = ""
            else:
                current = entry

    if current:
        chunks.append(current)

    return chunks


def format_copy_section(copy: DailyCopy) -> str:
    """Format Gemini-generated Instagram hooks, captions, and hashtags."""
    lines = [f"✨ <b>{html.escape(BRAND_NAME)} Daily Instagram Copy</b> ✨", ""]
    lines.append("🎬 <b>Reel / Carousel Hooks:</b>")
    for i, hook in enumerate(copy.hooks, start=1):
        lines.append(f"{i}. {html.escape(hook)}")

    lines.append("")
    lines.append("📝 <b>Aesthetic Captions:</b>")
    for i, cap in enumerate(copy.captions, start=1):
        lines.append(f"<b>Option {i}:</b> {html.escape(cap)}\n")

    if copy.hashtags:
        lines.append(f"🏷️ <b>Hashtags:</b>\n{html.escape(copy.hashtags)}")

    return "\n".join(lines).strip()


def send_daily_report(
    token: str,
    chat_id: str,
    products: list[Product],
    copy: DailyCopy,
    csv_path: Path,
) -> bool:
    """Send product photo albums, chunked text report, AI copy, and CSV attachment to Telegram."""
    if not token or not chat_id:
        logger.error("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID.")
        return False

    with httpx.Client() as client:
        # 1. Send product photos in batches of up to 10 (sendMediaGroup), with sendPhoto fallback
        for batch_start in range(0, len(products), TELEGRAM_MEDIA_GROUP_SIZE):
            batch = products[batch_start : batch_start + TELEGRAM_MEDIA_GROUP_SIZE]
            media = []
            for offset, prod in enumerate(batch):
                item_num = batch_start + offset + 1
                price_str = f"₹{int(prod.price_inr):,}" if prod.price_inr.is_integer() else f"₹{prod.price_inr:,.2f}"
                cap = f"#{item_num} | {prod.platform} | {price_str} | {prod.category}\n{prod.title}"[:1024]
                media.append(
                    {
                        "type": "photo",
                        "media": prod.image_url,
                        "caption": cap,
                    }
                )

            res = _tg_request(
                client,
                token,
                "sendMediaGroup",
                data={"chat_id": chat_id, "media": json.dumps(media)},
            )
            if res is None:
                logger.info("Falling back to individual sendPhoto for batch starting at #%d", batch_start + 1)
                for offset, prod in enumerate(batch):
                    item_num = batch_start + offset + 1
                    price_str = (
                        f"₹{int(prod.price_inr):,}" if prod.price_inr.is_integer() else f"₹{prod.price_inr:,.2f}"
                    )
                    cap = f"#{item_num} | {prod.platform} | {price_str} | {prod.category}\n{prod.title}"[:1024]
                    _tg_request(
                        client,
                        token,
                        "sendPhoto",
                        json_body={"chat_id": chat_id, "photo": prod.image_url, "caption": cap},
                    )
                    time.sleep(1.0)
            time.sleep(2.5)

        # 2. Send full text report split safely under 4,096 chars
        header = (
            f"🛍️ <b>{html.escape(BRAND_NAME)} Daily Curation Report</b>\n"
            f"Total Verified Items: <b>{len(products)}</b> (₹100–₹2,000 | 3.5★+)"
        )
        entries = [format_product_entry(i, p) for i, p in enumerate(products, start=1)]
        for chunk in chunk_entries(entries, header=header):
            _tg_request(
                client,
                token,
                "sendMessage",
                json_body={
                    "chat_id": chat_id,
                    "text": chunk,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            time.sleep(1.2)

        # 3. Send Gemini-generated aesthetic captions & hooks
        copy_text = format_copy_section(copy)
        for chunk in chunk_entries([copy_text]):
            _tg_request(
                client,
                token,
                "sendMessage",
                json_body={
                    "chat_id": chat_id,
                    "text": chunk,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            time.sleep(1.0)

        # 4. Attach downloadable .csv file
        if csv_path.exists():
            with csv_path.open("rb") as f:
                _tg_request(
                    client,
                    token,
                    "sendDocument",
                    data={
                        "chat_id": chat_id,
                        "caption": f"📎 {BRAND_NAME} Daily Product Archive ({len(products)} items)",
                    },
                    files={"document": (csv_path.name, f, "text/csv")},
                )

    return True
