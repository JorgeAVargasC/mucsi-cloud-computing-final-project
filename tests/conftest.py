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
def inventory(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        table = boto3.resource("dynamodb", region_name="us-east-1").create_table(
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
        yield table
