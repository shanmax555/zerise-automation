# Zérise Daily Fashion & Lifestyle Automation

Headless, free-tier Python automation for **Zérise** that runs daily on GitHub Actions at **10:00 AM IST (`30 4 * * *` UTC)**.

## Features
- **Strict Platform Rules**: Only **Myntra**, **Meesho**, **Flipkart**, and **Ajio** (Amazon and all other domains are strictly excluded).
- **Strict Price & Quality Filters**:
  - Price: **₹100 – ₹2,000 INR** inclusive.
  - Rating: **3.5★+** (drops items clearly below 3.5★; flags JS-hidden ratings as `Rating: N/A`).
- **Daily Quota (50 items)**:
  - **30** Women's Fashion (short kurtis, kurtas, palazzos, co-ord sets, tops, crop tops, Korean/aesthetic party wear)
  - **10** Men's Fashion (oversized tees, baggy pants, half-sleeve shirts, streetwear, casual wear)
  - **10** Aesthetic Accessories & Lifestyle (bags, leather/faux-leather bags, watches, Pinterest-worthy diaries, room/desk decor, patches/charms)
- **Cloud-IP Safe Discovery**: Uses DuckDuckGo search discovery (`site:myntra.com`, `site:meesho.com`, `site:flipkart.com`, `site:ajio.com`) + `curl_cffi` TLS-impersonated polite fetching with 2–5s jitter delays, JSON-LD / OpenGraph / embedded state extraction, and optional Playwright fallback.
- **Verified Product Images**: Checks HTTP 200 and `Content-Type: image/*`, rejecting logos/placeholders.
- **Gemini AI Curation & Copy**: Filters for aesthetic appeal and writes 3–5 Reel/Carousel hooks + 3 aesthetic Instagram captions & hashtags using `GEMINI_API_KEY` (free tier).
- **Telegram Delivery & Deduplication**: Sends photo albums (`sendMediaGroup` in batches of 10 with `sendPhoto` fallback), auto-split 4,096-char text report, AI copy, and a `.csv` attachment, then auto-commits `history.json`.

## GitHub Repository Secrets
Add these 3 secrets in **Settings → Secrets and variables → Actions**:
1. `TELEGRAM_BOT_TOKEN`
2. `TELEGRAM_CHAT_ID`
3. `GEMINI_API_KEY`

## Local Usage
```bash
pip install -r requirements.txt
python main.py --dry-run
```
