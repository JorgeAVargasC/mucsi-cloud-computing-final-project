from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

PRODUCTS = [
    {"store": "paris", "item": "laptop", "count": 95, "price": Decimal("900")},
    {"store": "madrid", "item": "webcam", "count": 5, "price": Decimal("49.9")},
    {"store": "madrid", "item": "laptop", "count": 120, "price": Decimal("900")},
]


@pytest.fixture
def dynamodb(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        yield boto3.resource("dynamodb", region_name="us-east-1")


@pytest.fixture
def inventory(dynamodb):
    table = dynamodb.create_table(
        TableName="inventory",
        KeySchema=[
            {"AttributeName": "store", "KeyType": "HASH"},
            {"AttributeName": "item", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "store", "AttributeType": "S"},
            {"AttributeName": "item", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    for product in PRODUCTS:
        table.put_item(Item=product)
    return table


@pytest.fixture
def orders(dynamodb):
    return dynamodb.create_table(
        TableName="orders",
        KeySchema=[{"AttributeName": "order_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "order_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
