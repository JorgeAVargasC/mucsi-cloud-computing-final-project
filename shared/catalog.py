from decimal import Decimal

from boto3.dynamodb.conditions import Key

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
