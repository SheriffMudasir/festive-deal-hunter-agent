"""Standalone shopping and deal-verification tools for the Festive Deal-Hunter Agent."""

import re
import statistics
import time
from typing import Any
from urllib.parse import urlparse

from duckduckgo_search import DDGS

_STOPWORDS = {"the", "and", "for", "with", "from", "buy", "price", "deal", "deals", "nigeria"}


def _extract_domain(url: str) -> str:
    """Extract a normalized domain name from a URL."""
    try:
        netloc = urlparse(url).netloc.lower()
        return netloc.removeprefix("www.")
    except Exception:
        return ""


def _tokenize_product(product: str) -> list[str]:
    """Extract meaningful search tokens from a product name for relevance filtering."""
    words = re.findall(r"[a-z0-9]+", product.lower())
    meaningful = [w for w in words if len(w) >= 3 and w not in _STOPWORDS]
    return meaningful if meaningful else words


def _is_relevant_result(entry: dict[str, str], product_tokens: list[str]) -> bool:
    """Verify a search result actually relates to the requested product."""
    if not product_tokens:
        return True
    haystack = f"{entry['title']} {entry['snippet']} {entry['url']}".lower()
    for token in product_tokens:
        stem = token[:-1] if len(token) > 4 and token.endswith("s") else token
        if stem in haystack:
            return True
    return False


def _normalize_ddg_results(
    raw_results: list[dict[str, Any]],
    product_tokens: list[str],
) -> list[dict[str, str]]:
    """Normalize and relevance-filter DuckDuckGo text results into a consistent schema."""
    normalized: list[dict[str, str]] = []
    for item in raw_results:
        title = str(item.get("title") or "").strip()
        url = str(item.get("href") or item.get("url") or "").strip()
        snippet = str(item.get("body") or item.get("snippet") or "").strip()
        if not title or not url:
            continue
        entry = {
            "title": title,
            "snippet": snippet,
            "url": url,
            "domain": _extract_domain(url),
        }
        if _is_relevant_result(entry, product_tokens):
            normalized.append(entry)
    return normalized


def search_festive_deals(
    product: str,
    category: str = "",
    stores: str = "jumia.com.ng,konga.com,slot.ng",
    max_results: int = 8,
) -> dict:
    """Search DuckDuckGo for live festive deals and product offers in Nigeria.

    Builds a shopping-focused query targeting Nigerian e-commerce stores first.
    If the store-restricted query returns fewer than 3 relevant results, it
    automatically runs broader Nigeria shopping fallback queries and merges
    unique results.

    Args:
        product: Name or description of the product to search for (e.g., "electric kettle").
        category: Optional product category to sharpen relevance (e.g., "kitchen appliance").
        stores: Comma-separated store domains to prioritize
            (default: "jumia.com.ng,konga.com,slot.ng").
        max_results: Maximum number of deal results to return (clamped between 1 and 20).

    Returns:
        A dictionary containing:
            - query_used (str): The search query (or queries) executed.
            - count (int): Number of valid results returned.
            - results (list[dict]): List of deals, each with "title", "snippet",
              "url", and "domain".
            - error (str | None): Error message if search failed, otherwise None.
    """
    clean_product = product.strip()
    clean_category = category.strip()
    if not clean_product:
        return {
            "query_used": "",
            "count": 0,
            "results": [],
            "error": "product must be a non-empty string.",
        }

    limit = max(1, min(int(max_results), 20))
    store_list = [s.strip() for s in stores.split(",") if s.strip()]
    product_tokens = _tokenize_product(clean_product)

    base_terms = " ".join(part for part in (clean_product, clean_category) if part)
    store_names = " ".join(domain.split(".")[0] for domain in store_list)

    candidate_queries: list[str] = []
    if store_list:
        site_clause = " OR ".join(f"site:{domain}" for domain in store_list)
        candidate_queries.append(f"{site_clause} {clean_product}")
    candidate_queries.append(f"{base_terms} buy price discount promo Nigeria")
    if store_names:
        candidate_queries.append(f"{clean_product} {store_names} price discount Nigeria")
    candidate_queries.append(f"{clean_product} price discount Nigeria")

    collected: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    queries_used: list[str] = []
    errors: list[str] = []

    def _run_query(query: str, fetch_count: int) -> list[dict[str, str]]:
        # Use html backend for consistent shopping relevance; retry once briefly on decoy/empty hits
        for attempt in range(2):
            with DDGS() as ddgs:
                raw = list(
                    ddgs.text(
                        query,
                        backend="html",
                        max_results=max(fetch_count, 8),
                    )
                )
            filtered = _normalize_ddg_results(raw, product_tokens)
            if filtered or attempt == 1:
                return filtered
            time.sleep(0.8)
        return []

    for idx, query in enumerate(candidate_queries):
        if len(collected) >= 3 and idx > 0:
            break
        if len(collected) >= limit:
            break
        if idx > 0:
            time.sleep(0.5)
        queries_used.append(query)
        try:
            for entry in _run_query(query, limit):
                if entry["url"] not in seen_urls:
                    seen_urls.add(entry["url"])
                    collected.append(entry)
                if len(collected) >= limit:
                    break
        except Exception as exc:
            errors.append(f"Search error ({query}): {exc}")

    final_results = collected[:limit]
    query_used = " | fallback: ".join(queries_used)
    error_msg = "; ".join(errors) if (errors and not final_results) else None

    return {
        "query_used": query_used,
        "count": len(final_results),
        "results": final_results,
        "error": error_msg,
    }


