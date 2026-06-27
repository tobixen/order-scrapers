"""Parser tests for the svb24 module, against sanitized captured fixtures.

The fragile parts are the three pure parsers (orders-list HTML, order-detail
HTML, invoice PDF text) and the price merge. The fixtures have had personal
name/address data replaced with fake equivalents (see tests/fixtures).
"""

from conftest import FIXTURES

from order_scrapers import svb24 as svb


def _orders():
    return svb.parse_orders_list((FIXTURES / "orders.html").read_text(encoding="utf-8"))


def test_orders_list_finds_all_four_orders():
    orders = _orders()
    assert [o["orderId"] for o in orders] == ["1000004", "1000003", "1000002", "1000001"]
    assert {o["orderType"] for o in orders} == {"erp-order"}


def test_orders_list_dates_normalised_to_iso():
    by_id = {o["orderId"]: o for o in _orders()}
    assert by_id["1000004"]["date"] == "2026-06-10"
    assert by_id["1000002"]["date"] == "2025-05-12"
    assert by_id["1000001"]["date"] == "2024-11-11"


def test_orders_list_status_and_total():
    by_id = {o["orderId"]: o for o in _orders()}
    assert by_id["1000004"]["status"] == "Order is being packed"
    assert by_id["1000004"]["total"] == 555.50
    # Completed orders expose no total in the list heading.
    assert by_id["1000002"]["status"] == "Done"
    assert by_id["1000002"]["total"] is None


def _detail():
    html = (FIXTURES / "order-1000002-detail.html").read_text(encoding="utf-8")
    return svb.parse_order_detail(html)


def test_detail_summary_fields():
    d = _detail()
    assert d["payment"] == "Credit card"
    assert d["payment_status"] == "paid"
    assert d["dispatch_type"] == "UPS Standard"
    assert d["invoice_path"] == "/user/show-invoice/1000002/0123456789abcdef0123456789abcdef"
    # Sanitized fixture: delivery city Teststad, billing city Musterstadt.
    assert "Teststad" in d["delivery_address"]
    assert "Musterstadt" in d["billing_address"]


def test_detail_line_items():
    items = _detail()["line_items"]
    assert len(items) == 5
    first = items[0]
    assert first["quantity"] == 1
    assert first["brand"] == "WHALE"
    assert first["name"] == "Service Kit for GULPER 220"
    assert first["item_number"] == "26611"
    assert first["model_number"] == "ak1550"
    assert first["ean"] == "0766478155009"
    assert first["product_path"] == "/en/whale-service-kit-for-gulper-220.html"
    assert [i["quantity"] for i in items] == [1, 4, 2, 1, 1]


def test_detail_decodes_html_entities_in_name():
    # The source double-encodes entities; CO&#8322; must become CO₂.
    names = [i["name"] for i in _detail()["line_items"]]
    assert any(n.startswith("CO₂") for n in names)
    assert not any("&#" in n for n in names)


def _invoice():
    text = (FIXTURES / "invoice-1000002.txt").read_text(encoding="utf-8")
    return svb.parse_invoice_text(text)


def test_invoice_header():
    inv = _invoice()
    assert inv["invoice_no"] == "25/1000002"
    assert inv["invoice_date"] == "2025-05-13"
    assert inv["order_date"] == "2025-05-12"
    assert inv["customer_no"] == "100001"
    assert inv["currency"] == "EUR"


def test_invoice_totals():
    inv = _invoice()
    assert inv["subtotal"] == 221.67
    assert inv["total"] == 266.00
    assert inv["vat"]["20.0"] == 44.33


def test_invoice_positions():
    pos = {p["item_number"]: p for p in _invoice()["positions"]}
    assert pos["26611"]["unit_price"] == 41.50
    assert pos["26611"]["quantity"] == 1.0
    assert pos["26611"]["amount"] == 41.50
    assert pos["53772"]["quantity"] == 4.0
    assert pos["53772"]["amount"] == 89.00
    assert pos["99901"]["amount"] is None  # free item
    assert pos["3"]["amount"] == 15.20  # shipping appears as a position


def test_merge_invoice_prices_into_line_items():
    detail = _detail()
    invoice = _invoice()
    svb.merge_invoice(detail, invoice)
    by_item = {i["item_number"]: i for i in detail["line_items"]}
    assert by_item["26611"]["unit_price"] == 41.50
    assert by_item["26611"]["amount"] == 41.50
    assert by_item["53772"]["amount"] == 89.00
    assert detail["invoice"]["total"] == 266.00
    assert "3" not in by_item  # shipping has no matching article
