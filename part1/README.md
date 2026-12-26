# Parte I: Lambda

Catálogo, pedidos y avisos con API Gateway, tres funciones Lambda, DynamoDB, S3 y SNS. La arquitectura y las decisiones están en el [README principal](../README.md).

## Contenido

| Archivo | Qué hace |
|---|---|
| `backend/load_inventory.py` | Lambda A: guarda en DynamoDB los productos de cada CSV que se sube a S3 |
| `backend/manage_inventory_api.py` | Lambda B: atiende las 9 rutas de la API y avisa de cada pedido |
| `backend/notify_low_stock.py` | Lambda C: avisa por correo cuando un producto baja de 10 unidades |
| `deploy.py` | Crea o actualiza todos los recursos |
| `cleanup.py` | Lista los recursos o los borra |

Las Lambdas A y B comparten `shared/catalog.py`, con las validaciones, los precios y el acceso a DynamoDB.

## Poner en marcha

Todos los comandos se ejecutan desde la raíz del repositorio.

**1. Instalar.** Requiere Python 3.13 o superior y AWS Academy Learner Lab iniciado en `us-east-1`.

```bash
python -m venv .venv
source .venv/Scripts/activate      # Linux y macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

**2. Configurar.** Copiar la plantilla y completar los valores vacíos, explicados en [Configurar](../README.md#configurar).

```bash
cp .env.example .env
```

**3. Desplegar.**

```bash
python part1/deploy.py
```

Resultado esperado en la primera ejecución:

```text
DynamoDB tables ready
SNS subscription pending: confirm it from your inbox
Lambda functions ready
Inventory CSV uploaded
API: https://<id>.execute-api.us-east-1.amazonaws.com
Web: http://jv-inventory-web-<id-de-cuenta>.s3-website-us-east-1.amazonaws.com
```

**4. Confirmar el correo.** Abrir el mensaje de AWS y pulsar *Confirm subscription*. Hasta entonces no llega ningún aviso.

**5. Abrir la web** con la URL del paso 3. Debe mostrar 25 productos.

## Comprobar

| Prueba | Resultado esperado |
|---|---|
| `pytest` | Todas las pruebas pasan. No usa AWS |
| `python tests/check_api.py` | `All checks passed` |
| Crear un pedido desde la web | El stock baja y llega el correo `New order` |
| Dejar un producto con menos de 10 unidades | Llega el correo `Low stock` |
| Subir `data/manual-upload.csv` al bucket `jv-inventory-uploads-<id-de-cuenta>` desde la consola de S3 | El stock de `madrid / monitor` pasa a 4 |

## Borrar

```bash
python part1/cleanup.py          # solo lista
python part1/cleanup.py delete   # borra los recursos y los datos
```

Si la Parte II está desplegada, se borra antes con `python part2/cleanup.py delete`.
