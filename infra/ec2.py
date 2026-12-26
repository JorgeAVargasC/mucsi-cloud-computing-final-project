import base64
import io
import shlex
import tarfile
import time
from pathlib import Path
from urllib.request import Request, urlopen

import config

client = config.session.client("ec2")
AMI_PARAMETER = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"


def find_security_group(name: str) -> str | None:
    groups = client.describe_security_groups(Filters=[{"Name": "group-name", "Values": [name]}])
    return next((group["GroupId"] for group in groups["SecurityGroups"]), None)


def ensure_security_group(name: str, port: int) -> str:
    group_id = find_security_group(name)
    if group_id:
        return group_id
    group_id = client.create_security_group(
        GroupName=name,
        Description="Catalog service",
        TagSpecifications=[{"ResourceType": "security-group", "Tags": tags(name)}],
    )["GroupId"]
    # API Gateway no tiene IPs fijas: el puerto queda público y el servicio exige una cabecera secreta.
    client.authorize_security_group_ingress(
        GroupId=group_id, IpProtocol="tcp", FromPort=port, ToPort=port, CidrIp="0.0.0.0/0"
    )
    return group_id


def find_instance(name: str) -> dict | None:
    reservations = client.describe_instances(
        Filters=[
            {"Name": "tag:Name", "Values": [name]},
            {"Name": "instance-state-name", "Values": ["pending", "running", "stopping", "stopped"]},
        ]
    )["Reservations"]
    return reservations[0]["Instances"][0] if reservations else None


def ensure_instance(name: str, group_id: str, script: str) -> str:
    instance = find_instance(name)
    if instance is None:
        instance = create_instance(name, group_id, script)
    instance_id = instance["InstanceId"]
    if instance["State"]["Name"] in ("stopping", "stopped"):
        client.get_waiter("instance_stopped").wait(InstanceIds=[instance_id])
        client.start_instances(InstanceIds=[instance_id])
    client.get_waiter("instance_running").wait(InstanceIds=[instance_id])
    return find_instance(name)["PublicDnsName"]


def create_instance(name: str, group_id: str, script: str) -> dict:
    ami = config.session.client("ssm").get_parameter(Name=AMI_PARAMETER)["Parameter"]["Value"]
    return client.run_instances(
        ImageId=ami,
        InstanceType=config.INSTANCE_TYPE,
        MinCount=1,
        MaxCount=1,
        SecurityGroupIds=[group_id],
        IamInstanceProfile={"Name": config.INSTANCE_PROFILE},
        UserData=script,
        # Docker añade un salto de red: con el límite por defecto, el contenedor no recibe las credenciales del rol.
        MetadataOptions={"HttpTokens": "required", "HttpPutResponseHopLimit": 2},
        TagSpecifications=[{"ResourceType": "instance", "Tags": tags(name)}],
    )["Instances"][0]


# La instancia ejecuta este script una sola vez, en el primer arranque.
def docker_script(dockerfile: Path, files: list[Path], port: int, env: dict) -> str:
    archive = base64.b64encode(build_tar([dockerfile, *files])).decode()
    variables = " ".join(f"-e {name}={shlex.quote(value)}" for name, value in env.items())
    return f"""#!/bin/bash
set -eu
dnf install -y docker
systemctl enable --now docker
mkdir -p /opt/service
cd /opt/service
echo '{archive}' | base64 -d | tar -xz
docker build -t service -f {relative(dockerfile)} .
docker run -d --name service --restart unless-stopped -p {port}:{port} {variables} service
"""


def build_tar(files: list[Path]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for file in files:
            archive.add(file, relative(file))
    return buffer.getvalue()


def relative(file: Path) -> str:
    return file.relative_to(config.ROOT).as_posix()


def wait_until_healthy(url: str) -> None:
    request = Request(f"{url}/health", headers={"x-origin-secret": config.ORIGIN_SECRET})
    for _ in range(90):
        try:
            urlopen(request, timeout=5).close()
            return
        except OSError:
            time.sleep(5)
    raise SystemExit(f"{url} is not responding")


def delete_instance(name: str) -> None:
    instance_id = find_instance(name)["InstanceId"]
    client.terminate_instances(InstanceIds=[instance_id])
    # El grupo de seguridad no se puede borrar mientras la instancia lo use.
    client.get_waiter("instance_terminated").wait(InstanceIds=[instance_id])


def delete_security_group(name: str) -> None:
    client.delete_security_group(GroupId=find_security_group(name))


def tags(name: str) -> list[dict]:
    return [{"Key": key, "Value": value} for key, value in {**config.TAGS, "Name": name}.items()]
