from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import DailyCopy, Product

IST = timezone(timedelta(hours=5, minutes=30))


def export_daily_archive(
    products: list[Product],
    copy: DailyCopy,
    output_dir: str | Path,
) -> tuple[Path, Path]:
    """Export verified products and daily copy to JSON and CSV files.

    Returns (json_path, csv_path).
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now(IST).strftime("%Y-%m-%d")

    json_path = out / f"zerise_{date_str}.json"
    csv_path = out / f"zerise_{date_str}.csv"

    payload = {
        "date_ist": date_str,
        "total_items": len(products),
        "products": [p.to_dict() for p in products],
        "instagram_copy": {
            "hooks": copy.hooks,
            "captions": copy.captions,
            "hashtags": copy.hashtags,
        },
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    fieldnames = [
        "index",
        "title",
        "category",
        "platform",
        "price_inr",
        "discount_pct",
        "rating",
        "url",
        "image_url",
        "aesthetic_score",
        "aesthetic_note",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for idx, p in enumerate(products, start=1):
            writer.writerow(
                {
                    "index": idx,
                    "title": p.title,
                    "category": p.category,
                    "platform": p.platform,
                    "price_inr": int(p.price_inr) if p.price_inr.is_integer() else p.price_inr,
                    "discount_pct": f"{p.discount_pct}%" if p.discount_pct is not None else "N/A",
                    "rating": p.rating_display,
                    "url": p.url,
                    "image_url": p.image_url,
                    "aesthetic_score": p.aesthetic_score if p.aesthetic_score is not None else "",
                    "aesthetic_note": p.aesthetic_note,
                }
            )

    return json_path, csv_path
