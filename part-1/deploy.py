import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import dynamodb, lambdas, sns


def main() -> None:
    dynamodb.ensure_table(config.INVENTORY_TABLE, "store", "item", stream=True)
    dynamodb.ensure_table(config.ORDERS_TABLE, "order_id")
    print("DynamoDB tables ready")

    topic_arn = sns.ensure_topic(config.ALERTS_TOPIC)
    sns.ensure_email_subscription(topic_arn, config.ALERT_EMAIL)

    lambdas.ensure_function(
        config.MANAGE_INVENTORY_FUNCTION,
        [config.PART1_BACKEND / "manage_inventory_api.py", config.SHARED_DIR / "catalog.py"],
        {
            "INVENTORY_TABLE": config.INVENTORY_TABLE,
            "ORDERS_TABLE": config.ORDERS_TABLE,
            "TOPIC_ARN": topic_arn,
        },
    )
    print("Lambda functions ready")


if __name__ == "__main__":
    main()
