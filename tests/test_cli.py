import os
import sys
from unittest.mock import MagicMock, patch

import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import cli  # noqa: E402


def _mock_response(json_data, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.text = str(json_data)
    return resp


def test_cmd_list_prints_items(capsys):
    items = [{"id": 1, "product_name": "Milk", "brands": "Silk", "price": 3.0, "stock": 5}]
    with patch("cli.requests.request", return_value=_mock_response(items)):
        cli.main(["list"])
    out = capsys.readouterr().out
    assert "Milk" in out
    assert "[1]" in out


def test_cmd_list_empty(capsys):
    with patch("cli.requests.request", return_value=_mock_response([])):
        cli.main(["list"])
    assert "empty" in capsys.readouterr().out.lower()


def test_cmd_view(capsys):
    item = {"id": 2, "product_name": "Juice", "price": 1.5}
    with patch("cli.requests.request", return_value=_mock_response(item)):
        cli.main(["view", "2"])
    out = capsys.readouterr().out
    assert "product_name: Juice" in out


def test_cmd_add_calls_post(capsys):
    created = {"id": 5, "product_name": "New Item"}
    with patch("cli.requests.request", return_value=_mock_response(created, 201)) as mock_req:
        cli.main(["add", "--name", "New Item", "--price", "2.5", "--stock", "3"])
    mock_req.assert_called_once()
    method, url = mock_req.call_args.args
    assert method == "POST"
    assert url.endswith("/inventory")
    body = mock_req.call_args.kwargs["json"]
    assert body["product_name"] == "New Item"
    assert "Created item" in capsys.readouterr().out


def test_cmd_update_no_fields(capsys):
    cli.main(["update", "1"])
    err = capsys.readouterr().err
    assert "Nothing to update" in err


def test_cmd_update_calls_patch():
    updated = {"id": 1, "product_name": "Milk"}
    with patch("cli.requests.request", return_value=_mock_response(updated)) as mock_req:
        cli.main(["update", "1", "--price", "9.99"])
    method, url = mock_req.call_args.args
    assert method == "PATCH"
    assert url.endswith("/inventory/1")
    assert mock_req.call_args.kwargs["json"] == {"price": 9.99}


def test_cmd_delete(capsys):
    result = {"deleted": {"id": 3, "product_name": "Gone"}}
    with patch("cli.requests.request", return_value=_mock_response(result)):
        cli.main(["delete", "3"])
    assert "Deleted item [3] Gone" in capsys.readouterr().out


def test_cmd_find_barcode(capsys):
    product = {"product_name": "Almond Milk", "brands": "Silk"}
    with patch("cli.requests.request", return_value=_mock_response(product)):
        cli.main(["find", "--barcode", "123"])
    assert "product_name: Almond Milk" in capsys.readouterr().out


def test_cmd_find_name_no_results(capsys):
    with patch("cli.requests.request", return_value=_mock_response([])):
        cli.main(["find", "--name", "nonexistent"])
    assert "No matches found" in capsys.readouterr().out


def test_cmd_find_requires_arg(capsys):
    cli.main(["find"])
    assert "Provide --barcode or --name" in capsys.readouterr().err


def test_cmd_add_from_api(capsys):
    created = {"id": 9, "product_name": "OFF Item"}
    with patch("cli.requests.request", return_value=_mock_response(created, 201)):
        cli.main(["add-from-api", "555", "--price", "1.0", "--stock", "2"])
    assert "Added item [9] OFF Item from OpenFoodFacts" in capsys.readouterr().out


def test_connection_error_exits(capsys):
    with patch("cli.requests.request", side_effect=requests.exceptions.ConnectionError):
        try:
            cli.main(["list"])
        except SystemExit as exc:
            assert exc.code == 1
    err = capsys.readouterr().err
    assert "could not reach the API" in err


def test_api_error_status_printed(capsys):
    with patch("cli.requests.request", return_value=_mock_response({"error": "bad"}, 400)):
        cli.main(["view", "1"])
    err = capsys.readouterr().err
    assert "Error (400)" in err
