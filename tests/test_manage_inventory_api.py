import importlib
import json
import sys

import boto3
import pytest

PRODUCT = {"store": "rome", "item": "webcam", "count": 5, "price": 49.9}
ORDER = {"store": "madrid", "item": "webcam", "quantity": 2}
WEBCAM = {"store": "madrid", "item": "webcam"}
MISSING = {"store": "madrid", "item": "tablet"}


@pytest.fixture
def call(monkeypatch, inventory, orders):
    topic = boto3.client("sns", region_name="us-east-1").create_topic(Name="alerts")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("INVENTORY_TABLE", inventory.name)
    monkeypatch.setenv("ORDERS_TABLE", orders.name)
    monkeypatch.setenv("TOPIC_ARN", topic["TopicArn"])
    sys.modules.pop("manage_inventory_api", None)
    api = importlib.import_module("manage_inventory_api")

    def call(route, path=None, query=None, body=None):
        event = {"routeKey": route, "pathParameters": path, "queryStringParameters": query}
        if body is not None:
            event["body"] = body if isinstance(body, str) else json.dumps(body)
        response = api.lambda_handler(event, None)
        return response["statusCode"], json.loads(response["body"])

    return call


def test_health(call):
    assert call("GET /health") == (200, {"status": "ok"})


def test_stores(call):
    assert call("GET /stores") == (200, ["madrid", "paris"])


def test_products_can_be_filtered(call):
    assert len(call("GET /products")[1]) == 3
    assert len(call("GET /products", query={"store": "madrid"})[1]) == 2


def test_product_lifecycle(call):
    path = {"store": "rome", "item": "webcam"}
    assert call("POST /products", body=PRODUCT) == (201, PRODUCT)
    assert call("POST /products", body=PRODUCT)[0] == 409
    assert call("PATCH /products/{store}/{item}", path, body={"count": 7})[1]["count"] == 7
    assert call("GET /products/{store}/{item}", path) == (200, {**PRODUCT, "count": 7})
    assert call("DELETE /products/{store}/{item}", path)[0] == 200
    assert call("GET /products/{store}/{item}", path)[0] == 404


def test_negative_stock_is_rejected(call):
    status, body = call("PATCH /products/{store}/{item}", WEBCAM, body={"count": -1})
    assert (status, body) == (400, {"error": "count must be an integer >= 0"})


@pytest.mark.parametrize("body", ["{bad json", "[]", None])
def test_invalid_body_is_rejected(call, body):
    assert call("POST /products", body=body)[0] == 400


def test_missing_product(call):
    assert call("PATCH /products/{store}/{item}", MISSING, body={"count": 1})[0] == 404
    assert call("DELETE /products/{store}/{item}", MISSING)[0] == 404


def test_orders(call):
    status, order = call("POST /orders", body=ORDER)
    assert (status, order["total"]) == (201, 99.8)
    assert call("GET /orders") == (200, [order])
    assert call("POST /orders", body={**ORDER, "quantity": 4})[0] == 409


def test_order_is_kept_when_sns_fails(call, monkeypatch):
    monkeypatch.setenv("TOPIC_ARN", "arn:aws:sns:us-east-1:123456789012:missing")
    assert call("POST /orders", body=ORDER)[0] == 201
