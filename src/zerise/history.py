from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .models import Product

logger = logging.getLogger(__name__)


def load_history(path: str | Path) -> dict:
    """Load history.json safely, returning default structure if missing or invalid."""
    p = Path(path)
    if not p.exists():
        return {"seen_urls": {}, "last_run": None, "total_runs": 0}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("history.json root must be an object")
        seen = data.get("seen_urls")
        if isinstance(seen, list):
            # Support legacy list format if ever encountered
            seen = {str(u): "" for u in seen}
        elif not isinstance(seen, dict):
            seen = {}
        return {
            "seen_urls": seen,
            "last_run": data.get("last_run"),
            "total_runs": int(data.get("total_runs") or 0),
        }
    except Exception as exc:
        logger.warning("Failed to parse %s (%s); starting fresh.", p, exc)
        return {"seen_urls": {}, "last_run": None, "total_runs": 0}


def get_seen_urls(history: dict) -> set[str]:
    return set((history.get("seen_urls") or {}).keys())


def update_history(path: str | Path, history: dict, new_products: list[Product]) -> dict:
    """Record newly delivered product URLs and persist history.json."""
    now_iso = datetime.now(timezone.utc).isoformat()
    seen = dict(history.get("seen_urls") or {})
    for prod in new_products:
        seen[prod.url] = now_iso

    updated = {
        "seen_urls": seen,
        "last_run": now_iso,
        "total_runs": int(history.get("total_runs") or 0) + 1,
    }
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return updated
