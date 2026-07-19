"""
cli.py

Command-line client for the inventory Flask API.

Usage examples:
    python cli.py list
    python cli.py view 2
    python cli.py add --name "Oat Milk" --brand Oatly --price 3.5 --stock 10
    python cli.py update 2 --price 4.99 --stock 20
    python cli.py delete 2
    python cli.py find --barcode 0025293001165
    python cli.py find --name "almond milk"
    python cli.py add-from-api 0025293001165 --price 3.99 --stock 12
"""

import argparse
import sys

import requests

API_BASE = "http://127.0.0.1:5000"


def _request(method, path, **kwargs):
    """Central place to call the API and turn failures into friendly errors."""
    url = f"{API_BASE}{path}"
    try:
        resp = requests.request(method, url, timeout=10, **kwargs)
    except requests.exceptions.ConnectionError:
        print("Error: could not reach the API. Is the Flask server running "
              "(python app.py)?", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.Timeout:
        print("Error: request to the API timed out.", file=sys.stderr)
        sys.exit(1)

    if resp.status_code >= 400:
        try:
            msg = resp.json().get("error", resp.text)
        except ValueError:
            msg = resp.text
        print(f"Error ({resp.status_code}): {msg}", file=sys.stderr)
        return None

    try:
        return resp.json()
    except ValueError:
        return None


def cmd_list(_args):
    items = _request("GET", "/inventory")
    if items is None:
        return
    if not items:
        print("Inventory is empty.")
        return
    for item in items:
        print(f"[{item['id']}] {item['product_name']} ({item['brands']}) "
              f"- ${item['price']:.2f} - stock: {item['stock']}")


def cmd_view(args):
    item = _request("GET", f"/inventory/{args.id}")
    if item is None:
        return
    for key, value in item.items():
        print(f"{key}: {value}")


def cmd_add(args):
    body = {
        "product_name": args.name,
        "brands": args.brand or "",
        "ingredients_text": args.ingredients or "",
        "barcode": args.barcode or "",
        "price": args.price,
        "stock": args.stock,
    }
    item = _request("POST", "/inventory", json=body)
    if item:
        print(f"Created item [{item['id']}] {item['product_name']}")


def cmd_update(args):
    body = {}
    if args.name is not None:
        body["product_name"] = args.name
    if args.brand is not None:
        body["brands"] = args.brand
    if args.price is not None:
        body["price"] = args.price
    if args.stock is not None:
        body["stock"] = args.stock

    if not body:
        print("Nothing to update — provide at least one field.", file=sys.stderr)
        return

    item = _request("PATCH", f"/inventory/{args.id}", json=body)
    if item:
        print(f"Updated item [{item['id']}] {item['product_name']}")


def cmd_delete(args):
    result = _request("DELETE", f"/inventory/{args.id}")
    if result:
        print(f"Deleted item [{result['deleted']['id']}] "
              f"{result['deleted']['product_name']}")


def cmd_find(args):
    if args.barcode:
        product = _request("GET", f"/off/lookup/{args.barcode}")
        if product:
            for key, value in product.items():
                print(f"{key}: {value}")
    elif args.name:
        results = _request("GET", "/off/search", params={"q": args.name})
        if results is None:
            return
        if not results:
            print("No matches found.")
            return
        for i, product in enumerate(results, start=1):
            print(f"{i}. {product['product_name']} "
                  f"({product['brands']}) - barcode: {product['barcode']}")
    else:
        print("Provide --barcode or --name to search.", file=sys.stderr)


def cmd_add_from_api(args):
    body = {"price": args.price, "stock": args.stock}
    item = _request("POST", f"/inventory/from-off/{args.barcode}", json=body)
    if item:
        print(f"Added item [{item['id']}] {item['product_name']} from OpenFoodFacts")


def build_parser():
    parser = argparse.ArgumentParser(description="Inventory CLI (talks to the Flask API)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List all inventory items").set_defaults(func=cmd_list)

    p_view = sub.add_parser("view", help="View a single item")
    p_view.add_argument("id", type=int)
    p_view.set_defaults(func=cmd_view)

    p_add = sub.add_parser("add", help="Add a new inventory item")
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--brand")
    p_add.add_argument("--ingredients")
    p_add.add_argument("--barcode")
    p_add.add_argument("--price", type=float, default=0.0)
    p_add.add_argument("--stock", type=int, default=0)
    p_add.set_defaults(func=cmd_add)

    p_update = sub.add_parser("update", help="Update price/stock/etc on an item")
    p_update.add_argument("id", type=int)
    p_update.add_argument("--name")
    p_update.add_argument("--brand")
    p_update.add_argument("--price", type=float)
    p_update.add_argument("--stock", type=int)
    p_update.set_defaults(func=cmd_update)

    p_delete = sub.add_parser("delete", help="Delete an item")
    p_delete.add_argument("id", type=int)
    p_delete.set_defaults(func=cmd_delete)

    p_find = sub.add_parser("find", help="Look up a product on OpenFoodFacts")
    p_find.add_argument("--barcode")
    p_find.add_argument("--name")
    p_find.set_defaults(func=cmd_find)

    p_afapi = sub.add_parser("add-from-api", help="Add inventory item using OpenFoodFacts data")
    p_afapi.add_argument("barcode")
    p_afapi.add_argument("--price", type=float, default=0.0)
    p_afapi.add_argument("--stock", type=int, default=0)
    p_afapi.set_defaults(func=cmd_add_from_api)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
