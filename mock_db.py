"""
mock_db.py

Simulated data storage for the inventory service.

The real OpenFoodFacts API returns records shaped like:

{
  "status": 1,
  "product": {
    "product_name": "Organic Almond Milk",
    "brands": "Silk",
    "ingredients_text": "Filtered water, almonds, cane sugar, ...",
    "code": "0025293001165",
    "image_url": "...",
    "nutrition_grades": "b",
    ...
  }
}

Our inventory items flatten the fields we actually care about from that
shape and add store-specific fields (price, stock) plus a local id.
"""

from itertools import count
from threading import Lock

_id_counter = count(1)
_lock = Lock()


def _next_id():
    with _lock:
        return next(_id_counter)


def make_item(product_name, brands="", ingredients_text="", barcode="",
              image_url="", nutrition_grade="", category="",
              price=0.0, stock=0):
    """Build a new inventory record with a fresh id."""
    return {
        "id": _next_id(),
        "product_name": product_name,
        "brands": brands,
        "ingredients_text": ingredients_text,
        "barcode": barcode,
        "image_url": image_url,
        "nutrition_grade": nutrition_grade,
        "category": category,
        "price": round(float(price), 2),
        "stock": int(stock),
    }


# The "table". A plain list simulates storage; every route mutates this
# array directly (append / edit-in-place / remove).
INVENTORY = [
    make_item(
        product_name="Organic Almond Milk",
        brands="Silk",
        ingredients_text="Filtered water, almonds, cane sugar, sea salt, "
                          "sunflower lecithin, vitamin A palmitate.",
        barcode="0025293001165",
        image_url="https://images.openfoodfacts.org/almond-milk.jpg",
        nutrition_grade="b",
        category="Plant-based beverages",
        price=3.99,
        stock=24,
    ),
    make_item(
        product_name="Peanut Butter Crunchy",
        brands="Jif",
        ingredients_text="Roasted peanuts, sugar, palm oil, salt.",
        barcode="0051500255162",
        image_url="https://images.openfoodfacts.org/peanut-butter.jpg",
        nutrition_grade="d",
        category="Spreads",
        price=4.49,
        stock=15,
    ),
    make_item(
        product_name="Sparkling Water Lime",
        brands="LaCroix",
        ingredients_text="Carbonated water, natural lime flavor.",
        barcode="0011907711016",
        image_url="https://images.openfoodfacts.org/sparkling-water.jpg",
        nutrition_grade="a",
        category="Beverages",
        price=5.99,
        stock=48,
    ),
]


def reset(seed_items=None):
    """Utility for tests: clear and optionally reseed the table."""
    global _id_counter
    INVENTORY.clear()
    _id_counter = count(1)
    for item in (seed_items or []):
        INVENTORY.append(item)


def find_by_id(item_id):
    return next((i for i in INVENTORY if i["id"] == item_id), None)


def find_index_by_id(item_id):
    for idx, item in enumerate(INVENTORY):
        if item["id"] == item_id:
            return idx
    return -1
