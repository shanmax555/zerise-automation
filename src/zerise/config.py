from __future__ import annotations

import os
from dataclasses import dataclass

# Brand identity
BRAND_NAME = "Zérise"

# Strict Price & Quality Filters
MIN_PRICE_INR = 100.0
MAX_PRICE_INR = 2000.0
MIN_RATING = 3.5

# Daily Product Quota (50 Items Total)
CATEGORY_QUOTAS: dict[str, int] = {
    "Women's Fashion": 30,
    "Men's Fashion": 10,
    "Aesthetic Accessories & Lifestyle": 10,
}
TOTAL_DAILY_QUOTA = sum(CATEGORY_QUOTAS.values())

# Strict Platform Rules
ALLOWED_PLATFORMS: dict[str, tuple[str, ...]] = {
    "Myntra": ("myntra.com",),
    "Meesho": ("meesho.com",),
    "Flipkart": ("flipkart.com",),
    "Ajio": ("ajio.com",),
}

EXCLUDED_DOMAIN_KEYWORDS: tuple[str, ...] = (
    "amazon.",
    "amzn.",
    "nykaa.",
    "snapdeal.",
    "tatacliq.",
    "shein.",
    "urbanic.",
    "savana.",
    "zara.",
    "hm.com",
    "pinterest.",
    "instagram.",
    "youtube.",
    "facebook.",
    "reddit.",
)

# Polite Request & Anti-Blocking Settings
MIN_DELAY_SECONDS = 2.0
MAX_DELAY_SECONDS = 5.0
REQUEST_TIMEOUT_SECONDS = 15.0

USER_AGENTS: tuple[str, ...] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
)

# Search Queries per Category (distributed across Myntra, Meesho, Flipkart, Ajio)
CATEGORY_SEARCH_QUERIES: dict[str, list[tuple[str, str]]] = {
    "Women's Fashion": [
        ("Myntra", "site:myntra.com/kurtas women"),
        ("Myntra", "site:myntra.com/kurtis women"),
        ("Myntra", "site:myntra.com/tops women"),
        ("Myntra", "site:myntra.com/dresses women party"),
        ("Meesho", "site:meesho.com women short kurti"),
        ("Meesho", "site:meesho.com women co-ord set"),
        ("Meesho", "site:meesho.com korean crop top"),
        ("Flipkart", "site:flipkart.com/p/ women kurti"),
        ("Flipkart", "site:flipkart.com/p/ women kurta palazzo set"),
        ("Ajio", "site:ajio.com women kurti"),
    ],
    "Men's Fashion": [
        ("Myntra", "site:myntra.com/tshirts men oversized"),
        ("Myntra", "site:myntra.com/shirts men casual"),
        ("Myntra", "site:myntra.com/trousers men cargo"),
        ("Flipkart", "site:flipkart.com/p/ men oversized t-shirt"),
        ("Meesho", "site:meesho.com men baggy cargo pants"),
        ("Ajio", "site:ajio.com men oversized t-shirt"),
    ],
    "Aesthetic Accessories & Lifestyle": [
        ("Myntra", "site:myntra.com/handbags women tote"),
        ("Myntra", "site:myntra.com/watches women analog"),
        ("Flipkart", "site:flipkart.com/p/ analog watch"),
        ("Flipkart", "site:flipkart.com/p/ tote bag women"),
        ("Meesho", "site:meesho.com aesthetic diary journal"),
        ("Meesho", "site:meesho.com aesthetic desk lamp decor"),
        ("Ajio", "site:ajio.com women sling bag"),
    ],
}

# Placeholder / non-product image patterns to reject
BAD_IMAGE_PATTERNS: tuple[str, ...] = (
    "logo",
    "favicon",
    "sprite",
    "placeholder",
    "default-image",
    "banner",
    "icon",
    "badge",
    "loader",
    "spinner",
    "1x1",
    "pixel",
    "blank",
)

# Telegram Limits
TELEGRAM_MAX_MESSAGE_CHARS = 4096
TELEGRAM_SAFE_CHUNK_CHARS = 3800
TELEGRAM_MEDIA_GROUP_SIZE = 10


@dataclass
class Settings:
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    gemini_api_key: str = ""
    history_path: str = "history.json"
    output_dir: str = "output"
    dry_run: bool = False
    enable_playwright_fallback: bool = False

    @classmethod
    def from_env(cls, dry_run: bool = False) -> "Settings":
        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            history_path=os.getenv("ZERISE_HISTORY_PATH", "history.json"),
            output_dir=os.getenv("ZERISE_OUTPUT_DIR", "output"),
            dry_run=dry_run or os.getenv("ZERISE_DRY_RUN", "").lower() == "true",
            enable_playwright_fallback=os.getenv("ENABLE_PLAYWRIGHT_FALLBACK", "").lower() == "true",
        )
