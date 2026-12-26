import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import apigateway, ec2, s3

RESOURCES = [
    ("API", config.HYBRID_API_NAME, apigateway.find_api, apigateway.delete_api),
    ("Instance", config.CATALOG_INSTANCE, ec2.find_instance, ec2.delete_instance),
    ("Security group", config.CATALOG_SECURITY_GROUP, ec2.find_security_group, ec2.delete_security_group),
]


def main() -> None:
    delete = sys.argv[1:] == ["delete"]
    if delete:
        restore_web()
    for kind, name, exists, remove in RESOURCES:
        if not exists(name):
            print(f"{kind} {name}: not found")
        elif delete:
            remove(name)
            print(f"{kind} {name}: deleted")
        else:
            print(f"{kind} {name}: found")
    if not delete:
        print("Nothing was deleted. To delete: python part-2/cleanup.py delete")


def restore_web() -> None:
    api = apigateway.find_api(config.API_NAME)
    if api and s3.bucket_exists(config.WEB_BUCKET):
        s3.publish_web(config.WEB_BUCKET, api["ApiEndpoint"])
        print(f"Web now uses {api['ApiEndpoint']}")


if __name__ == "__main__":
    main()
