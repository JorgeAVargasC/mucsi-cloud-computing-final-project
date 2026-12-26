# Inventario multitienda en AWS

**[Jorge Andrés Vargas Cordoba](https://github.com/JorgeAVargasC)** · Cloud Computing · MUCSI, Universidad de Deusto

Catálogo de productos y gestión de pedidos para varias tiendas, desplegado en AWS con dos arquitecturas:

| Parte | Arquitectura |
|---|---|
| I | API Gateway → Lambda → DynamoDB |
| II | API Gateway → FastAPI en Docker sobre EC2 (catálogo) y Lambda (pedidos) |

## Estructura

| Ruta | Contenido |
|---|---|
| `part-1/` | Lambdas, `deploy.py` y `cleanup.py` de la Parte I |
| `part-2/` | Servicio FastAPI, `Dockerfile`, `deploy.py` y `cleanup.py` de la Parte II |
| `infra/` | Funciones que crean y borran los recursos de AWS |
| `shared/` | Lógica del catálogo común a las dos partes |
| `frontend/` | Web |
| `data/` | Inventario inicial y CSV de ejemplo para la carga manual |
| `tests/` | Pruebas locales y comprobaciones HTTP de la API desplegada |
| `docs/screenshots/` | Capturas de cada parte |
| `config.py` | Lee `.env` y define los nombres de los recursos |

## Instalar

Requisitos: Python 3.13 o superior y AWS Academy Learner Lab iniciado en `us-east-1`. Docker no hace falta en local: se instala en la EC2 durante el despliegue.

```bash
python -m venv .venv
source .venv/Scripts/activate      # Linux y macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Configurar

```bash
cp .env.example .env
```

| Variable | Valor |
|---|---|
| `ALERT_EMAIL` | Correo que recibe los avisos |
| `ORIGIN_SECRET` | Clave aleatoria: `python -c "import secrets; print(secrets.token_hex(16))"` |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | Learner Lab → *AWS Details* → *AWS CLI* → *Show* |

El resto de variables ya trae un valor válido. `.env` no se sube al repositorio.

## Desplegar

**Parte I**

```bash
python part-1/deploy.py
```

La primera vez, SNS envía un correo de confirmación. Hasta pulsar su enlace no llega ningún aviso.

**Parte II** (necesita la Parte I desplegada)

```bash
python part-2/deploy.py
```

Tarda unos minutos, mientras la EC2 instala Docker y arranca el servicio.

Al terminar, cada script muestra la URL de su API y la de la web. La web es la misma en las dos partes y usa la API del último despliegue.

Los scripts se pueden ejecutar varias veces: reutilizan los recursos que ya existen y conservan los datos.

## Probar

| Comando | Qué comprueba |
|---|---|
| `pytest` | Lógica de las Lambdas y del servicio FastAPI, sin usar AWS |
| `python tests/check_api.py` | API de la Parte I desplegada |
| `python tests/check_api.py part-2` | API de la Parte II desplegada |

**Carga manual de inventario:** subir `data/manual-upload.csv` al bucket `jv-inventory-uploads-<id-de-cuenta>` desde la consola de S3. El stock de `madrid / monitor` pasa a 4 unidades y llega un aviso de stock bajo.

## Limpiar

Sin argumentos solo se listan los recursos. Con `delete` se borran, junto con sus datos. La Parte II se borra primero.

```bash
python part-2/cleanup.py
python part-2/cleanup.py delete
python part-1/cleanup.py
python part-1/cleanup.py delete
```

Al borrar la Parte II, la web vuelve a usar la API de la Parte I. Los registros de CloudWatch no se borran.

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `ExpiredToken` o `InvalidClientTokenId` | Las credenciales cambian en cada sesión del lab: copiar las nuevas en `.env` |
| La API de la Parte II no responde tras reiniciar el lab | La EC2 cambia de dirección: ejecutar `python part-2/deploy.py` |
| Un cambio en `part-2/backend/` no se aplica | La EC2 se configura al crearse: ejecutar `python part-2/cleanup.py delete` y desplegar de nuevo |
| No llegan correos | Confirmar la suscripción de SNS y revisar la carpeta de spam |
