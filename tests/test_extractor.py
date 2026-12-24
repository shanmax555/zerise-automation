from src.zerise.extractor import extract_product_from_html, is_valid_image_candidate, parse_price, parse_rating


def _sample_html(price: str, rating_block: str = "", image_url: str = "https://assets.myntassets.com/item1.jpg") -> str:
    return f"""
    <html>
      <head>
        <meta property="og:title" content="Aesthetic Cotton Short Kurti - Buy Online | Myntra" />
        <meta property="og:image" content="{image_url}" />
        <script type="application/ld+json">
        {{
          "@context": "https://schema.org",
          "@type": "Product",
          "name": "Aesthetic Cotton Short Kurti",
          "image": ["{image_url}"],
          "offers": {{
            "@type": "Offer",
            "price": "{price}",
            "priceCurrency": "INR"
          }}
          {rating_block}
        }}
        </script>
      </head>
      <body><p>40% OFF</p></body>
    </html>
    """


def test_price_bounds_enforced():
    # Below ₹100 -> dropped
    assert (
        extract_product_from_html(
            _sample_html("99"),
            "https://www.myntra.com/kurtis/1/buy",
            "Myntra",
            "Women's Fashion",
            verify_images=False,
        )
        is None
    )

    # Above ₹2,000 -> dropped
    assert (
        extract_product_from_html(
            _sample_html("2001"),
            "https://www.myntra.com/kurtis/2/buy",
            "Myntra",
            "Women's Fashion",
            verify_images=False,
        )
        is None
    )

    # Inclusive bounds ₹100 and ₹2,000 -> accepted
    p100 = extract_product_from_html(
        _sample_html("100"),
        "https://www.myntra.com/kurtis/3/buy",
        "Myntra",
        "Women's Fashion",
        verify_images=False,
    )
    assert p100 is not None and p100.price_inr == 100.0

    p2000 = extract_product_from_html(
        _sample_html("2000"),
        "https://www.myntra.com/bags/4/buy",
        "Myntra",
        "Aesthetic Accessories & Lifestyle",
        verify_images=False,
    )
    assert p2000 is not None and p2000.price_inr == 2000.0


def test_rating_rules_enforced():
    # Clearly below 3.5 -> dropped
    low_rating = ', "aggregateRating": {"@type": "AggregateRating", "ratingValue": "3.4"}'
    assert (
        extract_product_from_html(
            _sample_html("799", low_rating),
            "https://www.myntra.com/kurtis/5/buy",
            "Myntra",
            "Women's Fashion",
            verify_images=False,
        )
        is None
    )

    # >= 3.5 -> kept with formatted stars
    good_rating = ', "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.2"}'
    p_good = extract_product_from_html(
        _sample_html("799", good_rating),
        "https://www.myntra.com/kurtis/6/buy",
        "Myntra",
        "Women's Fashion",
        verify_images=False,
    )
    assert p_good is not None and p_good.rating == 4.2 and p_good.rating_display == "4.2★"

    # Missing rating (JS-hidden) -> kept as "Rating: N/A"
    p_na = extract_product_from_html(
        _sample_html("799", ""),
        "https://www.myntra.com/kurtis/7/buy",
        "Myntra",
        "Women's Fashion",
        verify_images=False,
    )
    assert p_na is not None and p_na.rating is None and p_na.rating_display == "Rating: N/A"


def test_bad_image_rejected():
    assert not is_valid_image_candidate("https://example.com/site-logo.png")
    assert not is_valid_image_candidate("https://example.com/favicon.ico")
    assert not is_valid_image_candidate("data:image/png;base64,abc")
    assert is_valid_image_candidate("https://assets.myntassets.com/h_720,q_90,w_540/v1/images/style/item.jpg")


def test_parsers():
    assert parse_price("₹1,499.00") == 1499.0
    assert parse_rating("4.3 out of 5") == 4.3
