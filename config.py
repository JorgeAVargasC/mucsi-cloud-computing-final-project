import os
from pathlib import Path

import boto3
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", override=True)


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"Missing {name} in .env")
    return value


REGION = required("AWS_REGION")
PREFIX = required("PROJECT_PREFIX")
ALERT_EMAIL = required("ALERT_EMAIL")
LOW_STOCK_THRESHOLD = int(required("LOW_STOCK_THRESHOLD"))
LAB_ROLE_NAME = required("LAB_ROLE_NAME")
INSTANCE_PROFILE = required("INSTANCE_PROFILE")
INSTANCE_TYPE = required("INSTANCE_TYPE")
ORIGIN_SECRET = required("ORIGIN_SECRET")

session = boto3.Session(
    aws_access_key_id=required("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=required("AWS_SECRET_ACCESS_KEY"),
    aws_session_token=required("AWS_SESSION_TOKEN"),
    region_name=REGION,
)
ACCOUNT_ID = session.client("sts").get_caller_identity()["Account"]
LAB_ROLE_ARN = f"arn:aws:iam::{ACCOUNT_ID}:role/{LAB_ROLE_NAME}"

INVENTORY_TABLE = f"{PREFIX}-inventory"
ORDERS_TABLE = f"{PREFIX}-orders"
ALERTS_TOPIC = f"{PREFIX}-alerts"

LOAD_INVENTORY_FUNCTION = f"{PREFIX}-load-inventory"
MANAGE_INVENTORY_FUNCTION = f"{PREFIX}-manage-inventory-api"
NOTIFY_LOW_STOCK_FUNCTION = f"{PREFIX}-notify-low-stock"

API_NAME = f"{PREFIX}-api"
HYBRID_API_NAME = f"{PREFIX}-api-hybrid"

CATALOG_INSTANCE = f"{PREFIX}-catalog"
CATALOG_SECURITY_GROUP = f"{PREFIX}-catalog"
CATALOG_PORT = 8000

CATALOG_ROUTES = [
    "GET /health",
    "GET /stores",
    "GET /products",
    "POST /products",
    "GET /products/{store}/{item}",
    "PATCH /products/{store}/{item}",
    "DELETE /products/{store}/{item}",
]
ORDER_ROUTES = ["GET /orders", "POST /orders"]

# Los nombres de bucket son únicos en todo AWS: el ID de cuenta evita colisiones.
UPLOADS_BUCKET = f"{PREFIX}-uploads-{ACCOUNT_ID}"
WEB_BUCKET = f"{PREFIX}-web-{ACCOUNT_ID}"
WEB_URL = f"http://{WEB_BUCKET}.s3-website-{REGION}.amazonaws.com"

DATA_CSV = ROOT / "data" / "inventory.csv"
FRONTEND_DIR = ROOT / "frontend"
SHARED_DIR = ROOT / "shared"
PART1_BACKEND = ROOT / "part-1" / "backend"
PART2_BACKEND = ROOT / "part-2" / "backend"

TAGS = {"project": PREFIX}
