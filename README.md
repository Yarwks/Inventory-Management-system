# OpenFoodFacts Inventory Service

A small Flask API + CLI for managing a store's inventory, enriched with live
product data from the [OpenFoodFacts](https://world.openfoodfacts.org) API.

## Files

| File | Purpose |
|---|---|
| `mock_db.py` | Simulated storage — a plain Python list (`INVENTORY`) that every route reads/mutates directly. Each item carries a unique auto-incrementing `id`. |
| `off_client.py` | Wrapper around the live OpenFoodFacts HTTP API (barcode lookup + name search). Raises `OFFNotFoundError` / `OFFApiError` so callers can translate failures into clean HTTP responses. |
| `app.py` | Flask app exposing the REST endpoints below. |
| `cli.py` | Command-line client that talks to the Flask API over HTTP (`requests`). |
| `tests/` | pytest suite covering the API, the CLI, and the OpenFoodFacts client, all with mocked HTTP where appropriate. |

## Data model

Each inventory item is a flattened, store-relevant subset of the shape
OpenFoodFacts returns (`status` / `product` wrapper), plus store fields:

```json
{
  "id": 1,
  "product_name": "Organic Almond Milk",
  "brands": "Silk",
  "ingredients_text": "Filtered water, almonds, cane sugar, ...",
  "barcode": "0025293001165",
  "image_url": "https://images.openfoodfacts.org/almond-milk.jpg",
  "nutrition_grade": "b",
  "category": "Plant-based beverages",
  "price": 3.99,
  "stock": 24
}
```

`price` and `stock` are store-only fields not present in OpenFoodFacts;
everything else is sourced from (or shaped like) OFF's `product` object.

## Routes

| Method | Path | Input | Output | Effect on data | CLI trigger |
|---|---|---|---|---|---|
| GET | `/inventory` | — | `200` array of items | none (read) | `list` |
| GET | `/inventory/<id>` | id in path | `200` item / `404` | none (read) | `view <id>` |
| POST | `/inventory` | JSON body: `product_name` (required), `brands`, `ingredients_text`, `barcode`, `price`, `stock` | `201` created item / `400` | appends a new row to `INVENTORY` | `add --name ...` |
| PATCH | `/inventory/<id>` | JSON body: any subset of editable fields | `200` updated item / `404` / `400` | mutates the matching row in place | `update <id> --price ...` |
| DELETE | `/inventory/<id>` | id in path | `200` `{"deleted": item}` / `404` | removes the row from `INVENTORY` | `delete <id>` |
| GET | `/off/lookup/<barcode>` | barcode in path | `200` OFF product / `404` / `503` | none — live external lookup only, does not touch storage | `find --barcode ...` |
| GET | `/off/search?q=` | query string `q` | `200` array of OFF candidates / `400` / `503` | none — live external lookup only | `find --name ...` |
| POST | `/inventory/from-off/<barcode>` | barcode in path + optional JSON body (`price`, `stock`) | `201` created item / `404` / `503` / `400` | fetches product data from OFF, appends a new row to `INVENTORY` | `add-from-api <barcode> --price ... --stock ...` |

## Running it

```bash
pip install -r requirements.txt

# Terminal 1: start the API
python app.py                 # http://127.0.0.1:5000, Flask debug mode on

# Terminal 2: use the CLI against it
python cli.py list
python cli.py view 1
python cli.py add --name "Oat Milk" --brand Oatly --price 3.50 --stock 10
python cli.py update 1 --price 4.25 --stock 30
python cli.py delete 2
python cli.py find --barcode 3017620422003
python cli.py find --name "peanut butter"
python cli.py add-from-api 3017620422003 --price 4.99 --stock 12
```

You can also drive the API directly with `curl` or Postman, e.g.:

```bash
curl -X POST http://127.0.0.1:5000/inventory \
  -H "Content-Type: application/json" \
  -d '{"product_name": "Oat Milk", "brands": "Oatly", "price": 3.5, "stock": 10}'
```

## Error handling

- Missing/invalid JSON body → `400` with `{"error": "..."}`.
- `product_name` required on create → `400` if absent.
- Non-numeric `price` / non-integer `stock` → `400`.
- Unknown fields on `PATCH` → `400`.
- Unknown `id` on GET/PATCH/DELETE → `404`.
- OpenFoodFacts has no matching product → `404` (`OFFNotFoundError`).
- OpenFoodFacts unreachable / times out / HTTP error → `503` (`OFFApiError`).
- CLI: can't reach the Flask server → friendly message on stderr, exit code 1.
- CLI: API returns an error status → prints `Error (<status>): <message>` to stderr instead of crashing.

## Tests

```bash
pytest tests/ -v
```

- `tests/test_api.py` — Flask test client hits every route; OFF calls are
  mocked with `unittest.mock.patch` so tests never touch the network.
- `tests/test_off_client.py` — mocks `requests.get` to simulate found,
  not-found, and network-failure responses from OpenFoodFacts.
- `tests/test_cli.py` — mocks `requests.request` to verify each CLI command
  builds the right HTTP call and handles success/error responses correctly.

Debugging: `app.py` runs with `debug=True` (Flask Debug Mode) for
auto-reload and the interactive debugger; use Postman or `curl` to validate
individual routes while it's running.
