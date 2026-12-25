import config

client = config.session.client("sns")


def ensure_topic(name: str) -> str:
    tags = [{"Key": key, "Value": value} for key, value in config.TAGS.items()]
    return client.create_topic(Name=name, Tags=tags)["TopicArn"]


def ensure_email_subscription(topic_arn: str, email: str) -> None:
    subscriptions = client.list_subscriptions_by_topic(TopicArn=topic_arn)["Subscriptions"]
    current = next((sub for sub in subscriptions if sub["Endpoint"] == email), None)
    if current is None:
        client.subscribe(TopicArn=topic_arn, Protocol="email", Endpoint=email)
    if current is None or current["SubscriptionArn"] == "PendingConfirmation":
        print("SNS subscription pending: confirm it from your inbox")
    else:
        print("SNS subscription confirmed")


def topic_arn(name: str) -> str:
    return f"arn:aws:sns:{config.REGION}:{config.ACCOUNT_ID}:{name}"


def topic_exists(name: str) -> bool:
    try:
        client.get_topic_attributes(TopicArn=topic_arn(name))
    except client.exceptions.NotFoundException:
        return False
    return True


def delete_topic(name: str) -> None:
    client.delete_topic(TopicArn=topic_arn(name))
