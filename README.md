# Sistema de Compras

Aplicación web para la gestión del módulo de compras de una empresa
distribuidora: administra proveedores, productos con control de stock, órdenes de
compra con un flujo de estados y la recepción de mercadería que actualiza el
inventario. Está construida con **Flask** y **MySQL**, siguiendo un patrón
Modelo-Vista-Controlador con una capa de acceso a datos inyectable que facilita
las pruebas automatizadas.

## Tecnologías

- **Backend:** Python 3.10, Flask, Flask-MySQLdb, Flask-WTF (CSRF)
- **Base de datos:** MySQL 8
- **Servidor de producción:** Gunicorn
- **Frontend:** Jinja2 + Bootstrap 5
- **Pruebas:** pytest, pytest-cov, Selenium (E2E)
- **Contenedores:** Docker y Docker Compose
- **Integración continua:** GitHub Actions

## Módulos

- **Proveedores:** alta, edición, listado con búsqueda y control de RUC único.
- **Productos:** catálogo con categorías, precio y stock, asociados a un proveedor.
- **Órdenes de compra:** creación con múltiples líneas y flujo de estados
  (pendiente → aprobado → recibido / cancelado).
- **Recepciones:** registro de mercadería recibida que actualiza el stock.

## Ejecución con Docker

Requiere Docker Desktop en ejecución. Desde la raíz del proyecto:

```bash
docker compose up -d --build
```

La aplicación queda disponible en `http://localhost:5000`. La base de datos se
inicializa automáticamente con el esquema y datos de ejemplo de
`database/schema.sql`. Para detenerla:

```bash
docker compose down -v
```

## Ejecución local (sin Docker)

```bash
python -m venv venv
venv\Scripts\activate            # Windows
pip install -r requirements.txt
python run.py
```

Requiere una base de datos MySQL accesible según la configuración de `config.py`
(variables de entorno `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DB`).

## Pruebas

```bash
pip install -r requirements-dev.txt

# Pruebas unitarias y de integración con cobertura
pytest --cov=app --cov-report=term-missing

# Pruebas funcionales de extremo a extremo (requieren la app levantada)
docker compose up -d --build
pytest tests_e2e
```

## Monitoreo

La aplicación expone un endpoint de salud en `/health`, que verifica la
disponibilidad del servicio y de la base de datos (200 si todo está operativo,
503 si la base de datos no responde).

## Integración y entrega continua

El pipeline de GitHub Actions (`.github/workflows/ci-cd.yml`) ejecuta, en cada
push, cinco etapas: análisis estático (flake8), pruebas con cobertura (pytest),
construcción de la imagen Docker, despliegue verificado con health check y
pruebas funcionales de extremo a extremo.

## Estructura del proyecto

```
app/            Aplicación Flask (modelos, rutas, plantillas, estáticos)
database/       Esquema SQL y datos de ejemplo
tests/          Pruebas unitarias y de integración
tests_e2e/      Pruebas funcionales end-to-end (Selenium, Page Object Model)
Dockerfile      Imagen de la aplicación
docker-compose.yml   Orquestación de la aplicación y la base de datos
render.yaml     Configuración de despliegue continuo
```
