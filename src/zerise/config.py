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
        ("Myntra", "site:myntra.com women short kurti aesthetic cotton"),
        ("Meesho", "site:meesho.com women short kurti aesthetic trendy"),
        ("Flipkart", "site:flipkart.com women kurti palazzo set"),
        ("Ajio", "site:ajio.com women kurta co ord set"),
        ("Myntra", "site:myntra.com women co-ord set aesthetic"),
        ("Meesho", "site:meesho.com women korean crop top aesthetic"),
        ("Ajio", "site:ajio.com women crop top party wear"),
        ("Flipkart", "site:flipkart.com women korean top party wear"),
        ("Myntra", "site:myntra.com women korean party wear dress top"),
        ("Meesho", "site:meesho.com women palazzo kurta set under 1500"),
    ],
    "Men's Fashion": [
        ("Myntra", "site:myntra.com men oversized t-shirt streetwear"),
        ("Ajio", "site:ajio.com men oversized tee streetwear"),
        ("Meesho", "site:meesho.com men baggy pants cargo"),
        ("Flipkart", "site:flipkart.com men baggy jeans cargo pants"),
        ("Myntra", "site:myntra.com men half sleeve casual shirt aesthetic"),
        ("Ajio", "site:ajio.com men half sleeve relaxed fit shirt"),
    ],
    "Aesthetic Accessories & Lifestyle": [
        ("Myntra", "site:myntra.com faux leather tote bag shoulder bag women"),
        ("Ajio", "site:ajio.com leatherette sling bag aesthetic"),
        ("Flipkart", "site:flipkart.com aesthetic analog watch minimal"),
        ("Meesho", "site:meesho.com aesthetic diary journal pinterest"),
        ("Meesho", "site:meesho.com aesthetic room desk decor lamp"),
        ("Flipkart", "site:flipkart.com aesthetic desk decor organizer"),
        ("Meesho", "site:meesho.com aesthetic bag charms patches"),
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
