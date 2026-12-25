import json
import os

import boto3
from botocore.exceptions import ClientError

import catalog

dynamodb = boto3.resource("dynamodb")
sns = boto3.client("sns")
inventory = dynamodb.Table(os.environ["INVENTORY_TABLE"])
orders = dynamodb.Table(os.environ["ORDERS_TABLE"])


def health(path, query, body):
    return 200, {"status": "ok"}


def list_stores(path, query, body):
    return 200, catalog.list_stores(inventory)


def list_products(path, query, body):
    return 200, catalog.list_products(inventory, query.get("store"))


def get_product(path, query, body):
    return 200, catalog.get_product(inventory, path["store"], path["item"])


def create_product(path, query, body):
    return 201, catalog.create_product(inventory, body)


def update_product(path, query, body):
    return 200, catalog.update_product(inventory, path["store"], path["item"], body)


def delete_product(path, query, body):
    return 200, catalog.delete_product(inventory, path["store"], path["item"])


def list_orders(path, query, body):
    return 200, catalog.list_orders(orders)


def create_order(path, query, body):
    order = catalog.create_order(inventory, orders, body)
    notify_order(order)
    return 201, order


ROUTES = {
    "GET /health": health,
    "GET /stores": list_stores,
    "GET /products": list_products,
    "GET /products/{store}/{item}": get_product,
    "POST /products": create_product,
    "PATCH /products/{store}/{item}": update_product,
    "DELETE /products/{store}/{item}": delete_product,
    "GET /orders": list_orders,
    "POST /orders": create_order,
}


def lambda_handler(event, context):
    route = ROUTES[event["routeKey"]]
    path = event.get("pathParameters") or {}
    query = event.get("queryStringParameters") or {}
    try:
        status, result = route(path, query, parse_body(event))
    except catalog.Invalid as error:
        status, result = 400, {"error": str(error)}
    except catalog.NotFound as error:
        status, result = 404, {"error": str(error)}
    except catalog.Conflict as error:
        status, result = 409, {"error": str(error)}
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(result, default=to_number),
    }


def parse_body(event) -> dict:
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        raise catalog.Invalid("body is not valid JSON")
    if not isinstance(body, dict):
        raise catalog.Invalid("body must be a JSON object")
    return body


def to_number(value) -> int | float:
    return int(value) if value % 1 == 0 else float(value)


# El pedido ya está guardado: un fallo de SNS se registra, pero no se devuelve como error.
def notify_order(order: dict) -> None:
    try:
        sns.publish(
            TopicArn=os.environ["TOPIC_ARN"],
            Subject="New order",
            Message=(
                f"Order {order['order_id']}\n"
                f"{order['quantity']} x {order['item']} ({order['store']})\n"
                f"Total: {order['total']:.2f} EUR"
            ),
        )
    except ClientError as error:
        print(f"SNS publish failed: {error}")
