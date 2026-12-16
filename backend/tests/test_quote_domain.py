from dataclasses import replace

from app.business.domain.quote import CheckoutQuote, QuoteLine, ShopQuote


def test_multishop_totals_and_flags():
    line = QuoteLine(
        id=1, variant_id=10, product_id=20, product_name="Tea", variant_name="Green",
        sku="G", image_url=None, unit_price=101, added_price=101, quantity=2,
    )
    first = ShopQuote(
        shop_id=1, shop_slug="one", shop_name="One", shop_city="Hue",
        shipping_zone_label="Local", items=(line,), base_shipping_fee=20,
        vip_shipping_discount=10, shipping_fee=10, platform_fee_percent=5,
        voucher_code="SAVE", voucher_id=1, voucher_discount=11,
    )
    assert line.line_total == 202
    assert line.is_available and not line.price_changed
    assert first.platform_fee_estimate == 9
    assert first.total_amount == 201

    changed = replace(line, id=2, variant_id=11, added_price=99, unavailable_reason="Sold out")
    second = replace(first, shop_id=2, items=(changed,), voucher_id=None, voucher_code=None, voucher_discount=0)
    quote = CheckoutQuote("cart", "vip", "VIP", 12_000_000, (first, second))
    assert quote.has_price_changes and quote.has_unavailable_items
    assert quote.total_subtotal == 404
    assert quote.total_voucher_discount == 11
    assert quote.total_shipping_fee == 20
    assert quote.total_vip_shipping_discount == 20
    assert quote.total_payable == 413


def test_empty_quote_has_no_warnings_or_charges():
    quote = CheckoutQuote("cart", "standard", "Standard", 0, ())
    assert not quote.has_price_changes
    assert not quote.has_unavailable_items
    assert quote.total_payable == 0
