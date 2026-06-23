"""
test_routes.py — Pruebas de la capa de rutas (controladores Flask).

Usan el test client de Flask con los modelos mockeados mediante `patch`,
de modo que los controladores se ejercitan sin una base de datos real.
Se añadieron en el Experimento 3 para ampliar la cobertura de `routes.py`
(que la suite original apenas tocaba) y comprobar la relación entre
cobertura y capacidad de detección de defectos.
"""

from unittest.mock import patch

import pytest

from app import create_app


@pytest.fixture
def client():
    """App en modo testing, con CSRF desactivado para poder hacer POST."""
    app = create_app()
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    return app.test_client()


def _flashes(client):
    """Devuelve la lista de mensajes flash pendientes en la sesión."""
    with client.session_transaction() as sess:
        return sess.get('_flashes', [])


# ── Eliminación de proveedor: mensaje mostrado al usuario ──────────
# Este test fija el mensaje exacto de éxito. Es el que detecta el
# defecto 15 (alterar el texto mostrado al usuario) del Experimento 2.

@patch('app.routes.ProveedorModel')
def test_proveedor_eliminar_mensaje_exacto(ModelMock, client):
    ModelMock.return_value.delete.return_value = None
    resp = client.post('/proveedores/1/eliminar')
    assert resp.status_code == 302  # redirige a la lista
    mensajes = [msg for _cat, msg in _flashes(client)]
    assert 'Proveedor eliminado correctamente.' in mensajes
    ModelMock.return_value.delete.assert_called_once_with(1)


@patch('app.routes.ProveedorModel')
def test_proveedor_eliminar_con_asociaciones_muestra_error(ModelMock, client):
    ModelMock.return_value.delete.side_effect = ValueError(
        "No se puede eliminar: el proveedor tiene productos asociados."
    )
    resp = client.post('/proveedores/1/eliminar')
    assert resp.status_code == 302
    categorias = [cat for cat, _msg in _flashes(client)]
    assert 'danger' in categorias


# ── Alta de proveedor ──────────────────────────────────────────────

@patch('app.routes.ProveedorModel')
def test_proveedor_nuevo_ok_redirige(ModelMock, client):
    ModelMock.return_value.ruc_exists.return_value = False
    ModelMock.return_value.create.return_value = 1
    resp = client.post('/proveedores/nuevo', data={
        'nombre': 'Distribuidora Central',
        'ruc': '20100123456',
        'telefono': '054-123456',
        'email': 'ventas@empresa.com',
        'estado': '1',
    })
    assert resp.status_code == 302
    mensajes = [msg for _cat, msg in _flashes(client)]
    assert 'Proveedor registrado exitosamente.' in mensajes


@patch('app.routes.ProveedorModel')
def test_proveedor_nuevo_ruc_duplicado_muestra_error(ModelMock, client):
    ModelMock.return_value.ruc_exists.return_value = True
    resp = client.post('/proveedores/nuevo', data={'ruc': '20100123456'})
    assert resp.status_code == 200  # re-renderiza el formulario
    # Al renderizarse, el mensaje flash aparece incrustado en el HTML.
    assert 'Ya existe un proveedor con ese RUC.' in resp.get_data(as_text=True)
    ModelMock.return_value.create.assert_not_called()


# ── Rutas GET de listado (cobertura de controladores) ──────────────

@patch('app.routes.ProveedorModel')
def test_proveedores_lista_ok(ModelMock, client):
    ModelMock.return_value.get_all.return_value = []
    resp = client.get('/proveedores/')
    assert resp.status_code == 200


@patch('app.routes.ProveedorModel')
def test_proveedores_detalle_inexistente_404(ModelMock, client):
    ModelMock.return_value.get_by_id.return_value = None
    resp = client.get('/proveedores/999')
    assert resp.status_code == 404


@patch('app.routes.ProductoModel')
@patch('app.routes.ProveedorModel')
def test_productos_lista_ok(ProvMock, ProdMock, client):
    ProdMock.return_value.get_all.return_value = []
    ProdMock.return_value.get_categorias.return_value = []
    ProvMock.return_value.get_activos.return_value = []
    resp = client.get('/productos/')
    assert resp.status_code == 200


@patch('app.routes.OrdenCompraModel')
def test_ordenes_lista_ok(OrdenMock, client):
    OrdenMock.return_value.get_all.return_value = []
    resp = client.get('/ordenes/')
    assert resp.status_code == 200


@patch('app.routes.RecepcionModel')
def test_recepciones_lista_ok(RecMock, client):
    RecMock.return_value.get_all.return_value = []
    resp = client.get('/recepciones/')
    assert resp.status_code == 200


# ── Dashboard ──────────────────────────────────────────────────────

@patch('app.routes.ProductoModel')
@patch('app.routes.ProveedorModel')
@patch('app.routes.OrdenCompraModel')
def test_dashboard_ok(OrdenMock, ProvMock, ProdMock, client):
    OrdenMock.return_value.get_stats.return_value = {}
    OrdenMock.return_value.get_all.return_value = []
    ProvMock.return_value.get_all.return_value = []
    ProdMock.return_value.get_all.return_value = []
    resp = client.get('/')
    assert resp.status_code == 200


# ── Monitoreo: endpoint de salud (/health) ─────────────────────────

@patch('app.routes.get_db')
def test_health_ok(get_db_mock, client):
    # La base de datos responde: estado operativo (200).
    get_db_mock.return_value.query_one.return_value = {"ok": 1}
    resp = client.get('/health')
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


@patch('app.routes.get_db')
def test_health_db_caido_devuelve_503(get_db_mock, client):
    # La base de datos no responde: estado degradado (503).
    get_db_mock.return_value.query_one.side_effect = Exception("db down")
    resp = client.get('/health')
    assert resp.status_code == 503
    assert resp.get_json()["status"] == "degraded"
