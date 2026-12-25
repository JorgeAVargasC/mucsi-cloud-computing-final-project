import json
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


def ensure_website(bucket: str) -> None:
    ensure_bucket(bucket)
    # AWS bloquea el acceso público por defecto y rechaza la política si no se quita antes.
    client.delete_public_access_block(Bucket=bucket)
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": "*",
                "Action": "s3:GetObject",
                "Resource": f"arn:aws:s3:::{bucket}/*",
            }
        ],
    }
    client.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
    client.put_bucket_website(
        Bucket=bucket,
        WebsiteConfiguration={"IndexDocument": {"Suffix": "index.html"}},
    )


def publish_web(bucket: str, api_url: str) -> None:
    index = (config.FRONTEND_DIR / "index.html").read_bytes()
    app_config = json.dumps({"API_BASE_URL": api_url})
    put_web_file(bucket, "index.html", index, "text/html; charset=utf-8")
    put_web_file(
        bucket,
        "config.js",
        f"window.APP_CONFIG = {app_config};\n".encode(),
        "text/javascript; charset=utf-8",
    )


def put_web_file(bucket: str, name: str, content: bytes, content_type: str) -> None:
    client.put_object(
        Bucket=bucket,
        Key=name,
        Body=content,
        ContentType=content_type,
        CacheControl="no-cache",
    )


def bucket_exists(name: str) -> bool:
    return name in [bucket["Name"] for bucket in client.list_buckets()["Buckets"]]


# S3 solo permite borrar buckets vacíos.
def delete_bucket(name: str) -> None:
    config.session.resource("s3").Bucket(name).objects.all().delete()
    client.delete_bucket(Bucket=name)
