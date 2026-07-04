"""
conftest.py — Configuración de las pruebas E2E (Selenium).

Provee el driver de Chrome en modo headless y verifica que la aplicación
esté disponible antes de ejecutar las pruebas. Estas pruebas requieren el
stack levantado con `docker compose up` (aplicación + base de datos) y NO
forman parte de la suite unitaria (que corre sin navegador ni base de datos).
"""

import urllib.request

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

BASE_URL = "http://localhost:5000"


def _app_disponible():
    try:
        with urllib.request.urlopen(BASE_URL, timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


@pytest.fixture(scope="session", autouse=True)
def _requiere_app():
    """Salta toda la suite E2E si la aplicación no está levantada."""
    if not _app_disponible():
        pytest.skip(
            "La aplicación no responde en http://localhost:5000. "
            "Levántala con 'docker compose up' antes de correr las pruebas E2E.",
            allow_module_level=True,
        )


@pytest.fixture(scope="session")
def driver():
    """Driver de Chrome headless compartido por toda la sesión de pruebas."""
    opciones = Options()
    opciones.add_argument("--headless=new")
    opciones.add_argument("--no-sandbox")
    opciones.add_argument("--disable-dev-shm-usage")
    opciones.add_argument("--window-size=1280,900")
    drv = webdriver.Chrome(options=opciones)
    drv.implicitly_wait(3)
    yield drv
    drv.quit()
