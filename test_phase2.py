"""Comprehensive tests for Phase 2 standalone tools in tools.py."""

import sys

from tools import calculate_savings, search_festive_deals, verify_deal_reality


def test_calculate_savings() -> None:
    print("[1/3] Testing calculate_savings...")

    # 1a. Normal discount within budget
    res = calculate_savings(original_price=50000, sale_price=35000, budget=40000)
    assert res["error"] is None, f"Unexpected error: {res}"
    assert res["original_price"] == 50000.0
    assert res["sale_price"] == 35000.0
    assert res["amount_saved"] == 15000.0
    assert res["discount_percent"] == 30.0
    assert res["is_actual_discount"] is True
    assert res["within_budget"] is True
    assert res["remaining_budget"] == 5000.0
    print("  PASS: Normal discount within budget")

    # 1b. Discount over budget
    res = calculate_savings(original_price=80000, sale_price=60000, budget=50000)
    assert res["error"] is None, f"Unexpected error: {res}"
    assert res["amount_saved"] == 20000.0
    assert res["discount_percent"] == 25.0
    assert res["is_actual_discount"] is True
    assert res["within_budget"] is False
    assert res["remaining_budget"] == -10000.0
    print("  PASS: Discount over budget")

    # 1c. Fake discount where sale_price > original_price
    res = calculate_savings(original_price=25000, sale_price=30000)
    assert res["error"] is None, f"Unexpected error: {res}"
    assert res["amount_saved"] == -5000.0
    assert res["discount_percent"] == -20.0
    assert res["is_actual_discount"] is False
    assert res["within_budget"] is None
    assert res["remaining_budget"] is None
    print("  PASS: Fake discount (sale_price > original_price)")

    # 1d. Invalid original_price <= 0
    for invalid_orig in (0, -1000):
        res = calculate_savings(original_price=invalid_orig, sale_price=10000)
        assert res["error"] is not None, f"Expected error for original_price={invalid_orig}"
        assert res["is_actual_discount"] is False
    print("  PASS: Invalid original_price <= 0 handled cleanly")


def test_verify_deal_reality() -> None:
    print("[2/3] Testing verify_deal_reality...")
    comparables = [20000.0, 22000.0, 18000.0, 20000.0]  # mean = 20000, median = 20000

    # 2a. Genuine Deal (>= 10% below average)
    res = verify_deal_reality(listed_sale_price=17000, comparable_prices=comparables)
    assert res["verdict"] == "Genuine Deal", f"Unexpected verdict: {res}"
    assert res["market_average"] == 20000.0
    assert res["market_median"] == 20000.0
    assert res["percent_vs_market"] == -15.0
    assert res["explanation"]
    print(f"  PASS: Genuine Deal ({res['percent_vs_market']}% vs market)")

    # 2b. Average Price (within +/- 10% of average)
    res = verify_deal_reality(listed_sale_price=21000, comparable_prices=comparables)
    assert res["verdict"] == "Average Price", f"Unexpected verdict: {res}"
    assert res["percent_vs_market"] == 5.0
    assert res["explanation"]
    print(f"  PASS: Average Price ({res['percent_vs_market']}% vs market)")

    # 2c. Likely Inflated (> 10% above average)
    res = verify_deal_reality(listed_sale_price=24000, comparable_prices=comparables)
    assert res["verdict"] == "Likely Inflated", f"Unexpected verdict: {res}"
    assert res["percent_vs_market"] == 20.0
    assert res["explanation"]
    print(f"  PASS: Likely Inflated ({res['percent_vs_market']}% vs market)")

    # 2d. Empty list edge case
    res = verify_deal_reality(listed_sale_price=15000, comparable_prices=[])
    assert res["verdict"] == "Insufficient Data", f"Unexpected empty-list result: {res}"
    assert res["market_average"] is None
    assert res["market_median"] is None
    assert res["percent_vs_market"] is None
    assert res["explanation"]
    print("  PASS: Empty comparable_prices edge case handled cleanly")


def test_search_festive_deals() -> None:
    print('[3/3] Testing search_festive_deals ("electric kettle", category="kitchen appliance")...')
    res = search_festive_deals(
        product="electric kettle",
        category="kitchen appliance",
        max_results=6,
    )
    assert isinstance(res, dict), "Result must be a dict"
    assert res["error"] is None, f"Search returned error: {res['error']}"
    assert res["count"] >= 1, f"Expected at least 1 result, got: {res}"
    assert len(res["results"]) == res["count"]
    assert res["query_used"]

    valid_items = [
        r
        for r in res["results"]
        if r.get("title")
        and r.get("url")
        and r.get("snippet")
        and "kettle" in f"{r['title']} {r['snippet']} {r['url']}".lower()
    ]
    assert len(valid_items) >= 1, (
        f"No relevant kettle shopping result with non-empty title, url, and snippet: {res['results']}"
    )

    print(f"  PASS: Query used: {res['query_used']}")
    print(f"  PASS: Returned {res['count']} result(s). Sample results:")
    for idx, item in enumerate(valid_items[:2], start=1):
        print(f"    Sample {idx}:")
        print(f"      Title:   {item['title']}")
        print(f"      Domain:  {item['domain']}")
        print(f"      URL:     {item['url']}")
        print(f"      Snippet: {item['snippet'][:140]}...")


def main() -> None:
    test_calculate_savings()
    test_verify_deal_reality()
    test_search_festive_deals()
    print("\nALL PHASE 2 TESTS PASSED!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nFAIL: {exc}", file=sys.stderr)
        sys.exit(1)
