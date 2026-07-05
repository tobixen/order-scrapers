"""Parser tests for the aliexpress module, against a captured fixture.

The fragile part is the pure parser that walks the mtop order-list component
tree into clean per-order records; that is what these tests pin.
"""

import json

from conftest import FIXTURES

from order_scrapers import aliexpress as ali


def _capture():
    return json.loads((FIXTURES / "aliexpress-order-list.json").read_text(encoding="utf-8"))


def _records():
    return {r["order_id"]: r for r in ali.parse_capture(_capture())}


def test_parses_all_orders_and_ignores_recommend_response():
    recs = _records()
    assert set(recs) == {"3000000000010001", "3000000000020001", "100000000030001"}


def test_single_item_eur_order():
    r = _records()["3000000000010001"]
    assert r["order_date"] == "2025-01-15"
    assert r["status"] == "Completed"
    assert r["currency"] == "EUR"
    assert r["total"] == 45.55
    assert r["store_name"] == "IS Official Store"
    assert len(r["line_items"]) == 1
    item = r["line_items"][0]
    assert item["price"] == 25.50
    assert item["quantity"] == 1
    assert item["currency"] == "EUR"
    assert item["item_url"] == "https://www.aliexpress.com/item/1005005219149777.html"
    assert item["title"].startswith("Step Down Power Supply Module")


def test_multi_item_order_keeps_per_line_prices():
    r = _records()["3000000000020001"]
    assert len(r["line_items"]) == 2
    prices = sorted(li["price"] for li in r["line_items"])
    assert prices == [1.20, 2.30]


def test_expired_order_has_no_total_but_currency_falls_back_to_line():
    r = _records()["100000000030001"]
    assert r["order_date"] == "2019-04-05"
    assert r["status"] == "Expired"
    assert r["total"] is None
    assert r["currency"] == "USD"
    assert r["line_items"][0]["price"] == 17.05


def test_status_trailing_space_stripped():
    assert ali.normalize_order({"orderId": "x", "statusText": "Canceled "})["status"] == "Canceled"


def test_amount_parser_handles_format_price_info():
    assert ali.parse_amount("€45.55|45|55") == 45.55
    assert ali.parse_amount("US $8.86|8|86") == 8.86
    assert ali.parse_amount(None, "€25.50") == 25.50
    assert ali.parse_amount(None, None) is None


def _list_entry(page_index):
    """A minimal order-list response for pagination tests."""
    components = {
        "list_body": {"tag": "pc_om_list_body", "fields": {"pageIndex": page_index, "pageSize": 10}},
        "order_x": {"tag": "pc_om_list_order", "fields": {"orderId": f"order-p{page_index}"}},
    }
    return {
        "url": f"//acs.aliexpress.com/h5/{ali.ORDER_LIST_API}/1.0/",
        "status": 200,
        "body": json.dumps({"data": {"data": components}}),
    }


def test_page_indexes():
    assert ali.page_indexes([_list_entry(2), _list_entry(3)]) == {2, 3}
    assert ali.page_indexes([_list_entry(1), _list_entry(2)]) == {1, 2}
    # sanitized fixture carries no pc_om_list_body component
    assert ali.page_indexes(_capture()) == set()


def test_missing_first_page():
    # page 1 is server-side rendered, so a fetch/XHR-only capture starts at 2
    assert ali.missing_first_page([_list_entry(2), _list_entry(3)])
    assert not ali.missing_first_page([_list_entry(1), _list_entry(2)])
    # no pagination info at all: cannot tell, so no warning
    assert not ali.missing_first_page(_capture())
