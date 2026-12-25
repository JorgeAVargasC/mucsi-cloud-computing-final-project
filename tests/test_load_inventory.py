import importlib
import io
import sys

import catalog

EVENT = {"Records": [{"s3": {"bucket": {"name": "uploads"}, "object": {"key": "new+stock.csv"}}}]}


def test_csv_is_loaded_with_prices(monkeypatch, inventory):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("INVENTORY_TABLE", inventory.name)
    sys.modules.pop("load_inventory", None)
    function = importlib.import_module("load_inventory")

    content = b"Store,Item,Count\nrome,laptop,7\nmadrid,webcam,150\n"
    files = {("uploads", "new stock.csv"): content}
    monkeypatch.setattr(
        function.s3, "get_object", lambda Bucket, Key: {"Body": io.BytesIO(files[Bucket, Key])}
    )
    function.lambda_handler(EVENT, None)

    assert catalog.get_product(inventory, "rome", "laptop") == {
        "store": "rome",
        "item": "laptop",
        "count": 7,
        "price": catalog.PRICES["laptop"],
    }
    assert catalog.get_product(inventory, "madrid", "webcam")["count"] == 150
