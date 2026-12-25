from decimal import Decimal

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
