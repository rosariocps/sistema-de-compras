"""
test_e2e_proveedores.py — Pruebas funcionales de extremo a extremo (E2E).

Conducen un navegador real (Chrome headless) contra la aplicación completa
levantada en Docker (Flask + MySQL), ejercitando el flujo de usuario a través
de la interfaz web. Se apoyan en el patrón Page Object Model, replicando el
enfoque de automatización funcional descrito por Patel y Tyagi (2025).

Ejecutar con la app levantada:
    docker compose up -d
    pytest tests_e2e -q
"""

import time

from pages.proveedores_page import ProveedoresPage


def _ruc_unico():
    """Genera un RUC de 11 dígitos distinto en cada ejecución."""
    return ("20" + str(int(time.time() * 100)))[:11]


# ── Navegación y carga ─────────────────────────────────────────────

def test_dashboard_carga(driver):
    page = ProveedoresPage(driver).abrir("/")
    assert driver.title == "Dashboard"
    # La marca de la aplicación aparece en la barra de navegación.
    assert "Sistema de Compras" in page.texto_pagina()


def test_navegacion_a_proveedores(driver):
    page = ProveedoresPage(driver).abrir("/")
    page.clic(page.NAV_PROVEEDORES)
    assert "/proveedores" in driver.current_url


def test_listado_proveedores_muestra_semilla(driver):
    page = ProveedoresPage(driver).ir_a_lista()
    # Los proveedores semilla deben aparecer en el listado.
    assert "Distribuidora Central" in page.texto_pagina()


# ── Alta de proveedor de extremo a extremo ─────────────────────────

def test_crear_proveedor_e2e(driver):
    """Crea un proveedor desde la UI y verifica que se persiste y aparece."""
    page = ProveedoresPage(driver)
    nombre = "Proveedor E2E Prueba"
    page.crear(nombre=nombre, ruc=_ruc_unico(),
               telefono="054-111222", email="e2e@prueba.com")
    # Tras guardar, la app redirige al listado con un mensaje de éxito.
    texto = page.texto_pagina()
    assert "exitosamente" in texto.lower() or nombre in texto
    # El proveedor recién creado debe figurar en la lista.
    assert nombre in page.ir_a_lista().texto_pagina()


def test_crear_proveedor_ruc_duplicado_muestra_error(driver):
    """Usar un RUC ya existente (semilla) debe mostrar un error de negocio."""
    page = ProveedoresPage(driver)
    page.crear(nombre="Duplicado E2E", ruc="20100123456")  # RUC de la semilla
    texto = page.texto_pagina().lower()
    assert "ruc" in texto and ("existe" in texto or "ya" in texto)


# ── Filtro de búsqueda ─────────────────────────────────────────────

def test_filtro_busqueda(driver):
    page = ProveedoresPage(driver).ir_a_lista()
    page.escribir(page.IN_BUSCAR, "Importaciones")
    page.buscar(page.IN_BUSCAR).submit()
    assert "Importaciones del Sur" in page.texto_pagina()
