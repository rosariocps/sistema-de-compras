"""
test_models.py — Unit tests for data-access behaviour and the order/reception
state machine, using a mocked Database (no real MySQL).
"""

from datetime import date
from unittest.mock import MagicMock

import pytest

from app.models import (
    Database,
    OrdenCompraModel,
    ProveedorModel,
    ProductoModel,
    RecepcionModel,
)


# ── Database wrapper ───────────────────────────────────────────────

def test_database_query_returns_rows():
    mysql = MagicMock()
    cursor = mysql.connection.cursor.return_value
    cursor.fetchall.return_value = [{"id": 1}, {"id": 2}]
    db = Database(mysql)
    assert db.query("SELECT * FROM proveedores") == [{"id": 1}, {"id": 2}]


def test_database_query_one_returns_first():
    mysql = MagicMock()
    cursor = mysql.connection.cursor.return_value
    cursor.fetchall.return_value = [{"id": 7}]
    db = Database(mysql)
    assert db.query_one("SELECT 1") == {"id": 7}


def test_database_query_one_none_when_empty():
    mysql = MagicMock()
    cursor = mysql.connection.cursor.return_value
    cursor.fetchall.return_value = []
    db = Database(mysql)
    assert db.query_one("SELECT 1") is None


def test_database_execute_commits_and_returns_lastrowid():
    mysql = MagicMock()
    cursor = mysql.connection.cursor.return_value
    cursor.lastrowid = 42
    db = Database(mysql)
    assert db.execute("INSERT INTO t VALUES (1)") == 42
    mysql.connection.commit.assert_called_once()


# ── Uniqueness checks ──────────────────────────────────────────────

def test_ruc_exists_true(mock_db):
    # CP-03: duplicate RUC is detected.
    mock_db.query_one.return_value = {"id": 1}
    assert ProveedorModel(mock_db).ruc_exists("20100123456") is True


def test_ruc_exists_false(mock_db):
    mock_db.query_one.return_value = None
    assert ProveedorModel(mock_db).ruc_exists("20100123456") is False


def test_codigo_exists_true(mock_db):
    # CP-10: duplicate product code is detected.
    mock_db.query_one.return_value = {"id": 5}
    assert ProductoModel(mock_db).codigo_exists("PROD-001") is True


# ── Referential integrity on delete ────────────────────────────────

def test_delete_proveedor_with_products_fails(mock_db):
    # CP-09: cannot delete a supplier that has products.
    mock_db.query_one.return_value = {"cnt": 3}
    with pytest.raises(ValueError):
        ProveedorModel(mock_db).delete(1)
    mock_db.execute.assert_not_called()


def test_delete_producto_in_orders_fails(mock_db):
    mock_db.query_one.return_value = {"cnt": 2}
    with pytest.raises(ValueError):
        ProductoModel(mock_db).delete(1)
    mock_db.execute.assert_not_called()


def test_delete_proveedor_only_products_fails(mock_db):
    # Cobertura ampliada (Experimento 3): aísla la verificación de
    # productos de la de órdenes. Con productos asociados (cnt=3) pero SIN
    # órdenes (cnt=0), el borrado debe bloquearse por la rama de productos.
    mock_db.query_one.side_effect = [{"cnt": 3}, {"cnt": 0}]
    with pytest.raises(ValueError, match="productos"):
        ProveedorModel(mock_db).delete(1)
    mock_db.execute.assert_not_called()


# ── Order number generation ────────────────────────────────────────

def test_generar_numero_orden_format(mock_db):
    mock_db.query_one.return_value = {"cnt": 0}
    numero = OrdenCompraModel(mock_db).generar_numero_orden()
    today = date.today().strftime("%Y%m%d")
    assert numero == f"OC-{today}-001"


def test_generar_numero_orden_increments(mock_db):
    mock_db.query_one.return_value = {"cnt": 4}
    numero = OrdenCompraModel(mock_db).generar_numero_orden()
    assert numero.endswith("-005")


# ── Order state machine ────────────────────────────────────────────

def test_aprobar_pendiente_ok(mock_db):
    # CP-06: a pending order can be approved.
    mock_db.query_one.return_value = {"id": 1, "estado": "pendiente"}
    OrdenCompraModel(mock_db).aprobar(1)
    params = mock_db.execute.call_args[0][1]
    assert "aprobado" in params


def test_aprobar_non_pending_fails(mock_db):
    mock_db.query_one.return_value = {"id": 1, "estado": "recibido"}
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).aprobar(1)


def test_cancelar_recibida_fails(mock_db):
    mock_db.query_one.return_value = {"id": 1, "estado": "recibido"}
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).cancelar(1)


def test_update_aprobada_fails(mock_db):
    # CP-07: only pending orders can be edited.
    mock_db.query_one.return_value = {"id": 1, "estado": "aprobado"}
    header = {"numero_orden": "OC-1", "fecha": date.today().isoformat(), "proveedor_id": "1"}
    detalle = {"producto_id": ["1"], "cantidad": ["2"], "precio_unitario": ["5.00"]}
    with pytest.raises(ValueError, match="pendiente"):
        OrdenCompraModel(mock_db).update(1, header, detalle)


def test_delete_orden_recibida_fails(mock_db):
    mock_db.query_one.return_value = {"id": 1, "estado": "recibido"}
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).delete(1)


# ── Reception guard ────────────────────────────────────────────────

def test_recepcion_orden_no_aprobada_fails(mock_db):
    # CP-14: a reception can only be registered for an approved order.
    mock_db.query_one.return_value = {"estado": "pendiente"}
    data = {
        "orden_id": 1,
        "fecha_recepcion": date.today().isoformat(),
        "usuario": "admin",
    }
    with pytest.raises(ValueError, match="aprobado"):
        RecepcionModel(mock_db).registrar(data, [])


def test_recepcion_usuario_too_short_fails(mock_db):
    data = {
        "orden_id": 1,
        "fecha_recepcion": date.today().isoformat(),
        "usuario": "ab",
    }
    with pytest.raises(ValueError):
        RecepcionModel(mock_db).validate(data)
