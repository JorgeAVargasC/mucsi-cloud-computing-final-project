import config

client = config.session.client("dynamodb")


def ensure_table(name: str, partition_key: str, sort_key: str | None = None, stream: bool = False) -> dict:
    keys = [(partition_key, "HASH")]
    if sort_key:
        keys.append((sort_key, "RANGE"))
    options = {}
    if stream:
        options["StreamSpecification"] = {"StreamEnabled": True, "StreamViewType": "NEW_IMAGE"}
    try:
        client.create_table(
            TableName=name,
            KeySchema=[{"AttributeName": key, "KeyType": kind} for key, kind in keys],
            AttributeDefinitions=[{"AttributeName": key, "AttributeType": "S"} for key, _ in keys],
            BillingMode="PAY_PER_REQUEST",
            Tags=[{"Key": key, "Value": value} for key, value in config.TAGS.items()],
            **options,
        )
    except client.exceptions.ResourceInUseException:
        pass
    client.get_waiter("table_exists").wait(TableName=name, WaiterConfig={"Delay": 3, "MaxAttempts": 40})
    return client.describe_table(TableName=name)["Table"]


def is_empty(name: str) -> bool:
    return client.scan(TableName=name, Limit=1)["Count"] == 0


def table_exists(name: str) -> bool:
    try:
        client.describe_table(TableName=name)
    except client.exceptions.ResourceNotFoundException:
        return False
    return True


def delete_table(name: str) -> None:
    client.delete_table(TableName=name)
    client.get_waiter("table_not_exists").wait(TableName=name, WaiterConfig={"Delay": 3, "MaxAttempts": 40})