def calculate_savings(
    original_price: float,
    sale_price: float,
    budget: float | None = None,
) -> dict:
    """Calculate discount amount, percentage savings, and budget fit for a deal.

    Args:
        original_price: The original (pre-discount) price of the item. Must be > 0.
        sale_price: The listed sale price of the item. Must be >= 0.
        budget: Optional maximum budget to check affordability against. Must be >= 0 if provided.

    Returns:
        A dictionary containing:
            - original_price (float): Original price.
            - sale_price (float): Sale price.
            - amount_saved (float | None): Savings amount (negative if sale_price > original_price).
            - discount_percent (float | None): Percentage saved relative to original_price.
            - is_actual_discount (bool): True if sale_price < original_price.
            - within_budget (bool | None): True if sale_price <= budget, else False (None if no budget).
            - remaining_budget (float | None): budget - sale_price rounded to 2 decimals (None if no budget).
            - error (str | None): Validation error message if inputs are invalid, otherwise None.
    """
    if original_price <= 0:
        return {
            "original_price": float(original_price),
            "sale_price": float(sale_price),
            "amount_saved": None,
            "discount_percent": None,
            "is_actual_discount": False,
            "within_budget": None,
            "remaining_budget": None,
            "error": "original_price must be greater than 0.",
        }

    if sale_price < 0:
        return {
            "original_price": float(original_price),
            "sale_price": float(sale_price),
            "amount_saved": None,
            "discount_percent": None,
            "is_actual_discount": False,
            "within_budget": None,
            "remaining_budget": None,
            "error": "sale_price cannot be negative.",
        }

    if budget is not None and budget < 0:
        return {
            "original_price": float(original_price),
            "sale_price": float(sale_price),
            "amount_saved": None,
            "discount_percent": None,
            "is_actual_discount": False,
            "within_budget": None,
            "remaining_budget": None,
            "error": "budget cannot be negative.",
        }

    amount_saved = round(original_price - sale_price, 2)
    discount_percent = round(((original_price - sale_price) / original_price) * 100.0, 2)
    is_actual_discount = sale_price < original_price

    within_budget: bool | None = None
    remaining_budget: float | None = None
    if budget is not None:
        within_budget = sale_price <= budget
        remaining_budget = round(budget - sale_price, 2)

    return {
        "original_price": round(float(original_price), 2),
        "sale_price": round(float(sale_price), 2),
        "amount_saved": amount_saved,
        "discount_percent": discount_percent,
        "is_actual_discount": is_actual_discount,
        "within_budget": within_budget,
        "remaining_budget": remaining_budget,
        "error": None,
    }


