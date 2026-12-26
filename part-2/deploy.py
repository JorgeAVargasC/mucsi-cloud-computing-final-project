import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from infra import apigateway, dynamodb, ec2, lambdas, s3


def main() -> None:
    if not dynamodb.table_exists(config.INVENTORY_TABLE):
        raise SystemExit("Inventory table not found: run part-1/deploy.py first")

    group_id = ec2.ensure_security_group(config.CATALOG_SECURITY_GROUP, config.CATALOG_PORT)
    script = ec2.docker_script(
        config.PART2_BACKEND / "Dockerfile",
        [
            config.PART2_BACKEND / "requirements.txt",
            config.PART2_BACKEND / "main.py",
            config.SHARED_DIR / "catalog.py",
        ],
        config.CATALOG_PORT,
        {
            "AWS_DEFAULT_REGION": config.REGION,
            "INVENTORY_TABLE": config.INVENTORY_TABLE,
            "ORIGIN_SECRET": config.ORIGIN_SECRET,
        },
    )
    dns = ec2.ensure_instance(config.CATALOG_INSTANCE, group_id, script)
    catalog_url = f"http://{dns}:{config.CATALOG_PORT}"
    print(f"EC2: {catalog_url}")
    print("Waiting for the catalog service...")
    ec2.wait_until_healthy(catalog_url)
    print("Catalog service ready")

    api = apigateway.ensure_api(config.HYBRID_API_NAME)
    apigateway.connect_http(
        api["ApiId"], catalog_url, {"x-origin-secret": config.ORIGIN_SECRET}, config.CATALOG_ROUTES
    )
    apigateway.connect_lambda(
        api["ApiId"], lambdas.function_arn(config.MANAGE_INVENTORY_FUNCTION), config.ORDER_ROUTES
    )
    print(f"API: {api['ApiEndpoint']}")

    s3.publish_web(config.WEB_BUCKET, api["ApiEndpoint"])
    print(f"Web: {config.WEB_URL}")


if __name__ == "__main__":
    main()
