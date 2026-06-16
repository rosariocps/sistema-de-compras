"""
test_validators.py — Unit tests for the standalone validation helpers
and the per-entity validate() methods in app.models.

Each test maps, where applicable, to a documented test case (CP-xx) from the
project README. These tests need no database connection.
"""

from datetime import date

import pytest

from app.models import (
    ProveedorModel,
    ProductoModel,
    OrdenCompraModel,
    _min_length,
    _positive_decimal,
    _positive_int,
    _required,
    _requires_letter,
    _validate_date,
    _validate_ruc,
    _validate_telefono,
)


# ── Low-level helpers ──────────────────────────────────────────────

def test_required_rejects_empty():
    with pytest.raises(ValueError):
        _required("   ", "nombre")


def test_required_strips_value():
    assert _required("  hola  ", "nombre") == "hola"


def test_min_length_rejects_short():
    with pytest.raises(ValueError):
        _min_length("ab", "nombre", 3)


def test_requires_letter_rejects_digits_only():
    # CP-15 / CP-16: a name made only of digits must be rejected.
    with pytest.raises(ValueError):
        _requires_letter("123", "nombre")


def test_requires_letter_accepts_accented():
    assert _requires_letter("José", "nombre") == "José"


def test_positive_decimal_rejects_negative():
    with pytest.raises(ValueError):
        _positive_decimal(-1, "precio")


def test_positive_decimal_rounds():
    assert _positive_decimal("3.456", "precio") == 3.46


def test_positive_int_rejects_text():
    with pytest.raises(ValueError):
        _positive_int("abc", "stock")


def test_validate_ruc_ok():
    # CP-01: 11-digit RUC is valid.
    assert _validate_ruc("20100123456") == "20100123456"


@pytest.mark.parametrize("bad", ["123", "2010012345", "abcdefghijk", "201001234567"])
def test_validate_ruc_rejects_invalid(bad):
    # CP-02: RUC with wrong length or non-digits is rejected.
    with pytest.raises(ValueError):
        _validate_ruc(bad)


def test_validate_telefono_empty_is_allowed():
    assert _validate_telefono("") == ""


def test_validate_telefono_rejects_letters():
    # CP-19: phone with letters is rejected.
    with pytest.raises(ValueError):
        _validate_telefono("abcdefg")


def test_validate_telefono_requires_a_digit():
    # CP-20: phone of only separators (no digit) is rejected.
    with pytest.raises(ValueError):
        _validate_telefono("-------")


def test_validate_date_rejects_future():
    # CP-11 / CP-13: a future date is rejected.
    with pytest.raises(ValueError):
        _validate_date("2099-01-01", "fecha")


def test_validate_date_accepts_today():
    today = date.today().isoformat()
    assert _validate_date(today, "fecha") == today


def test_validate_date_rejects_bad_format():
    with pytest.raises(ValueError):
        _validate_date("31-12-2024", "fecha")


# ── ProveedorModel.validate ────────────────────────────────────────

def _proveedor_valido():
    return {
        "nombre": "Distribuidora Central",
        "ruc": "20100123456",
        "direccion": "Av. Principal 123",
        "telefono": "054-123-456",
        "email": "ventas@empresa.com",
        "estado": 1,
    }


def test_proveedor_validate_ok(mock_db):
    data = ProveedorModel(mock_db).validate(_proveedor_valido())
    assert data["ruc"] == "20100123456"
    assert data["estado"] == 1


def test_proveedor_validate_bad_email(mock_db):
    # CP-18: invalid email format.
    d = _proveedor_valido()
    d["email"] = "a@b"
    with pytest.raises(ValueError):
        ProveedorModel(mock_db).validate(d)


def test_proveedor_validate_name_without_letters(mock_db):
    # CP-15
    d = _proveedor_valido()
    d["nombre"] = "123"
    with pytest.raises(ValueError):
        ProveedorModel(mock_db).validate(d)


# ── ProductoModel.validate ─────────────────────────────────────────

def _producto_valido():
    return {
        "codigo": "PROD-100",
        "nombre": "Arroz Extra",
        "descripcion": "Saco 50kg",
        "precio_compra": "45.00",
        "stock": "200",
        "categoria": "Abarrotes",
        "proveedor_id": "1",
        "estado": 1,
    }


def test_producto_validate_ok(mock_db):
    data = ProductoModel(mock_db).validate(_producto_valido())
    assert data["precio_compra"] == 45.0
    assert data["stock"] == 200


def test_producto_validate_price_zero(mock_db):
    # CP-17: price must be greater than zero.
    d = _producto_valido()
    d["precio_compra"] = "0"
    with pytest.raises(ValueError):
        ProductoModel(mock_db).validate(d)


def test_producto_validate_short_code(mock_db):
    # CP-21: product code must have at least 3 characters.
    d = _producto_valido()
    d["codigo"] = "AB"
    with pytest.raises(ValueError):
        ProductoModel(mock_db).validate(d)


def test_producto_validate_long_description(mock_db):
    # CP-22: description over 500 characters is rejected.
    d = _producto_valido()
    d["descripcion"] = "x" * 501
    with pytest.raises(ValueError):
        ProductoModel(mock_db).validate(d)


# ── OrdenCompraModel header / detalle ──────────────────────────────

def test_orden_validate_header_future_date(mock_db):
    # CP-11: order with a future date.
    data = {"numero_orden": "OC-1", "fecha": "2099-01-01", "proveedor_id": "1"}
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).validate_header(data)


def test_orden_validate_header_long_obs(mock_db):
    # CP-23: observations over 500 characters.
    data = {
        "numero_orden": "OC-1",
        "fecha": date.today().isoformat(),
        "proveedor_id": "1",
        "observaciones": "x" * 501,
    }
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).validate_header(data)


def test_orden_validate_detalle_empty(mock_db):
    # CP-04: an order must contain at least one product.
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).validate_detalle([], [], [])


def test_orden_validate_detalle_quantity_zero(mock_db):
    # CP-05: quantity must be greater than zero.
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).validate_detalle(["1"], ["0"], ["5.00"])


def test_orden_validate_detalle_duplicate_product(mock_db):
    # A product cannot be added twice in the same order.
    with pytest.raises(ValueError):
        OrdenCompraModel(mock_db).validate_detalle(
            ["1", "1"], ["2", "3"], ["5.00", "6.00"]
        )


def test_orden_validate_detalle_ok(mock_db):
    items = OrdenCompraModel(mock_db).validate_detalle(
        ["1", "2"], ["2", "3"], ["5.00", "10.00"]
    )
    assert len(items) == 2
    assert items[0]["subtotal"] == 10.0
    assert items[1]["subtotal"] == 30.0


# ── Cobertura ampliada (Experimento 3): límites superiores ─────────
# Estos casos ejercitan ramas antes no cubiertas por la suite, para
# comprobar la relación cobertura → detección de defectos.

def test_validate_telefono_too_long():
    # El teléfono no puede exceder 20 caracteres (límite superior).
    with pytest.raises(ValueError):
        _validate_telefono("1" * 21)


def test_producto_validate_stock_too_high(mock_db):
    # El stock no puede superar 999,999 unidades (límite superior).
    d = _producto_valido()
    d["stock"] = "1000000"
    with pytest.raises(ValueError):
        ProductoModel(mock_db).validate(d)
