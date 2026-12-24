from pathlib import Path

from src.zerise.exporter import export_daily_archive
from src.zerise.history import get_seen_urls, load_history, update_history
from src.zerise.models import DailyCopy, Product
from src.zerise.telegram_bot import chunk_entries, format_copy_section, format_product_entry


def _make_products(n: int = 3) -> list[Product]:
    return [
        Product(
            title=f"Minimal Linen Kurti #{i}",
            category="Women's Fashion",
            platform="Myntra",
            price_inr=699.0 + i * 100,
            url=f"https://www.myntra.com/kurtis/{i}/buy",
            image_url=f"https://assets.myntassets.com/item_{i}.jpg",
            rating=4.3,
            rating_display="4.3★",
            discount_pct=30,
        )
        for i in range(1, n + 1)
    ]


def test_history_roundtrip(tmp_path: Path):
    hist_file = tmp_path / "history.json"
    h0 = load_history(hist_file)
    assert get_seen_urls(h0) == set()

    prods = _make_products(2)
    h1 = update_history(hist_file, h0, prods)
    assert h1["total_runs"] == 1
    assert "https://www.myntra.com/kurtis/1/buy" in get_seen_urls(h1)

    h2 = load_history(hist_file)
    assert len(get_seen_urls(h2)) == 2


def test_export_csv_and_json(tmp_path: Path):
    prods = _make_products(2)
    copy = DailyCopy(hooks=["Hook 1"], captions=["Caption 1"], hashtags="#Zerise")
    json_path, csv_path = export_daily_archive(prods, copy, tmp_path)
    assert json_path.exists()
    assert csv_path.exists()
    csv_text = csv_path.read_text(encoding="utf-8")
    assert "Minimal Linen Kurti #1" in csv_text
    assert "https://assets.myntassets.com/item_1.jpg" in csv_text


def test_telegram_chunking_under_4096():
    prods = _make_products(50)
    entries = [format_product_entry(i, p) for i, p in enumerate(prods, start=1)]
    chunks = chunk_entries(entries, header="🛍️ <b>Zérise Report</b>", max_chars=3800)
    assert len(chunks) >= 2
    assert all(len(c) <= 4096 for c in chunks)

    copy = DailyCopy(
        hooks=["Hook A", "Hook B", "Hook C"],
        captions=["Cap 1", "Cap 2", "Cap 3"],
        hashtags="#Zerise #Fashion",
    )
    copy_text = format_copy_section(copy)
    assert "Reel / Carousel Hooks" in copy_text
    assert "Aesthetic Captions" in copy_text
