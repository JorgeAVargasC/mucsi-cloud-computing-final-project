from decimal import Decimal

import pytest

import catalog

PRODUCT = {"store": "madrid", "item": "webcam", "count": 5, "price": 49.9}
ORDER = {"store": "madrid", "item": "webcam", "quantity": 2}


def test_unknown_item_gets_default_price():
    assert catalog.price_for("laptop") == catalog.PRICES["laptop"]
    assert catalog.price_for("projector") == catalog.DEFAULT_PRICE


def test_valid_product_is_accepted():
    product = catalog.validate_new_product(PRODUCT)
    assert product == {**PRODUCT, "price": Decimal("49.9")}


@pytest.mark.parametrize(
    "change",
    [
        {"store": " "},
        {"item": None},
        {"count": -1},
        {"count": 1.5},
        {"count": "5"},
        {"count": True},
        {"price": -0.01},
        {"price": "10"},
        {"price": float("nan")},
    ],
)
def test_invalid_product_is_rejected(change):
    with pytest.raises(catalog.Invalid):
        catalog.validate_new_product({**PRODUCT, **change})


def test_patch_keeps_only_sent_fields():
    assert catalog.validate_patch({"count": 0}) == {"count": 0}


@pytest.mark.parametrize("body", [{}, {"store": "paris"}, {"count": -1}, {"price": None}])
def test_invalid_patch_is_rejected(body):
    with pytest.raises(catalog.Invalid):
        catalog.validate_patch(body)


def test_valid_order_is_accepted():
    assert catalog.validate_order(ORDER) == ORDER


@pytest.mark.parametrize("quantity", [0, -1, 1.5, None])
def test_invalid_quantity_is_rejected(quantity):
    with pytest.raises(catalog.Invalid):
        catalog.validate_order({**ORDER, "quantity": quantity})


def test_list_products_returns_all_sorted(inventory):
    products = catalog.list_products(inventory)
    assert [(p["store"], p["item"]) for p in products] == [
        ("madrid", "laptop"),
        ("madrid", "webcam"),
        ("paris", "laptop"),
    ]


def test_list_products_filters_by_store(inventory):
    assert [p["store"] for p in catalog.list_products(inventory, "paris")] == ["paris"]
    assert catalog.list_products(inventory, "rome") == []


def test_list_stores_has_no_duplicates(inventory):
    assert catalog.list_stores(inventory) == ["madrid", "paris"]


def test_get_product(inventory):
    assert catalog.get_product(inventory, "madrid", "webcam")["count"] == 5


def test_get_missing_product(inventory):
    with pytest.raises(catalog.NotFound):
        catalog.get_product(inventory, "madrid", "tablet")


def test_create_product(inventory):
    catalog.create_product(inventory, {**PRODUCT, "store": "rome"})
    assert catalog.get_product(inventory, "rome", "webcam")["price"] == Decimal("49.9")


def test_create_duplicate_keeps_the_original(inventory):
    with pytest.raises(catalog.Conflict):
        catalog.create_product(inventory, {**PRODUCT, "count": 99})
    assert catalog.get_product(inventory, "madrid", "webcam")["count"] == 5


def test_update_changes_only_sent_fields(inventory):
    updated = catalog.update_product(inventory, "madrid", "webcam", {"count": 8})
    assert updated == {**PRODUCT, "count": 8, "price": Decimal("49.9")}


def test_update_missing_product_does_not_create_it(inventory):
    with pytest.raises(catalog.NotFound):
        catalog.update_product(inventory, "madrid", "tablet", {"count": 8})
    with pytest.raises(catalog.NotFound):
        catalog.get_product(inventory, "madrid", "tablet")


def test_delete_product(inventory):
    catalog.delete_product(inventory, "madrid", "webcam")
    with pytest.raises(catalog.NotFound):
        catalog.delete_product(inventory, "madrid", "webcam")


def test_order_reduces_stock_and_is_saved(inventory, orders):
    order = catalog.create_order(inventory, orders, ORDER)
    assert order["total"] == Decimal("99.8")
    assert catalog.get_product(inventory, "madrid", "webcam")["count"] == 3
    assert catalog.list_orders(orders) == [order]


def test_order_can_use_all_the_stock(inventory, orders):
    catalog.create_order(inventory, orders, {**ORDER, "quantity": 5})
    assert catalog.get_product(inventory, "madrid", "webcam")["count"] == 0


def test_order_without_stock_changes_nothing(inventory, orders):
    with pytest.raises(catalog.Conflict):
        catalog.create_order(inventory, orders, {**ORDER, "quantity": 6})
    assert catalog.get_product(inventory, "madrid", "webcam")["count"] == 5
    assert catalog.list_orders(orders) == []


def test_order_for_missing_product(inventory, orders):
    with pytest.raises(catalog.NotFound):
        catalog.create_order(inventory, orders, {**ORDER, "item": "tablet"})


def test_orders_are_listed_newest_first(orders):
    for order_id, created_at in [("a", "2026-01-01"), ("b", "2026-01-03"), ("c", "2026-01-02")]:
        orders.put_item(Item={"order_id": order_id, "created_at": created_at})
    assert [order["order_id"] for order in catalog.list_orders(orders)] == ["b", "c", "a"]
