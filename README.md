# Inventario multitienda en AWS

**[Jorge Andrés Vargas Cordoba](https://github.com/JorgeAVargasC)** · Cloud Computing · MUCSI, Universidad de Deusto

Catálogo de productos y gestión de pedidos para varias tiendas, desplegado en AWS con dos arquitecturas:

| Parte | Arquitectura |
|---|---|
| I | API Gateway → Lambda → DynamoDB |
| II | API Gateway → FastAPI en Docker sobre EC2 (catálogo) y Lambda (pedidos) |

Guía rápida de cada parte: [`part1/README.md`](part1/README.md) y [`part2/README.md`](part2/README.md).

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
| `part1/` | Lambdas, `deploy.py` y `cleanup.py` de la Parte I |
| `part2/` | Servicio FastAPI, `Dockerfile`, `deploy.py` y `cleanup.py` de la Parte II |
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
python part1/deploy.py
```

La primera vez, SNS envía un correo de confirmación. Hasta pulsar su enlace no llega ningún aviso.

**Parte II** (necesita la Parte I desplegada)

```bash
python part2/deploy.py
```

Tarda unos minutos, mientras la EC2 instala Docker y arranca el servicio.

Al terminar, cada script muestra la URL de su API y la de la web. La web es la misma en las dos partes y usa la API del último despliegue.

Los scripts se pueden ejecutar varias veces: reutilizan los recursos que ya existen y conservan los datos.

## Probar

| Comando | Qué comprueba |
|---|---|
| `pytest` | Lógica de las Lambdas y del servicio FastAPI, sin usar AWS |
| `python tests/check_api.py` | API de la Parte I desplegada |
| `python tests/check_api.py part2` | API de la Parte II desplegada |

**Carga manual de inventario:** subir `data/manual-upload.csv` al bucket `jv-inventory-uploads-<id-de-cuenta>` desde la consola de S3. El stock de `madrid / monitor` pasa a 4 unidades y llega un aviso de stock bajo.

## Limpiar

Sin argumentos solo se listan los recursos. Con `delete` se borran, junto con sus datos. La Parte II se borra primero.

```bash
python part2/cleanup.py
python part2/cleanup.py delete
python part1/cleanup.py
python part1/cleanup.py delete
```

Al borrar la Parte II, la web vuelve a usar la API de la Parte I. Los registros de CloudWatch no se borran.

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `ExpiredToken` o `InvalidClientTokenId` | Las credenciales cambian en cada sesión del lab: copiar las nuevas en `.env` |
| La API de la Parte II no responde tras reiniciar el lab | La EC2 cambia de dirección: ejecutar `python part2/deploy.py` |
| Un cambio en `part2/backend/` no se aplica | La EC2 se configura al crearse: ejecutar `python part2/cleanup.py delete` y desplegar de nuevo |
| No llegan correos | Confirmar la suscripción de SNS y revisar la carpeta de spam |

## Investigación de SNS

Amazon SNS es un servicio de mensajería *publish/subscribe*: quien publica envía el mensaje a un *topic* y SNS lo reparte a todas sus suscripciones. Quien publica no necesita saber quién lo recibe.

| Concepto | Qué es | En este proyecto |
|---|---|---|
| Topic | Canal al que se publican los mensajes | Uno, `jv-inventory-alerts` |
| Suscripción | Destino de los mensajes: correo, SMS, HTTP/S, SQS o Lambda | Un correo, `ALERT_EMAIL` |
| Publicación | Envío de un mensaje al topic | La hacen dos Lambdas |
| Política de acceso | Quién puede publicar y suscribirse | La de por defecto: solo la cuenta propietaria. Las Lambdas usan los permisos de `LabRole` |

**Avisos que se envían**

| Asunto | Lambda que publica | Cuándo |
|---|---|---|
| `New order` | `manage-inventory-api` | Se registra un pedido |
| `Low stock` | `notify-low-stock` | Se crea o modifica un producto y quedan menos de 10 unidades |

**Suscripción y confirmación del correo**

1. `part1/deploy.py` crea el topic y suscribe el correo.
2. SNS envía un mensaje con un enlace y la suscripción queda en `PendingConfirmation`. En ese estado no se entrega nada.
3. La persona destinataria pulsa el enlace, que caduca a los dos días.
4. Al ejecutar de nuevo el despliegue se muestra `SNS subscription confirmed`. También se puede ver en la consola: SNS → *Topics* → *Subscriptions*.

La confirmación evita que alguien suscriba un correo ajeno sin permiso.

**Entrega asíncrona**

- `publish` termina cuando SNS acepta el mensaje, no cuando llega el correo.
- Si el servidor de correo falla, SNS lo intenta hasta 50 veces durante unas 6 horas. Después descarta el mensaje, salvo que la suscripción tenga una cola de mensajes fallidos (*dead-letter queue*).
- Algún mensaje puede llegar repetido o en otro orden.
- El pedido se guarda antes de publicar el aviso. Si SNS falla, el pedido sigue siendo válido y el error queda en CloudWatch.

**Limitaciones:** todas las suscripciones de un topic reciben los mismos mensajes, salvo que se definan filtros, y los correos son de texto plano. Para escribir a cada cliente con un diseño propio sería más adecuado Amazon SES.

Fuentes: [suscripciones por correo](https://docs.aws.amazon.com/sns/latest/dg/sns-email-notifications.html), [caducidad del enlace](https://docs.aws.amazon.com/sns/latest/api/API_Subscribe.html), [reintentos de entrega](https://docs.aws.amazon.com/sns/latest/dg/sns-message-delivery-retries.html) y [preguntas frecuentes](https://aws.amazon.com/sns/faqs/).

## Decisiones técnicas

| Decisión | Motivo |
|---|---|
| Pedido y descuento de stock en una transacción de DynamoDB | Se guardan los dos cambios o ninguno. La condición `count >= quantity` impide el stock negativo aunque lleguen dos pedidos a la vez |
| Alta de producto con escritura condicional | Detecta el duplicado en la misma operación, sin leer antes |
| Aviso de stock bajo desde DynamoDB Streams | Funciona con cualquier cambio: API, CSV o EC2 |
| `shared/catalog.py` común a Lambda y FastAPI | Las dos partes validan y responden igual sin duplicar código |
| Validaciones con funciones propias | Las Lambdas no necesitan paquetes externos y se despliegan igual desde cualquier sistema operativo |
| Dos API de API Gateway | Las dos arquitecturas se pueden probar y comparar a la vez |
| Nombres fijos definidos en `config.py` | El despliegue reutiliza lo que ya existe y la limpieza borra solo lo que pertenece al proyecto |
| Tablas en modo `PAY_PER_REQUEST` | Se paga por uso, sin reservar capacidad |

**Precios.** El CSV no incluye precios. Se asigna uno fijo por tipo de producto, igual en todas las tiendas, y se puede cambiar desde la web.

| Producto | Precio (€) | Producto | Precio (€) |
|---|---|---|---|
| `laptop` | 900 | `webcam` | 50 |
| `tablet` | 300 | `keyboard` | 45 |
| `monitor` | 180 | `speakers` | 40 |
| `headphones` | 60 | `usb_hub` | 25 |
| Cualquier otro | 10 | `mouse` | 20 |

## Incidencias y puntos delicados

| Situación | Solución |
|---|---|
| `count` es una palabra reservada en DynamoDB | Usar un alias (`#count`) en las expresiones |
| DynamoDB devuelve los números como `Decimal`, que no se pueden convertir a JSON | Pasarlos a `int` o `float` antes de responder |
| El navegador bloquea la API si el origen no coincide exactamente (CORS) | Permitir solo la URL de la web, con `http://`, porque S3 no la sirve por HTTPS |
| Docker añade un salto de red: con un límite de 1, el contenedor no recibe las credenciales del rol | Fijar en 2 el límite de saltos del servicio de metadatos (`HttpPutResponseHopLimit`) |
| Con `HTTP_PROXY`, todas las rutas llegarían a `/` | Reenviar la ruta original con `overwrite:path` |
| La EC2 aparece como `running` antes de que el servicio esté listo | Esperar a que responda `/health` antes de conectar la API |
| La EC2 cambia de dirección al reiniciarse | `part2/deploy.py` actualiza la integración con la dirección nueva |

## Seguridad

| Aspecto | Qué se hace | Limitación |
|---|---|---|
| Credenciales de AWS | Temporales y solo en `.env`, fuera del repositorio. Las Lambdas y la EC2 usan `LabRole` | `LabRole` tiene más permisos de los necesarios. En producción, cada función tendría su propio rol |
| Web pública en S3 | Solo permite leer. No contiene claves ni datos personales | Sin HTTPS |
| CORS | Solo se admite el origen de la web | Limita a los navegadores, no a otros clientes como `curl` |
| Rutas de escritura | Validan los datos | No piden usuario: cualquiera con la URL puede modificar el inventario. En producción se añadiría un autorizador JWT, por ejemplo con Amazon Cognito |
| Puerto 8000 de la EC2 | El servicio rechaza con 403 las peticiones sin la cabecera secreta que añade API Gateway | El puerto está abierto a Internet |
| Contenedor | Se ejecuta con un usuario sin privilegios | La imagen hay que reconstruirla para recibir parches |

Como las rutas de escritura quedan abiertas, los recursos se borran al terminar la práctica.

### HTTP y HTTPS

| Tramo | Protocolo |
|---|---|
| Navegador → web en S3 | HTTP |
| Navegador → API Gateway | HTTPS |
| API Gateway → Lambda | HTTPS |
| API Gateway → EC2 (Parte II) | HTTP |

- El *website endpoint* de S3 [no admite HTTPS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/WebsiteEndpoints.html). Alguien en la misma red podría leer o alterar la página antes de que llegue al navegador. Se resuelve sirviendo la web con CloudFront.
- Entre API Gateway y la EC2, los datos y la cabecera secreta viajan sin cifrar. Es una simplificación docente, no apta para producción.

### Mejora para producción: ALB privado y VPC Link

```mermaid
flowchart LR
    user([Navegador]) -->|HTTPS| api[API Gateway]
    api --> link[VPC Link]
    subgraph vpc[VPC: subredes privadas]
        link --> alb[ALB privado]
        alb --> ec2a[EC2<br/>zona A]
        alb --> ec2b[EC2<br/>zona B]
    end
    api --> manage[Lambda<br/>pedidos]
```

| Pieza | Qué aporta |
|---|---|
| VPC Link | [Conecta API Gateway con recursos privados](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop-integrations-private.html) de la VPC. La EC2 deja de necesitar una dirección pública y la cabecera secreta |
| ALB privado | Reparte el tráfico, retira las instancias que no responden a `/health` y ofrece una dirección fija |
| Dos o más EC2 en zonas distintas | El catálogo sigue disponible si falla una instancia o una zona |
| Grupos de seguridad | La EC2 solo acepta tráfico del ALB, y el ALB solo del VPC Link |

No se implementa porque añade el coste fijo del balanceador y más recursos de red que los que pide la práctica.

## Comparativa de las dos arquitecturas

| | Parte I: Lambda | Parte II: EC2 + Lambda |
|---|---|---|
| Coste fijo | Ninguno en cómputo | Unos 11 USD al mes: instancia `t3.micro` y dirección IP pública, sin contar el disco |
| Coste por uso | Unos 0,6 USD por millón de peticiones | El catálogo no añade coste por petición en la EC2 |
| Escalado | Automático | Manual: hay una sola instancia |
| Fallos | AWS repone la capacidad | Si la instancia cae, el catálogo deja de funcionar y los pedidos siguen |
| Mantenimiento | Solo el código | Código, sistema operativo, Docker e imagen |
| Despliegue | Segundos | Minutos. Un cambio en el código exige recrear la instancia |
| Dependencias | Ninguna fuera del entorno de Lambda | FastAPI, Uvicorn, Docker y `boto3`, con versiones fijadas |
| Primera petición | Más lenta tras un rato sin uso (*cold start*) | Sin espera: el servicio está siempre en marcha |
| Portabilidad | Ligada a Lambda | El contenedor funciona en cualquier máquina con Docker |
| Learner Lab | Solo hay que renovar las credenciales | Además, la EC2 cambia de dirección al reiniciarse y hay que volver a desplegar |

*Precios de `us-east-1`, sin capa gratuita, según las tarifas de [Lambda](https://aws.amazon.com/lambda/pricing/), [EC2](https://aws.amazon.com/ec2/instance-types/t3/) y [direcciones IP](https://aws.amazon.com/vpc/pricing/). Para Lambda se suponen 100 ms y 256 MB por petición. API Gateway y DynamoDB cuestan lo mismo en las dos partes.*

**Conclusión.** Para este inventario, con tráfico bajo e irregular, la Parte I es la opción más adecuada: no cuesta nada mientras no se usa, escala sola y no hay servidores que mantener. La Parte II compensa cuando el tráfico es alto y constante, porque el coste fijo de la instancia se reparte entre muchas peticiones, o cuando el servicio necesita conexiones largas, procesos continuos o poder moverse a otro proveedor. A cambio, hay que ocuparse de la red, los parches y la disponibilidad. La versión híbrida también muestra que se puede cambiar el backend de unas rutas sin que la web lo note, porque API Gateway mantiene el mismo contrato.

## Evidencias

Capturas principales. El recorrido completo, paso a paso, está en [`docs/screenshots/`](docs/screenshots/).

### Capturas de la Parte I

**Tablas de DynamoDB activas**

![Tablas de DynamoDB activas](docs/screenshots/part1/02-dynamodb-tables-active.png)

**Topic de SNS creado**

![Topic de SNS creado](docs/screenshots/part1/04-sns-topic-created.png)

**Suscripción de correo confirmada**

![Suscripción de correo confirmada](docs/screenshots/part1/07-sns-subscription-confirmed.png)

**Rutas de la API**

![Rutas de la API](docs/screenshots/part1/14-api-gateway-routes.png)

**Las tres funciones Lambda**

![Las tres funciones Lambda](docs/screenshots/part1/23-lambda-functions-all.png)

**Los 25 productos del CSV en la tabla `inventory`**

![Los 25 productos del CSV en la tabla inventory](docs/screenshots/part1/26-dynamodb-inventory-items.png)

**Web publicada en S3 con el catálogo**

![Web publicada en S3 con el catálogo](docs/screenshots/part1/33-web-product-catalog.png)

**Pedido creado desde la web**

![Pedido creado desde la web](docs/screenshots/part1/34-web-order-created.png)

**Correo de pedido nuevo**

![Correo de pedido nuevo](docs/screenshots/part1/16-sns-new-order-email.png)

**Carga manual de un CSV: registro de la Lambda en CloudWatch**

![Carga manual de un CSV: registro de la Lambda en CloudWatch](docs/screenshots/part1/40-cloudwatch-manual-csv-log.png)

**Correo de stock bajo tras la carga manual**

![Correo de stock bajo tras la carga manual](docs/screenshots/part1/42-sns-low-stock-after-manual-csv.png)

**Comprobaciones HTTP de la API**

![Comprobaciones HTTP de la API](docs/screenshots/part1/43-http-checks-passed.png)

### Capturas de la Parte II

**Imagen Docker creada y contenedor en local**

![Imagen Docker creada y contenedor en local](docs/screenshots/part2/03-docker-build-and-run.png)

**Instancia EC2 en ejecución y regla de entrada**

![Instancia EC2 en ejecución y regla de entrada](docs/screenshots/part2/07-ec2-instance-running.png)

**El contenedor de la EC2 responde con el catálogo**

![El contenedor de la EC2 responde con el catálogo](docs/screenshots/part2/08-curl-ec2-products.png)

**Despliegue completo**

![Despliegue completo](docs/screenshots/part2/09-deploy-hybrid-api.png)

**Pedidos: integración con Lambda**

![Pedidos: integración con Lambda](docs/screenshots/part2/12-api-gateway-orders-lambda.png)

**Catálogo: integración con la EC2**

![Catálogo: integración con la EC2](docs/screenshots/part2/13-api-gateway-products-ec2.png)

**Stage `$default` e Invoke URL de la API híbrida**

![Stage $default e Invoke URL de la API híbrida](docs/screenshots/part2/14-api-gateway-default-stage.png)

**Web conectada a la API híbrida**

![Web conectada a la API híbrida](docs/screenshots/part2/15-web-hybrid-api.png)

**Catálogo filtrado por tienda**

![Catálogo filtrado por tienda](docs/screenshots/part2/16-web-filtered-by-store.png)

**Pedidos creados desde la web**

![Pedidos creados desde la web](docs/screenshots/part2/17-web-order-hybrid-api.png)

**Correos de esos pedidos**

![Correos de esos pedidos](docs/screenshots/part2/18-sns-new-order-emails.png)

**Comprobaciones HTTP de la API**

![Comprobaciones HTTP de la API](docs/screenshots/part2/10-http-checks-passed.png)
