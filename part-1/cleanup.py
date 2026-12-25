import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import apigateway, dynamodb, lambdas, s3, sns

RESOURCES = [
    ("API", config.API_NAME, apigateway.find_api, apigateway.delete_api),
    ("Lambda", config.LOAD_INVENTORY_FUNCTION, lambdas.function_exists, lambdas.delete_function),
    ("Lambda", config.MANAGE_INVENTORY_FUNCTION, lambdas.function_exists, lambdas.delete_function),
    ("Lambda", config.NOTIFY_LOW_STOCK_FUNCTION, lambdas.function_exists, lambdas.delete_function),
    ("Bucket", config.UPLOADS_BUCKET, s3.bucket_exists, s3.delete_bucket),
    ("Bucket", config.WEB_BUCKET, s3.bucket_exists, s3.delete_bucket),
    ("Topic", config.ALERTS_TOPIC, sns.topic_exists, sns.delete_topic),
    ("Table", config.INVENTORY_TABLE, dynamodb.table_exists, dynamodb.delete_table),
    ("Table", config.ORDERS_TABLE, dynamodb.table_exists, dynamodb.delete_table),
]


def main() -> None:
    delete = sys.argv[1:] == ["delete"]
    for kind, name, exists, remove in RESOURCES:
        if not exists(name):
            print(f"{kind} {name}: not found")
        elif delete:
            remove(name)
            print(f"{kind} {name}: deleted")
        else:
            print(f"{kind} {name}: found")
    if not delete:
        print("Nothing was deleted. To delete: python part-1/cleanup.py delete")


if __name__ == "__main__":
    main()
