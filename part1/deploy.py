import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import apigateway, dynamodb, lambdas, s3, sns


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
    load_function_arn = lambdas.ensure_function(
        config.LOAD_INVENTORY_FUNCTION,
        [config.PART1_BACKEND / "load_inventory.py", config.SHARED_DIR / "catalog.py"],
        {"INVENTORY_TABLE": config.INVENTORY_TABLE},
    )
    print("Lambda functions ready")

    s3.ensure_bucket(config.UPLOADS_BUCKET)
    lambdas.allow_invoke(
        load_function_arn,
        statement_id="s3-uploads",
        principal="s3.amazonaws.com",
        source_arn=f"arn:aws:s3:::{config.UPLOADS_BUCKET}",
    )
    s3.ensure_upload_trigger(config.UPLOADS_BUCKET, load_function_arn)
    if dynamodb.is_empty(config.INVENTORY_TABLE):
        s3.upload_file(config.UPLOADS_BUCKET, config.DATA_CSV)
        print("Inventory CSV uploaded")

    api = apigateway.ensure_api(config.API_NAME)
    apigateway.connect_lambda(api["ApiId"], api_function_arn, config.CATALOG_ROUTES + config.ORDER_ROUTES)
    print(f"API: {api['ApiEndpoint']}")

    s3.ensure_website(config.WEB_BUCKET)
    s3.publish_web(config.WEB_BUCKET, api["ApiEndpoint"])
    print(f"Web: {config.WEB_URL}")


if __name__ == "__main__":
    main()