def verify_deal_reality(
    listed_sale_price: float,
    comparable_prices: list[float],
) -> dict:
    """Compare a listed sale price against comparable market prices to detect fake discounts.

    Verdict thresholds against the comparable market average:
        - "Genuine Deal": listed_sale_price is at least 10% below market average.
        - "Average Price": listed_sale_price is within +/- 10% of market average.
        - "Likely Inflated": listed_sale_price is more than 10% above market average.

    Args:
        listed_sale_price: The advertised sale price to verify. Must be > 0.
        comparable_prices: List of comparable market prices for the same or similar product.

    Returns:
        A dictionary containing:
            - listed_sale_price (float): The listed sale price evaluated.
            - market_average (float | None): Mean of valid comparable prices.
            - market_median (float | None): Median of valid comparable prices.
            - percent_vs_market (float | None): Percentage difference from market average
              (negative means cheaper than average; positive means more expensive).
            - verdict (str): "Genuine Deal", "Average Price", "Likely Inflated",
              or "Insufficient Data" / "Invalid Price".
            - explanation (str): Human-readable summary of the comparison.
    """
    if listed_sale_price <= 0:
        return {
            "listed_sale_price": float(listed_sale_price),
            "market_average": None,
            "market_median": None,
            "percent_vs_market": None,
            "verdict": "Invalid Price",
            "explanation": "listed_sale_price must be greater than 0 to verify deal reality.",
        }

    valid_prices = [
        float(price)
        for price in (comparable_prices or [])
        if isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0
    ]

    if not valid_prices:
        return {
            "listed_sale_price": round(float(listed_sale_price), 2),
            "market_average": None,
            "market_median": None,
            "percent_vs_market": None,
            "verdict": "Insufficient Data",
            "explanation": (
                "No valid positive comparable prices were provided, so the deal "
                "cannot be verified against the market."
            ),
        }

    raw_average = statistics.mean(valid_prices)
    raw_median = statistics.median(valid_prices)
    raw_percent_diff = ((listed_sale_price - raw_average) / raw_average) * 100.0

    market_average = round(raw_average, 2)
    market_median = round(raw_median, 2)
    percent_vs_market = round(raw_percent_diff, 2)

    # Use rounded-to-6-decimals check to avoid floating-point boundary artifacts (e.g. -9.999999999999998)
    pct_check = round(raw_percent_diff, 6)
    if pct_check <= -10.0:
        verdict = "Genuine Deal"
        explanation = (
            f"Listed price ({listed_sale_price:,.2f}) is {abs(percent_vs_market):.2f}% below "
            f"the market average ({market_average:,.2f}; median {market_median:,.2f}), "
            f"meeting the >= 10% savings threshold."
        )
    elif pct_check > 10.0:
        verdict = "Likely Inflated"
        explanation = (
            f"Listed price ({listed_sale_price:,.2f}) is {percent_vs_market:.2f}% above "
            f"the market average ({market_average:,.2f}; median {market_median:,.2f}), "
            f"suggesting an inflated or fake discount."
        )
    else:
        verdict = "Average Price"
        direction = "below" if percent_vs_market < 0 else "above"
        explanation = (
            f"Listed price ({listed_sale_price:,.2f}) is {abs(percent_vs_market):.2f}% {direction} "
            f"the market average ({market_average:,.2f}; median {market_median:,.2f}), "
            f"which falls within the +/- 10% normal market range."
        )

    return {
        "listed_sale_price": round(float(listed_sale_price), 2),
        "market_average": market_average,
        "market_median": market_median,
        "percent_vs_market": percent_vs_market,
        "verdict": verdict,
        "explanation": explanation,
    }
