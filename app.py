"""
app.py

Flask API for the inventory service.

Routes
------
GET    /inventory                  -> list all items
GET    /inventory/<id>             -> fetch single item
POST   /inventory                  -> create item from JSON body
PATCH  /inventory/<id>             -> update fields on an item
DELETE /inventory/<id>             -> remove an item

GET    /off/lookup/<barcode>       -> live OpenFoodFacts lookup (no storage change)
GET    /off/search?q=<name>        -> live OpenFoodFacts search (no storage change)
POST   /inventory/from-off/<barcode> -> fetch from OFF and store as a new item
"""

from flask import Flask, jsonify, request

import mock_db
import off_client

app = Flask(__name__)

EDITABLE_FIELDS = {
    "product_name", "brands", "ingredients_text", "barcode",
    "image_url", "nutrition_grade", "category", "price", "stock",
}


def error(message, status):
    return jsonify({"error": message}), status


# ---------------------------------------------------------------- inventory

@app.get("/inventory")
def list_inventory():
    return jsonify(mock_db.INVENTORY), 200


@app.get("/inventory/<int:item_id>")
def get_inventory_item(item_id):
    item = mock_db.find_by_id(item_id)
    if item is None:
        return error(f"No item with id {item_id}", 404)
    return jsonify(item), 200


@app.post("/inventory")
def create_inventory_item():
    body = request.get_json(silent=True)
    if not body:
        return error("Request body must be JSON", 400)

    product_name = body.get("product_name")
    if not product_name:
        return error("'product_name' is required", 400)

    try:
        price = float(body.get("price", 0.0))
        stock = int(body.get("stock", 0))
    except (TypeError, ValueError):
        return error("'price' must be a number and 'stock' must be an integer", 400)

    item = mock_db.make_item(
        product_name=product_name,
        brands=body.get("brands", ""),
        ingredients_text=body.get("ingredients_text", ""),
        barcode=body.get("barcode", ""),
        image_url=body.get("image_url", ""),
        nutrition_grade=body.get("nutrition_grade", ""),
        category=body.get("category", ""),
        price=price,
        stock=stock,
    )
    mock_db.INVENTORY.append(item)
    return jsonify(item), 201


@app.patch("/inventory/<int:item_id>")
def update_inventory_item(item_id):
    item = mock_db.find_by_id(item_id)
    if item is None:
        return error(f"No item with id {item_id}", 404)

    body = request.get_json(silent=True)
    if not body:
        return error("Request body must be JSON", 400)

    unknown = set(body.keys()) - EDITABLE_FIELDS
    if unknown:
        return error(f"Unknown field(s): {', '.join(sorted(unknown))}", 400)

    if "price" in body:
        try:
            body["price"] = round(float(body["price"]), 2)
        except (TypeError, ValueError):
            return error("'price' must be a number", 400)

    if "stock" in body:
        try:
            body["stock"] = int(body["stock"])
        except (TypeError, ValueError):
            return error("'stock' must be an integer", 400)

    item.update(body)
    return jsonify(item), 200


@app.delete("/inventory/<int:item_id>")
def delete_inventory_item(item_id):
    idx = mock_db.find_index_by_id(item_id)
    if idx == -1:
        return error(f"No item with id {item_id}", 404)
    removed = mock_db.INVENTORY.pop(idx)
    return jsonify({"deleted": removed}), 200


# ------------------------------------------------------------- openfoodfacts

@app.get("/off/lookup/<barcode>")
def off_lookup(barcode):
    try:
        product = off_client.get_product_by_barcode(barcode)
    except off_client.OFFNotFoundError as exc:
        return error(str(exc), 404)
    except off_client.OFFApiError as exc:
        return error(str(exc), 503)
    return jsonify(product), 200


@app.get("/off/search")
def off_search():
    query = request.args.get("q", "").strip()
    if not query:
        return error("Query parameter 'q' is required", 400)
    try:
        results = off_client.search_products_by_name(query)
    except off_client.OFFApiError as exc:
        return error(str(exc), 503)
    return jsonify(results), 200


@app.post("/inventory/from-off/<barcode>")
def create_from_off(barcode):
    try:
        product = off_client.get_product_by_barcode(barcode)
    except off_client.OFFNotFoundError as exc:
        return error(str(exc), 404)
    except off_client.OFFApiError as exc:
        return error(str(exc), 503)

    body = request.get_json(silent=True) or {}
    try:
        price = float(body.get("price", 0.0))
        stock = int(body.get("stock", 0))
    except (TypeError, ValueError):
        return error("'price' must be a number and 'stock' must be an integer", 400)

    item = mock_db.make_item(
        product_name=product["product_name"],
        brands=product["brands"],
        ingredients_text=product["ingredients_text"],
        barcode=product["barcode"] or barcode,
        image_url=product["image_url"],
        nutrition_grade=product["nutrition_grade"],
        category=product["category"],
        price=price,
        stock=stock,
    )
    mock_db.INVENTORY.append(item)
    return jsonify(item), 201


if __name__ == "__main__":
    app.run(debug=True)
