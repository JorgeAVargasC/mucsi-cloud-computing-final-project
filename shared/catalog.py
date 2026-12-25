from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from boto3.dynamodb.conditions import Attr, Key

PRICES = {
    "laptop": Decimal("900"),
    "mouse": Decimal("20"),
    "keyboard": Decimal("45"),
    "monitor": Decimal("180"),
    "headphones": Decimal("60"),
    "webcam": Decimal("50"),
    "tablet": Decimal("300"),
    "usb_hub": Decimal("25"),
    "speakers": Decimal("40"),
}
DEFAULT_PRICE = Decimal("10")


class Invalid(Exception):
    pass


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


def price_for(item: str) -> Decimal:
    return PRICES.get(item, DEFAULT_PRICE)


def validate_new_product(body: dict) -> dict:
    return {
        "store": _text(body, "store"),
        "item": _text(body, "item"),
        "count": _integer(body, "count", minimum=0),
        "price": _price(body),
    }


def validate_patch(body: dict) -> dict:
    changes = {}
    if "count" in body:
        changes["count"] = _integer(body, "count", minimum=0)
    if "price" in body:
        changes["price"] = _price(body)
    if not changes:
        raise Invalid("count or price is required")
    return changes


def validate_order(body: dict) -> dict:
    return {
        "store": _text(body, "store"),
        "item": _text(body, "item"),
        "quantity": _integer(body, "quantity", minimum=1),
    }


def list_products(table, store: str | None = None) -> list[dict]:
    if store:
        products = _read_all(table.query, KeyConditionExpression=Key("store").eq(store))
    else:
        products = _read_all(table.scan)
    return sorted(products, key=lambda product: (product["store"], product["item"]))


def list_stores(table) -> list[str]:
    return sorted({product["store"] for product in list_products(table)})


def get_product(table, store: str, item: str) -> dict:
    product = table.get_item(Key={"store": store, "item": item}).get("Item")
    if not product:
        raise NotFound("product not found")
    return product


def create_product(table, body: dict) -> dict:
    product = validate_new_product(body)
    try:
        table.put_item(Item=product, ConditionExpression=Attr("store").not_exists())
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        raise Conflict("product already exists")
    return product


def update_product(table, store: str, item: str, body: dict) -> dict:
    changes = validate_patch(body)
    try:
        response = table.update_item(
            Key={"store": store, "item": item},
            # "count" es palabra reservada en DynamoDB: los alias "#" evitan el conflicto.
            UpdateExpression="SET " + ", ".join(f"#{field} = :{field}" for field in changes),
            ExpressionAttributeNames={f"#{field}": field for field in changes},
            ExpressionAttributeValues={f":{field}": value for field, value in changes.items()},
            ConditionExpression=Attr("store").exists(),
            ReturnValues="ALL_NEW",
        )
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        raise NotFound("product not found")
    return response["Attributes"]


def delete_product(table, store: str, item: str) -> dict:
    response = table.delete_item(Key={"store": store, "item": item}, ReturnValues="ALL_OLD")
    if "Attributes" not in response:
        raise NotFound("product not found")
    return response["Attributes"]


def create_order(inventory, orders, body: dict) -> dict:
    order = validate_order(body)
    product = get_product(inventory, order["store"], order["item"])
    order["order_id"] = str(uuid4())
    order["total"] = product["price"] * order["quantity"]
    order["created_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # Se aplican las dos escrituras o ninguna.
    client = inventory.meta.client
    try:
        client.transact_write_items(
            TransactItems=[
                {
                    "Update": {
                        "TableName": inventory.name,
                        "Key": {"store": order["store"], "item": order["item"]},
                        "UpdateExpression": "SET #count = #count - :quantity",
                        "ConditionExpression": "#count >= :quantity",
                        "ExpressionAttributeNames": {"#count": "count"},
                        "ExpressionAttributeValues": {":quantity": order["quantity"]},
                    }
                },
                {"Put": {"TableName": orders.name, "Item": order}},
            ]
        )
    except client.exceptions.TransactionCanceledException:
        raise Conflict("insufficient stock or product being updated")
    return order


def list_orders(orders) -> list[dict]:
    return sorted(_read_all(orders.scan), key=lambda order: order["created_at"], reverse=True)


# DynamoDB devuelve como máximo 1 MB por llamada; LastEvaluatedKey indica que hay más.
def _read_all(read, **params) -> list[dict]:
    page = read(**params)
    records = page["Items"]
    while "LastEvaluatedKey" in page:
        page = read(**params, ExclusiveStartKey=page["LastEvaluatedKey"])
        records += page["Items"]
    return records


def _text(body: dict, field: str) -> str:
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Invalid(f"{field} is required")
    return value.strip()


# type() en lugar de isinstance(): True y False también son int en Python.
def _integer(body: dict, field: str, minimum: int) -> int:
    value = body.get(field)
    if type(value) is not int or value < minimum:
        raise Invalid(f"{field} must be an integer >= {minimum}")
    return value


def _price(body: dict) -> Decimal:
    value = body.get("price")
    if type(value) not in (int, float) or not 0 <= value < float("inf"):
        raise Invalid("price must be a number >= 0")
    return Decimal(str(value))
