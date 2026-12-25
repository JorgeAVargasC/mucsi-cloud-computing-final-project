import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import apigateway, dynamodb, lambdas, sns


def main() -> None:
    inventory = dynamodb.ensure_table(config.INVENTORY_TABLE, "store", "item", stream=True)
    dynamodb.ensure_table(config.ORDERS_TABLE, "order_id")
    print("DynamoDB tables ready")

    topic_arn = sns.ensure_topic(config.ALERTS_TOPIC)
    sns.ensure_email_subscription(topic_arn, config.ALERT_EMAIL)

    api_function_arn = lambdas.ensure_function(
        config.MANAGE_INVENTORY_FUNCTION,
        [config.PART1_BACKEND / "manage_inventory_api.py", config.SHARED_DIR / "catalog.py"],
        {
            "INVENTORY_TABLE": config.INVENTORY_TABLE,
            "ORDERS_TABLE": config.ORDERS_TABLE,
            "TOPIC_ARN": topic_arn,
        },
    )
    lambdas.ensure_function(
        config.NOTIFY_LOW_STOCK_FUNCTION,
        [config.PART1_BACKEND / "notify_low_stock.py"],
        {"TOPIC_ARN": topic_arn, "LOW_STOCK_THRESHOLD": str(config.LOW_STOCK_THRESHOLD)},
    )
    lambdas.ensure_stream_trigger(config.NOTIFY_LOW_STOCK_FUNCTION, inventory["LatestStreamArn"])
    print("Lambda functions ready")

    api = apigateway.ensure_api(config.API_NAME)
    apigateway.connect_lambda(api["ApiId"], api_function_arn, config.CATALOG_ROUTES + config.ORDER_ROUTES)
    print(f"API: {api['ApiEndpoint']}")


if __name__ == "__main__":
    main()
