import os
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import mock_db  # noqa: E402
import off_client  # noqa: E402
from app import app  # noqa: E402


@pytest.fixture
def client():
    app.config["TESTING"] = True
    # Reset the id counter first, THEN build seed items, so ids come out
    # deterministic (1, 2, ...) regardless of what ran before this test.
    mock_db.reset()
    mock_db.INVENTORY.append(
        mock_db.make_item(product_name="Test Milk", brands="TestBrand",
                           barcode="111", price=2.5, stock=5))
    mock_db.INVENTORY.append(
        mock_db.make_item(product_name="Test Juice", brands="TestBrand",
                           barcode="222", price=1.5, stock=10))
    with app.test_client() as c:
        yield c


# --------------------------------------------------------------------- GET

def test_list_inventory(client):
    resp = client.get("/inventory")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 2
    assert data[0]["product_name"] == "Test Milk"


def test_get_single_item(client):
    resp = client.get("/inventory/1")
    assert resp.status_code == 200
    assert resp.get_json()["product_name"] == "Test Milk"


def test_get_single_item_not_found(client):
    resp = client.get("/inventory/999")
    assert resp.status_code == 404
    assert "error" in resp.get_json()


# -------------------------------------------------------------------- POST

def test_create_item(client):
    body = {"product_name": "New Item", "brands": "Acme", "price": 9.99, "stock": 3}
    resp = client.post("/inventory", json=body)
    assert resp.status_code == 201
    created = resp.get_json()
    assert created["product_name"] == "New Item"
    assert created["id"] == 3

    listing = client.get("/inventory").get_json()
    assert len(listing) == 3


def test_create_item_missing_name(client):
    resp = client.post("/inventory", json={"brands": "Acme"})
    assert resp.status_code == 400


def test_create_item_bad_price(client):
    resp = client.post("/inventory", json={"product_name": "X", "price": "abc"})
    assert resp.status_code == 400


def test_create_item_no_body(client):
    resp = client.post("/inventory", data="not json", content_type="text/plain")
    assert resp.status_code == 400


# ------------------------------------------------------------------- PATCH

def test_update_item(client):
    resp = client.patch("/inventory/1", json={"price": 3.75, "stock": 8})
    assert resp.status_code == 200
    updated = resp.get_json()
    assert updated["price"] == 3.75
    assert updated["stock"] == 8


def test_update_item_not_found(client):
    resp = client.patch("/inventory/999", json={"price": 3.75})
    assert resp.status_code == 404


def test_update_item_unknown_field(client):
    resp = client.patch("/inventory/1", json={"not_a_field": 1})
    assert resp.status_code == 400


def test_update_item_bad_stock(client):
    resp = client.patch("/inventory/1", json={"stock": "many"})
    assert resp.status_code == 400


# ------------------------------------------------------------------ DELETE

def test_delete_item(client):
    resp = client.delete("/inventory/1")
    assert resp.status_code == 200
    assert resp.get_json()["deleted"]["id"] == 1

    resp2 = client.get("/inventory/1")
    assert resp2.status_code == 404


def test_delete_item_not_found(client):
    resp = client.delete("/inventory/999")
    assert resp.status_code == 404


# ---------------------------------------------------------- OFF endpoints

def test_off_lookup_success(client):
    fake_product = {
        "product_name": "Fake Product", "brands": "FakeBrand",
        "ingredients_text": "", "barcode": "999", "image_url": "",
        "nutrition_grade": "a", "category": "",
    }
    with patch("app.off_client.get_product_by_barcode", return_value=fake_product):
        resp = client.get("/off/lookup/999")
    assert resp.status_code == 200
    assert resp.get_json()["product_name"] == "Fake Product"


def test_off_lookup_not_found(client):
    with patch("app.off_client.get_product_by_barcode",
               side_effect=off_client.OFFNotFoundError("nope")):
        resp = client.get("/off/lookup/000")
    assert resp.status_code == 404


def test_off_lookup_api_failure(client):
    with patch("app.off_client.get_product_by_barcode",
               side_effect=off_client.OFFApiError("down")):
        resp = client.get("/off/lookup/000")
    assert resp.status_code == 503


def test_off_search_requires_query(client):
    resp = client.get("/off/search")
    assert resp.status_code == 400


def test_off_search_success(client):
    with patch("app.off_client.search_products_by_name", return_value=[{"product_name": "A"}]):
        resp = client.get("/off/search?q=milk")
    assert resp.status_code == 200
    assert resp.get_json() == [{"product_name": "A"}]


def test_create_from_off_success(client):
    fake_product = {
        "product_name": "OFF Product", "brands": "OFFBrand",
        "ingredients_text": "water", "barcode": "555", "image_url": "",
        "nutrition_grade": "c", "category": "Snacks",
    }
    with patch("app.off_client.get_product_by_barcode", return_value=fake_product):
        resp = client.post("/inventory/from-off/555", json={"price": 2.0, "stock": 4})
    assert resp.status_code == 201
    created = resp.get_json()
    assert created["product_name"] == "OFF Product"
    assert created["price"] == 2.0

    listing = client.get("/inventory").get_json()
    assert len(listing) == 3


def test_create_from_off_not_found(client):
    with patch("app.off_client.get_product_by_barcode",
               side_effect=off_client.OFFNotFoundError("nope")):
        resp = client.post("/inventory/from-off/000", json={})
    assert resp.status_code == 404


def test_create_from_off_api_error(client):
    with patch("app.off_client.get_product_by_barcode",
               side_effect=off_client.OFFApiError("down")):
        resp = client.post("/inventory/from-off/000", json={})
    assert resp.status_code == 503
