import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import apigateway

STORE = "test-store"
ITEM = "check-item"
PRODUCT = f"/products/{STORE}/{ITEM}"

api = apigateway.find_api(config.HYBRID_API_NAME if sys.argv[1:] == ["part-2"] else config.API_NAME)
if api is None:
    raise SystemExit("API not found: run deploy.py first")
API_URL = api["ApiEndpoint"]


def call(method: str, path: str, body: dict | None = None) -> requests.Response:
    return requests.request(method, API_URL + path, json=body, timeout=20)


def check(name: str, response: requests.Response, status: int, valid: bool = True) -> None:
    if response.status_code != status or not valid:
        raise SystemExit(f"FAIL {name}: {response.status_code} {response.text}")
    print(f"OK   {name}")


def run_checks() -> None:
    response = call("GET", "/health")
    check("health", response, 200)

    product = {"store": STORE, "item": ITEM, "count": 20, "price": 12.5}
    response = call("POST", "/products", product)
    check("create product", response, 201, response.json() == product)
    response = call("POST", "/products", product)
    check("reject duplicate product", response, 409)

    response = call("GET", "/stores")
    check("list stores", response, 200, STORE in response.json())
    response = call("GET", f"/products?store={STORE}")
    check("filter by store", response, 200, {p["store"] for p in response.json()} == {STORE})

    response = call("PATCH", PRODUCT, {"count": 15})
    check("update stock", response, 200, response.json() == {**product, "count": 15})
    response = call("PATCH", PRODUCT, {"count": -1})
    check("reject negative stock", response, 400)

    order = {"store": STORE, "item": ITEM, "quantity": 2}
    response = call("POST", "/orders", order)
    check("create order", response, 201, response.json().get("total") == 25)
    order_id = response.json()["order_id"]
    response = call("GET", "/orders")
    check("list orders", response, 200, order_id in [o["order_id"] for o in response.json()])
    response = call("GET", PRODUCT)
    check("order reduces stock", response, 200, response.json().get("count") == 13)
    response = call("POST", "/orders", {**order, "quantity": 100})
    check("reject order without stock", response, 409)

    response = call("DELETE", PRODUCT)
    check("delete product", response, 200)
    response = call("GET", PRODUCT)
    check("deleted product not found", response, 404)


def main() -> None:
    print(f"API: {API_URL}")
    call("DELETE", PRODUCT)
    try:
        run_checks()
    finally:
        call("DELETE", PRODUCT)
    print("All checks passed")


if __name__ == "__main__":
    main()
