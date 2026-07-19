import os
import sys
from unittest.mock import MagicMock, patch

import pytest
import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import off_client  # noqa: E402


def _mock_response(json_data, status_ok=True):
    resp = MagicMock()
    resp.json.return_value = json_data
    if status_ok:
        resp.raise_for_status.return_value = None
    else:
        resp.raise_for_status.side_effect = requests.exceptions.HTTPError("bad status")
    return resp


def test_get_product_by_barcode_success():
    fake = {
        "status": 1,
        "product": {
            "product_name": "Almond Milk",
            "brands": "Silk",
            "ingredients_text": "water, almonds",
            "code": "123",
            "image_url": "http://img",
            "nutrition_grades": "b",
            "categories": "Beverages, Plant milks",
        },
    }
    with patch("off_client.requests.get", return_value=_mock_response(fake)):
        result = off_client.get_product_by_barcode("123")

    assert result["product_name"] == "Almond Milk"
    assert result["brands"] == "Silk"
    assert result["category"] == "Beverages"


def test_get_product_by_barcode_not_found():
    fake = {"status": 0}
    with patch("off_client.requests.get", return_value=_mock_response(fake)):
        with pytest.raises(off_client.OFFNotFoundError):
            off_client.get_product_by_barcode("000")


def test_get_product_by_barcode_network_error():
    with patch("off_client.requests.get",
               side_effect=requests.exceptions.ConnectionError("no network")):
        with pytest.raises(off_client.OFFApiError):
            off_client.get_product_by_barcode("123")


def test_get_product_by_barcode_http_error():
    resp = _mock_response({}, status_ok=False)
    with patch("off_client.requests.get", return_value=resp):
        with pytest.raises(off_client.OFFApiError):
            off_client.get_product_by_barcode("123")


def test_search_products_by_name_success():
    fake = {
        "products": [
            {"product_name": "Almond Milk", "brands": "Silk", "code": "123"},
            {"product_name": "Oat Milk", "brands": "Oatly", "code": "456"},
        ]
    }
    with patch("off_client.requests.get", return_value=_mock_response(fake)):
        results = off_client.search_products_by_name("milk")

    assert len(results) == 2
    assert results[0]["product_name"] == "Almond Milk"


def test_search_products_by_name_empty():
    with patch("off_client.requests.get", return_value=_mock_response({"products": []})):
        results = off_client.search_products_by_name("zzz-nonexistent")
    assert results == []


def test_search_products_by_name_network_error():
    with patch("off_client.requests.get",
               side_effect=requests.exceptions.Timeout("timed out")):
        with pytest.raises(off_client.OFFApiError):
            off_client.search_products_by_name("milk")
