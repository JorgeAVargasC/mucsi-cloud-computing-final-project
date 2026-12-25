import importlib
import sys

import pytest


def record(event_name, item, count):
    product = {"store": {"S": "madrid"}, "item": {"S": item}, "count": {"N": str(count)}}
    image = {} if event_name == "REMOVE" else {"NewImage": product}
    return {"eventName": event_name, "dynamodb": image}


@pytest.fixture
def notify(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("LOW_STOCK_THRESHOLD", "10")
    monkeypatch.setenv("TOPIC_ARN", "alerts")
    sys.modules.pop("notify_low_stock", None)
    function = importlib.import_module("notify_low_stock")
    messages = []
    monkeypatch.setattr(function.sns, "publish", lambda **message: messages.append(message["Message"]))

    def notify(*records):
        function.lambda_handler({"Records": records}, None)
        return messages

    return notify


def test_low_stock_products_share_one_message(notify):
    messages = notify(record("INSERT", "webcam", 3), record("MODIFY", "monitor", 9))
    assert messages == ["Products below 10 units:\nmadrid / webcam: 3 left\nmadrid / monitor: 9 left"]


def test_enough_stock_sends_nothing(notify):
    assert notify(record("INSERT", "webcam", 10)) == []


def test_deleted_product_sends_nothing(notify):
    assert notify(record("REMOVE", "webcam", 0)) == []
