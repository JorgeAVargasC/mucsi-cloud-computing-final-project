# Inventario multitienda en AWS

**[Jorge Andrés Vargas Cordoba](https://github.com/JorgeAVargasC)** · Cloud Computing · MUCSI, Universidad de Deusto

Catálogo de productos y gestión de pedidos para varias tiendas, desplegado en AWS con dos arquitecturas:

| Parte | Arquitectura |
|---|---|
| I | API Gateway → Lambda → DynamoDB |
| II | API Gateway → FastAPI en Docker sobre EC2 (catálogo) y Lambda (pedidos) |

## Arquitectura

### Parte I: serverless

```mermaid
flowchart LR
    user([Navegador]) -->|HTTP| web[S3<br/>web estática]
    user -->|HTTPS| api[API Gateway<br/>9 rutas]
    api --> manage[Lambda<br/>manage-inventory-api]
    manage --> inventory[(DynamoDB<br/>inventory)]
    manage --> orders[(DynamoDB<br/>orders)]
    manage -->|pedido nuevo| topic{{SNS<br/>alerts}}
    csv([Archivo CSV]) --> uploads[S3<br/>uploads]
    uploads -->|evento| load[Lambda<br/>load-inventory]
    load --> inventory
    inventory -->|stream| notify[Lambda<br/>notify-low-stock]
    notify -->|stock bajo| topic
    topic --> email([Correo])
```

| Lambda | Se ejecuta cuando | Qué hace |
|---|---|---|
| `manage-inventory-api` | Llega una petición a la API | Atiende las 9 rutas y avisa de cada pedido |
| `load-inventory` | Se sube un CSV al bucket `uploads` | Guarda los productos en la tabla `inventory` |
| `notify-low-stock` | Cambia un producto en `inventory` | Avisa si quedan menos de 10 unidades (`LOW_STOCK_THRESHOLD`) |

### Parte II: híbrida

```mermaid
flowchart LR
    user([Navegador]) -->|HTTP| web[S3<br/>web estática]
    user -->|HTTPS| api[API Gateway<br/>9 rutas]
    api -->|catálogo: HTTP +<br/>cabecera secreta| service
    subgraph ec2[EC2]
        service[Docker<br/>FastAPI + Uvicorn]
    end
    api -->|pedidos| manage[Lambda<br/>manage-inventory-api]
    service --> inventory[(DynamoDB<br/>inventory)]
    manage --> inventory
    manage --> orders[(DynamoDB<br/>orders)]
    manage -->|pedido nuevo| topic{{SNS<br/>alerts}}
    inventory -->|stream| notify[Lambda<br/>notify-low-stock]
    notify -->|stock bajo| topic
    topic --> email([Correo])
```

- El catálogo (`/health`, `/stores` y `/products`) pasa a la EC2. Los pedidos (`/orders`) siguen en la Lambda.
- Las tablas, los avisos, la web y la carga de CSV son los de la Parte I.
- El stock bajo se detecta igual en las dos partes, porque el aviso parte de la tabla y no de quien la modifica.

## Modelo de datos

**Tabla `inventory`**

| Campo | Tipo | Clave |
|---|---|---|
| `store` | texto | partición |
| `item` | texto | ordenación |
| `count` | número entero | |
| `price` | número | |

**Tabla `orders`**

| Campo | Tipo | Clave |
|---|---|---|
| `order_id` | texto (UUID) | partición |
| `store` | texto | |
| `item` | texto | |
| `quantity` | número entero | |
| `total` | número | |
| `created_at` | texto (fecha ISO 8601, UTC) | |

- La clave `store` + `item` identifica cada producto de cada tienda y permite leer una tienda sin recorrer toda la tabla.
- El total se calcula con el precio del momento del pedido, por lo que no cambia si el precio cambia después.

## API

Las rutas y las respuestas son iguales en las dos partes.

| Ruta | Cuerpo | Éxito | Errores |
|---|---|---|---|
| `GET /health` | | 200 | |
| `GET /stores` | | 200 | |
| `GET /products` | | 200 | |
| `GET /products?store=madrid` | | 200 | |
| `GET /products/{store}/{item}` | | 200 | 404 |
| `POST /products` | `store`, `item`, `count`, `price` | 201 | 400, 409 |
| `PATCH /products/{store}/{item}` | `count`, `price` o los dos | 200 | 400, 404 |
| `DELETE /products/{store}/{item}` | | 200 | 404 |
| `GET /orders` | | 200 | |
| `POST /orders` | `store`, `item`, `quantity` | 201 | 400, 404, 409 |

| Error | Significado |
|---|---|
| 400 | Faltan datos o no son válidos |
| 404 | El producto no existe |
| 409 | El producto ya existe o no hay stock suficiente |

Todos estos errores tienen el mismo formato: `{"error": "product not found"}`.

**Ejemplo:** crear un pedido.

```bash
curl -X POST <url-de-la-api>/orders \
  -H "Content-Type: application/json" \
  -d '{"store": "madrid", "item": "laptop", "quantity": 2}'
```

```json
{
  "store": "madrid",
  "item": "laptop",
  "quantity": 2,
  "order_id": "089c8c21-4a83-4464-a0d2-b1505eb8b228",
  "total": 1800,
  "created_at": "2026-12-26T13:56:05+00:00"
}
```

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
