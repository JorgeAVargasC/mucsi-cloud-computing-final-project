from pathlib import Path

import config

client = config.session.client("s3")


# En us-east-1, crear un bucket propio que ya existe no da error.
def ensure_bucket(name: str) -> None:
    client.create_bucket(Bucket=name)
    tags = [{"Key": key, "Value": value} for key, value in config.TAGS.items()]
    client.put_bucket_tagging(Bucket=name, Tagging={"TagSet": tags})


def ensure_upload_trigger(bucket: str, function_arn: str) -> None:
    client.put_bucket_notification_configuration(
        Bucket=bucket,
        NotificationConfiguration={
            "LambdaFunctionConfigurations": [
                {
                    "LambdaFunctionArn": function_arn,
                    "Events": ["s3:ObjectCreated:*"],
                    "Filter": {"Key": {"FilterRules": [{"Name": "suffix", "Value": ".csv"}]}},
                }
            ]
        },
    )


def upload_file(bucket: str, file: Path) -> None:
    client.upload_file(str(file), bucket, file.name)
