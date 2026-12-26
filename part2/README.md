# Parte II: EC2 + Lambda

El catálogo pasa a un servicio FastAPI en un contenedor Docker sobre EC2. Los pedidos y los avisos siguen en las Lambdas de la Parte I. Una sola API de API Gateway une los dos. La arquitectura y las decisiones están en el [README principal](../README.md).

## Contenido

| Archivo | Qué hace |
|---|---|
| `backend/main.py` | Servicio FastAPI con las rutas del catálogo |
| `backend/Dockerfile` | Imagen del servicio, que arranca con Uvicorn en el puerto 8000 |
| `backend/requirements.txt` | Paquetes de la imagen |
| `deploy.py` | Crea la EC2, espera al servicio y conecta la API y la web |
| `cleanup.py` | Lista los recursos de esta parte o los borra |

El servicio usa el mismo `shared/catalog.py` que las Lambdas, así que valida y responde igual.

## Poner en marcha

Requiere la [Parte I](../part1/README.md) desplegada, porque comparte sus tablas, la Lambda de pedidos, los avisos y la web. Los comandos se ejecutan desde la raíz del repositorio, con el entorno virtual activado.

```bash
python part2/deploy.py
```

Resultado esperado:

```text
EC2: http://<dirección>.compute-1.amazonaws.com:8000
Waiting for the catalog service...
Catalog service ready
API: https://<id>.execute-api.us-east-1.amazonaws.com
Web: http://jv-inventory-web-<id-de-cuenta>.s3-website-us-east-1.amazonaws.com
```

Tarda unos minutos. En ese tiempo, la EC2 instala Docker, construye la imagen y arranca el contenedor sin que haya que entrar en ella.

## Comprobar

| Prueba | Resultado esperado |
|---|---|
| `python tests/check_api.py part2` | `All checks passed` |
| Abrir la web | La línea `API:` muestra la URL nueva y hay 25 productos |
| Crear un pedido desde la web | El stock baja y llega el correo `New order` |
| `curl <dirección-de-la-EC2>:8000/products` | Error 403: solo se admiten peticiones que pasan por API Gateway |

**Probar el contenedor en local** (opcional, requiere Docker):

```bash
docker build -t inventory-catalog -f part2/backend/Dockerfile .
```

## Borrar

```bash
python part2/cleanup.py          # solo lista
python part2/cleanup.py delete   # borra la API, la EC2 y su grupo de seguridad
```

La Parte I sigue funcionando y la web vuelve a usar su API.
