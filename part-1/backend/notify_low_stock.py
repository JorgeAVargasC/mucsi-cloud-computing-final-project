import os

import boto3

sns = boto3.client("sns")
THRESHOLD = int(os.environ["LOW_STOCK_THRESHOLD"])


def lambda_handler(event, context):
    lines = []
    for record in event["Records"]:
        if record["eventName"] == "REMOVE":
            continue
        # El stream entrega los valores con su tipo: {"count": {"N": "3"}}.
        product = record["dynamodb"]["NewImage"]
        count = int(product["count"]["N"])
        if count < THRESHOLD:
            lines.append(f"{product['store']['S']} / {product['item']['S']}: {count} left")
    if lines:
        sns.publish(
            TopicArn=os.environ["TOPIC_ARN"],
            Subject="Low stock",
            Message=f"Products below {THRESHOLD} units:\n" + "\n".join(lines),
        )
