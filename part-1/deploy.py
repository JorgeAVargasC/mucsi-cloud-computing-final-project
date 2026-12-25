import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import dynamodb


def main() -> None:
    dynamodb.ensure_table(config.INVENTORY_TABLE, "store", "item", stream=True)
    dynamodb.ensure_table(config.ORDERS_TABLE, "order_id")
    print("DynamoDB tables ready")


if __name__ == "__main__":
    main()
