import importlib
import sys

import pytest
from fastapi.testclient import TestClient

HEADERS = {"x-origin-secret": "secret"}
PRODUCT = {"store": "rome", "item": "webcam", "count": 5, "price": 49.9}


@pytest.fixture
def client(monkeypatch, inventory):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("INVENTORY_TABLE", inventory.name)
    monkeypatch.setenv("ORIGIN_SECRET", "secret")
    sys.modules.pop("main", None)
    return TestClient(importlib.import_module("main").app, headers=HEADERS)


def test_health(client):
    response = client.get("/health")
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


@pytest.mark.parametrize("secret", ["", "wrong"])
def test_requests_without_the_secret_are_rejected(client, secret):
    assert client.get("/products", headers={"x-origin-secret": secret}).status_code == 403


def test_stores_and_products(client):
    assert client.get("/stores").json() == ["madrid", "paris"]
    assert len(client.get("/products").json()) == 3
    assert len(client.get("/products?store=madrid").json()) == 2


def test_product_lifecycle(client):
    response = client.post("/products", json=PRODUCT)
    assert (response.status_code, response.json()) == (201, PRODUCT)
    assert client.post("/products", json=PRODUCT).status_code == 409
    assert client.patch("/products/rome/webcam", json={"count": 7}).json() == {**PRODUCT, "count": 7}
    assert client.get("/products/rome/webcam").json() == {**PRODUCT, "count": 7}
    assert client.delete("/products/rome/webcam").status_code == 200
    assert client.get("/products/rome/webcam").status_code == 404


def test_negative_stock_is_rejected(client):
    response = client.patch("/products/madrid/webcam", json={"count": -1})
    assert (response.status_code, response.json()) == (400, {"error": "count must be an integer >= 0"})


@pytest.mark.parametrize("body", ["{bad json", "[]", ""])
def test_invalid_body_is_rejected(client, body):
    response = client.post("/products", content=body, headers={"content-type": "application/json"})
    assert (response.status_code, response.json()) == (400, {"error": "body must be a JSON object"})
