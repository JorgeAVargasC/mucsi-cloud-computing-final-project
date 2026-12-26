import config
from infra import lambdas

client = config.session.client("apigatewayv2")


def find_api(name: str) -> dict | None:
    apis = client.get_apis(MaxResults="100")["Items"]
    return next((api for api in apis if api["Name"] == name), None)


def ensure_api(name: str) -> dict:
    cors = {
        "AllowOrigins": [config.WEB_URL],
        "AllowMethods": ["GET", "POST", "PATCH", "DELETE"],
        "AllowHeaders": ["content-type"],
    }
    api = find_api(name)
    if api:
        client.update_api(ApiId=api["ApiId"], CorsConfiguration=cors)
        return api
    api = client.create_api(Name=name, ProtocolType="HTTP", CorsConfiguration=cors, Tags=config.TAGS)
    client.create_stage(ApiId=api["ApiId"], StageName="$default", AutoDeploy=True)
    return api


def connect_lambda(api_id: str, function_arn: str, routes: list[str]) -> None:
    integrations = client.get_integrations(ApiId=api_id, MaxResults="100")["Items"]
    integration = next((i for i in integrations if i.get("IntegrationUri") == function_arn), None)
    if integration is None:
        integration = client.create_integration(
            ApiId=api_id,
            IntegrationType="AWS_PROXY",
            IntegrationUri=function_arn,
            PayloadFormatVersion="2.0",
        )
    ensure_routes(api_id, integration["IntegrationId"], routes)
    lambdas.allow_invoke(
        function_arn,
        statement_id=f"api-{api_id}",
        principal="apigateway.amazonaws.com",
        source_arn=f"arn:aws:execute-api:{config.REGION}:{config.ACCOUNT_ID}:{api_id}/*/*",
    )


def connect_http(api_id: str, url: str, headers: dict, routes: list[str]) -> None:
    settings = {
        "IntegrationType": "HTTP_PROXY",
        "IntegrationMethod": "ANY",
        "IntegrationUri": url,
        "PayloadFormatVersion": "1.0",
        # Sin overwrite:path, todas las rutas llegarían a "/".
        "RequestParameters": {
            "overwrite:path": "$request.path",
            **{f"overwrite:header.{name}": value for name, value in headers.items()},
        },
    }
    integrations = client.get_integrations(ApiId=api_id, MaxResults="100")["Items"]
    integration = next((i for i in integrations if i["IntegrationType"] == "HTTP_PROXY"), None)
    if integration:
        client.update_integration(ApiId=api_id, IntegrationId=integration["IntegrationId"], **settings)
    else:
        integration = client.create_integration(ApiId=api_id, **settings)
    ensure_routes(api_id, integration["IntegrationId"], routes)


def ensure_routes(api_id: str, integration_id: str, routes: list[str]) -> None:
    existing = {route["RouteKey"] for route in client.get_routes(ApiId=api_id, MaxResults="100")["Items"]}
    for route in routes:
        if route not in existing:
            client.create_route(ApiId=api_id, RouteKey=route, Target=f"integrations/{integration_id}")


def delete_api(name: str) -> None:
    client.delete_api(ApiId=find_api(name)["ApiId"])
