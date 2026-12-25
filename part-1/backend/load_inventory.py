import csv
import os
from urllib.parse import unquote_plus

import boto3

import catalog

s3 = boto3.client("s3")
inventory = boto3.resource("dynamodb").Table(os.environ["INVENTORY_TABLE"])


def lambda_handler(event, context):
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        # S3 envía el nombre codificado: "my file.csv" llega como "my+file.csv".
        key = unquote_plus(record["s3"]["object"]["key"])
        content = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8-sig")
        products = [to_product(row) for row in csv.DictReader(content.splitlines())]
        with inventory.batch_writer(overwrite_by_pkeys=["store", "item"]) as batch:
            for product in products:
                batch.put_item(Item=product)
        print(f"{len(products)} products loaded from {key}")


def to_product(row: dict) -> dict:
    return {
        "store": row["Store"],
        "item": row["Item"],
        "count": int(row["Count"]),
        "price": catalog.price_for(row["Item"]),
    }
