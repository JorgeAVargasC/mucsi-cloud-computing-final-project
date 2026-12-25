# Inventario multitienda en AWS

**[Jorge Andrés Vargas Cordoba](https://github.com/JorgeAVargasC)** · Cloud Computing · MUCSI, Universidad de Deusto

Catálogo de productos y gestión de pedidos para varias tiendas, desplegado en AWS con dos arquitecturas:

| Parte | Arquitectura |
|---|---|
| I | API Gateway → Lambda → DynamoDB |
| II | API Gateway → FastAPI en Docker sobre EC2 (catálogo) y Lambda (pedidos) |

## Instalar

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
```
