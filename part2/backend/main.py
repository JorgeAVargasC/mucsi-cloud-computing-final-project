import os

import boto3
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import catalog

inventory = boto3.resource("dynamodb").Table(os.environ["INVENTORY_TABLE"])
ORIGIN_SECRET = os.environ["ORIGIN_SECRET"]


# El puerto es público: la cabecera secreta solo la conoce API Gateway.
def check_origin(x_origin_secret: str = Header("")):
    if x_origin_secret != ORIGIN_SECRET:
        raise HTTPException(403, "forbidden")


app = FastAPI(dependencies=[Depends(check_origin)], openapi_url=None)


@app.exception_handler(RequestValidationError)
def invalid_body(request, error):
    return JSONResponse({"error": "body must be a JSON object"}, 400)


@app.exception_handler(catalog.Invalid)
def invalid(request, error):
    return JSONResponse({"error": str(error)}, 400)


@app.exception_handler(catalog.NotFound)
def not_found(request, error):
    return JSONResponse({"error": str(error)}, 404)


@app.exception_handler(catalog.Conflict)
def conflict(request, error):
    return JSONResponse({"error": str(error)}, 409)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/stores")
def list_stores():
    return catalog.list_stores(inventory)


@app.get("/products")
def list_products(store: str | None = None):
    return catalog.list_products(inventory, store)


@app.get("/products/{store}/{item}")
def get_product(store: str, item: str):
    return catalog.get_product(inventory, store, item)


@app.post("/products", status_code=201)
def create_product(body: dict):
    return catalog.create_product(inventory, body)


@app.patch("/products/{store}/{item}")
def update_product(store: str, item: str, body: dict):
    return catalog.update_product(inventory, store, item, body)


@app.delete("/products/{store}/{item}")
def delete_product(store: str, item: str):
    return catalog.delete_product(inventory, store, item)
