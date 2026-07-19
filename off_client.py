"""
off_client.py

Thin wrapper around the public OpenFoodFacts API.

Two operations are exposed:
    - get_product_by_barcode(barcode): exact product lookup
    - search_products_by_name(name, page_size): fuzzy search by name

Both raise OFFApiError on network failure so callers (Flask routes, CLI)
can turn that into a clean 503 / user-facing message instead of a raw
traceback.
"""

import requests

BASE_URL = "https://world.openfoodfacts.org"
DEFAULT_TIMEOUT = 8  # seconds


class OFFApiError(Exception):
    """Raised when the OpenFoodFacts API can't be reached or errors out."""


class OFFNotFoundError(Exception):
    """Raised when OpenFoodFacts responds but has no matching product."""


def _extract_fields(product):
    """Pull just the fields our inventory cares about from a raw OFF product."""
    return {
        "product_name": product.get("product_name") or "Unknown product",
        "brands": product.get("brands", ""),
        "ingredients_text": product.get("ingredients_text", ""),
        "barcode": product.get("code", ""),
        "image_url": product.get("image_url", ""),
        "nutrition_grade": product.get("nutrition_grades", ""),
        "category": (product.get("categories", "").split(",")[0].strip()
                     if product.get("categories") else ""),
    }


def get_product_by_barcode(barcode):
    """
    Look up a single product by barcode.

    Returns a flattened dict of product fields.
    Raises OFFNotFoundError if OFF has no such product.
    Raises OFFApiError on network/timeout/HTTP errors.
    """
    url = f"{BASE_URL}/api/v2/product/{barcode}.json"
    try:
        resp = requests.get(url, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise OFFApiError(f"Failed to reach OpenFoodFacts: {exc}") from exc

    data = resp.json()
    if data.get("status") != 1 or "product" not in data:
        raise OFFNotFoundError(f"No product found for barcode {barcode}")

    return _extract_fields(data["product"])


def search_products_by_name(name, page_size=5):
    """
    Search OpenFoodFacts for products matching a name.

    Returns a list of flattened product dicts (possibly empty).
    Raises OFFApiError on network/timeout/HTTP errors.
    """
    url = f"{BASE_URL}/cgi/search.pl"
    params = {
        "search_terms": name,
        "search_simple": 1,
        "action": "process",
        "json": 1,
        "page_size": page_size,
    }
    try:
        resp = requests.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
    except requests.exceptions.RequestException as exc:
        raise OFFApiError(f"Failed to reach OpenFoodFacts: {exc}") from exc

    data = resp.json()
    products = data.get("products", [])
    return [_extract_fields(p) for p in products]
