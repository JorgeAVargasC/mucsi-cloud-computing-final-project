import io
import zipfile
from pathlib import Path

import config

client = config.session.client("lambda")


def build_zip(files: list[Path]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in files:
            archive.write(file, file.name)
    return buffer.getvalue()


# El primer archivo de la lista contiene el handler.
def ensure_function(name: str, files: list[Path], env: dict) -> str:
    code = build_zip(files)
    settings = {
        "FunctionName": name,
        "Runtime": "python3.13",
        "Handler": f"{files[0].stem}.lambda_handler",
        "Role": config.LAB_ROLE_ARN,
        "Timeout": 15,
        "MemorySize": 256,
        "Environment": {"Variables": env},
    }
    if function_exists(name):
        client.update_function_code(FunctionName=name, ZipFile=code)
        client.get_waiter("function_updated_v2").wait(FunctionName=name)
        client.update_function_configuration(**settings)
        client.get_waiter("function_updated_v2").wait(FunctionName=name)
    else:
        client.create_function(**settings, Code={"ZipFile": code}, Tags=config.TAGS)
        client.get_waiter("function_active_v2").wait(FunctionName=name)
    return client.get_function(FunctionName=name)["Configuration"]["FunctionArn"]


def allow_invoke(function: str, statement_id: str, principal: str, source_arn: str) -> None:
    try:
        client.add_permission(
            FunctionName=function,
            StatementId=statement_id,
            Action="lambda:InvokeFunction",
            Principal=principal,
            SourceArn=source_arn,
        )
    except client.exceptions.ResourceConflictException:
        pass


def ensure_stream_trigger(function: str, stream_arn: str) -> None:
    current = client.list_event_source_mappings(FunctionName=function, EventSourceArn=stream_arn)
    if not current["EventSourceMappings"]:
        client.create_event_source_mapping(
            FunctionName=function,
            EventSourceArn=stream_arn,
            StartingPosition="TRIM_HORIZON",
            MaximumRetryAttempts=3,
        )


def function_arn(name: str) -> str:
    return f"arn:aws:lambda:{config.REGION}:{config.ACCOUNT_ID}:function:{name}"


def function_exists(name: str) -> bool:
    try:
        client.get_function(FunctionName=name)
    except client.exceptions.ResourceNotFoundException:
        return False
    return True


# Borrar la función no borra sus disparadores de DynamoDB Streams.
def delete_function(name: str) -> None:
    for trigger in client.list_event_source_mappings(FunctionName=name)["EventSourceMappings"]:
        client.delete_event_source_mapping(UUID=trigger["UUID"])
    client.delete_function(FunctionName=name)
