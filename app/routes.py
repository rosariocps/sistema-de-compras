"""
routes.py — Rutas y controladores (Blueprint principal).

Responsabilidades:
  - Recibir las peticiones HTTP y delegarlas a los modelos correspondientes.
  - Validar la entrada del usuario y mostrar mensajes flash de feedback.
  - Renderizar los templates HTML con los datos necesarios.

Estructura:
  - /              → Dashboard
  - /proveedores/  → CRUD de proveedores
  - /productos/    → CRUD de productos
  - /ordenes/      → CRUD y flujo de órdenes de compra
  - /recepciones/  → Listado y detalle de recepciones
"""

import logging
from datetime import date
from flask import (
    Blueprint, request, render_template, redirect,
    url_for, flash, abort, jsonify
)
from werkzeug.exceptions import HTTPException
from app import mysql
from app.models import Database, ProveedorModel, ProductoModel, OrdenCompraModel, RecepcionModel

# Logger del módulo para registrar errores inesperados
logger = logging.getLogger(__name__)

# Blueprint principal que agrupa todas las rutas del módulo
main = Blueprint('main', __name__)

# Mapeo de estados de orden a clases de color de Bootstrap (para badges)
BADGE_ESTADO = {
    'pendiente':  'warning',
    'aprobado':   'primary',
    'recibido':   'success',
    'cancelado':  'secondary',
}


# ── Helper ─────────────────────────────────────────────────────────

def get_db():
    """Crea y retorna una instancia de Database con la conexión MySQL activa."""
    return Database(mysql)


# ════════════════════════════════════════════════════════════════════
# DASHBOARD
# ════════════════════════════════════════════════════════════════════

@main.route('/')
def index():
    """
    Muestra el dashboard principal con:
    - Conteo de órdenes por estado
    - Total de proveedores y productos registrados
    - Las últimas 5 órdenes de compra
    """
    db           = get_db()
    orden_model  = OrdenCompraModel(db)
    prov_model   = ProveedorModel(db)
    prod_model   = ProductoModel(db)
    try:
        stats        = orden_model.get_stats()
        total_provs  = len(prov_model.get_all())
        total_prods  = len(prod_model.get_all())
        ultimas      = orden_model.get_all()[:5]  # Solo las 5 más recientes
        return render_template(
            'index.html',
            stats=stats,
            total_provs=total_provs,
            total_prods=total_prods,
            ultimas=ultimas,
            badge=BADGE_ESTADO
        )
    except Exception as e:
        logger.error(f"index error: {e}")
        abort(500)


# ════════════════════════════════════════════════════════════════════
# MONITOREO / HEALTH CHECK
# ════════════════════════════════════════════════════════════════════

@main.route('/health')
def health():
    """
    Endpoint de salud para el monitoreo del entorno (liveness + readiness).

    Verifica que la aplicación responde y que la base de datos es accesible.
    Devuelve estado 200 si todo está operativo, o 503 si la base de datos no
    responde. Pensado para ser consultado por herramientas de monitoreo o de
    verificación posterior al despliegue (health check).
    """
    db_ok = True
    try:
        get_db().query_one("SELECT 1 AS ok")
    except Exception as e:
        logger.error(f"health check DB error: {e}")
        db_ok = False
    estado = "ok" if db_ok else "degraded"
    codigo = 200 if db_ok else 503
    return jsonify(status=estado,
                   database="ok" if db_ok else "unavailable"), codigo


# ════════════════════════════════════════════════════════════════════
# PROVEEDORES
# ════════════════════════════════════════════════════════════════════

@main.route('/proveedores/')
def proveedores_lista():
    """
    Lista todos los proveedores con soporte de búsqueda y filtro por estado.
    Parámetros GET: search (texto), estado (0 o 1).
    """
    db     = get_db()
    model  = ProveedorModel(db)
    search = request.args.get('search', '').strip()
    estado = request.args.get('estado', '')
    try:
        # Convertir estado a entero solo si viene '0' o '1'
        estado_val  = int(estado) if estado in ('0', '1') else None
        proveedores = model.get_all(search=search or None, estado=estado_val)
        return render_template('proveedores/lista.html',
                               proveedores=proveedores, search=search, estado=estado)
    except Exception as e:
        logger.error(f"proveedores_lista error: {e}")
        flash('Error al cargar los proveedores.', 'danger')
        return render_template('proveedores/lista.html', proveedores=[], search='', estado='')


@main.route('/proveedores/nuevo', methods=['GET', 'POST'])
def proveedores_nuevo():
    """
    GET : Muestra el formulario para crear un nuevo proveedor.
    POST: Valida los datos, verifica unicidad de RUC e inserta en la BD.
    """
    db    = get_db()
    model = ProveedorModel(db)
    if request.method == 'POST':
        try:
            # Verificar que el RUC no esté ya registrado
            if model.ruc_exists(request.form.get('ruc', '')):
                raise ValueError("Ya existe un proveedor con ese RUC.")
            model.create(request.form)
            flash('Proveedor registrado exitosamente.', 'success')
            return redirect(url_for('main.proveedores_lista'))
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            logger.error(f"proveedores_nuevo POST error: {e}")
            flash('Error inesperado al registrar el proveedor.', 'danger')
    return render_template('proveedores/form.html', proveedor=None, titulo='Nuevo Proveedor')


@main.route('/proveedores/<int:proveedor_id>')
def proveedores_detalle(proveedor_id):
    """
    Muestra el detalle de un proveedor junto con sus productos asociados.
    Retorna 404 si el proveedor no existe.
    """
    db    = get_db()
    model = ProveedorModel(db)
    try:
        proveedor = model.get_by_id(proveedor_id)
        if not proveedor:
            abort(404)
        prod_model = ProductoModel(db)
        productos  = prod_model.get_all(proveedor_id=proveedor_id)
        return render_template('proveedores/detalle.html',
                               proveedor=proveedor, productos=productos)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"proveedores_detalle error: {e}")
        abort(500)


@main.route('/proveedores/<int:proveedor_id>/editar', methods=['GET', 'POST'])
def proveedores_editar(proveedor_id):
    """
    GET : Muestra el formulario de edición con los datos actuales del proveedor.
    POST: Valida, verifica que el RUC no esté duplicado en otro registro, y actualiza.
    """
    db    = get_db()
    model = ProveedorModel(db)
    try:
        proveedor = model.get_by_id(proveedor_id)
        if not proveedor:
            abort(404)
    except HTTPException:
        raise
    except Exception:
        abort(500)

    if request.method == 'POST':
        try:
            ruc = request.form.get('ruc', '')
            # exclude_id evita falso positivo al comparar el proveedor consigo mismo
            if model.ruc_exists(ruc, exclude_id=proveedor_id):
                raise ValueError("Ya existe otro proveedor con ese RUC.")
            model.update(proveedor_id, request.form)
            flash('Proveedor actualizado correctamente.', 'success')
            return redirect(url_for('main.proveedores_detalle', proveedor_id=proveedor_id))
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            logger.error(f"proveedores_editar POST error: {e}")
            flash('Error inesperado al actualizar el proveedor.', 'danger')
        # Si hubo error, mantener los datos ingresados en el formulario
        proveedor = request.form
    return render_template('proveedores/form.html',
                           proveedor=proveedor, titulo='Editar Proveedor')


@main.route('/proveedores/<int:proveedor_id>/eliminar', methods=['POST'])
def proveedores_eliminar(proveedor_id):
    """
    Elimina un proveedor. Solo acepta POST para evitar eliminaciones accidentales por GET.
    El modelo valida que no tenga productos u órdenes asociadas antes de eliminar.
    """
    db    = get_db()
    model = ProveedorModel(db)
    try:
        model.delete(proveedor_id)
        flash('Proveedor eliminado correctamente.', 'success')
    except ValueError as e:
        flash(str(e), 'danger')
    except Exception as e:
        logger.error(f"proveedores_eliminar error: {e}")
        flash('Error inesperado al eliminar el proveedor.', 'danger')
    return redirect(url_for('main.proveedores_lista'))


# ════════════════════════════════════════════════════════════════════
# PRODUCTOS
# ════════════════════════════════════════════════════════════════════

@main.route('/productos/')
def productos_lista():
    """
    Lista todos los productos con soporte de búsqueda y filtros.
    Parámetros GET: search (texto), categoria, proveedor_id.
    """
    db         = get_db()
    model      = ProductoModel(db)
    prov_model = ProveedorModel(db)
    search      = request.args.get('search', '').strip()
    categoria   = request.args.get('categoria', '').strip()
    proveedor_f = request.args.get('proveedor_id', '').strip()
    try:
        productos   = model.get_all(
            search=search or None,
            categoria=categoria or None,
            proveedor_id=int(proveedor_f) if proveedor_f else None
        )
        categorias  = model.get_categorias()   # Para poblar el selector de categorías
        proveedores = prov_model.get_activos()  # Para poblar el selector de proveedores
        return render_template('productos/lista.html',
                               productos=productos, categorias=categorias,
                               proveedores=proveedores, search=search,
                               categoria=categoria, proveedor_f=proveedor_f)
    except Exception as e:
        logger.error(f"productos_lista error: {e}")
        flash('Error al cargar los productos.', 'danger')
        return render_template('productos/lista.html',
                               productos=[], categorias=[], proveedores=[],
                               search='', categoria='', proveedor_f='')


@main.route('/productos/nuevo', methods=['GET', 'POST'])
def productos_nuevo():
    """
    GET : Muestra el formulario para crear un nuevo producto.
    POST: Valida los datos, verifica unicidad de código e inserta en la BD.
    """
    db         = get_db()
    model      = ProductoModel(db)
    prov_model = ProveedorModel(db)
    if request.method == 'POST':
        try:
            # Verificar que el código de producto no esté ya registrado
            if model.codigo_exists(request.form.get('codigo', '')):
                raise ValueError("Ya existe un producto con ese código.")
            model.create(request.form)
            flash('Producto registrado exitosamente.', 'success')
            return redirect(url_for('main.productos_lista'))
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            logger.error(f"productos_nuevo POST error: {e}")
            flash('Error inesperado al registrar el producto.', 'danger')
    proveedores = prov_model.get_activos()
    return render_template('productos/form.html',
                           producto=None, proveedores=proveedores, titulo='Nuevo Producto')


@main.route('/productos/<int:producto_id>')
def productos_detalle(producto_id):
    """
    Muestra el detalle de un producto incluyendo precio y stock actual.
    Retorna 404 si el producto no existe.
    """
    db    = get_db()
    model = ProductoModel(db)
    try:
        producto = model.get_by_id(producto_id)
        if not producto:
            abort(404)
        return render_template('productos/detalle.html', producto=producto)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"productos_detalle error: {e}")
        abort(500)


@main.route('/productos/<int:producto_id>/editar', methods=['GET', 'POST'])
def productos_editar(producto_id):
    """
    GET : Muestra el formulario de edición con los datos actuales del producto.
    POST: Valida, verifica que el código no esté duplicado en otro registro, y actualiza.
    """
    db         = get_db()
    model      = ProductoModel(db)
    prov_model = ProveedorModel(db)
    try:
        producto = model.get_by_id(producto_id)
        if not producto:
            abort(404)
    except HTTPException:
        raise
    except Exception:
        abort(500)

    if request.method == 'POST':
        try:
            codigo = request.form.get('codigo', '')
            # exclude_id evita falso positivo al comparar el producto consigo mismo
            if model.codigo_exists(codigo, exclude_id=producto_id):
                raise ValueError("Ya existe otro producto con ese código.")
            model.update(producto_id, request.form)
            flash('Producto actualizado correctamente.', 'success')
            return redirect(url_for('main.productos_detalle', producto_id=producto_id))
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            logger.error(f"productos_editar POST error: {e}")
            flash('Error inesperado al actualizar el producto.', 'danger')
        # Si hubo error, mantener los datos ingresados en el formulario
        producto = request.form
    proveedores = prov_model.get_activos()
    return render_template('productos/form.html',
                           producto=producto, proveedores=proveedores,
                           titulo='Editar Producto')


@main.route('/productos/<int:producto_id>/eliminar', methods=['POST'])
def productos_eliminar(producto_id):
    """
    Elimina un producto. Solo acepta POST para evitar eliminaciones accidentales por GET.
    El modelo valida que no esté en ninguna orden de compra antes de eliminar.
    """
    db    = get_db()
    model = ProductoModel(db)
    try:
        model.delete(producto_id)
        flash('Producto eliminado correctamente.', 'success')
    except ValueError as e:
        flash(str(e), 'danger')
    except Exception as e:
        logger.error(f"productos_eliminar error: {e}")
        flash('Error inesperado al eliminar el producto.', 'danger')
    return redirect(url_for('main.productos_lista'))


# ════════════════════════════════════════════════════════════════════
# ÓRDENES DE COMPRA
# ════════════════════════════════════════════════════════════════════

@main.route('/ordenes/')
def ordenes_lista():
    """
    Lista todas las órdenes de compra con soporte de filtros.
    Parámetros GET: estado, fecha_desde, fecha_hasta, search.
    """
    db    = get_db()
    model = OrdenCompraModel(db)
    estado      = request.args.get('estado', '').strip()
    fecha_desde = request.args.get('fecha_desde', '').strip()
    fecha_hasta = request.args.get('fecha_hasta', '').strip()
    search      = request.args.get('search', '').strip()
    try:
        ordenes = model.get_all(
            estado=estado or None,
            fecha_desde=fecha_desde or None,
            fecha_hasta=fecha_hasta or None,
            search=search or None
        )
        return render_template('ordenes/lista.html',
                               ordenes=ordenes, badge=BADGE_ESTADO,
                               estado=estado, fecha_desde=fecha_desde,
                               fecha_hasta=fecha_hasta, search=search)
    except Exception as e:
        logger.error(f"ordenes_lista error: {e}")
        flash('Error al cargar las órdenes.', 'danger')
        return render_template('ordenes/lista.html',
                               ordenes=[], badge=BADGE_ESTADO,
                               estado='', fecha_desde='', fecha_hasta='', search='')


@main.route('/ordenes/nueva', methods=['GET', 'POST'])
def ordenes_nueva():
    """
    GET : Muestra el formulario para crear una nueva orden.
           Pre-rellena el número de orden y la fecha de hoy.
    POST: Lee las líneas de detalle como listas (producto_id[], cantidad[], precio_unitario[])
           y llama al modelo para crear la orden con todas sus líneas en una transacción.
    """
    db         = get_db()
    model      = OrdenCompraModel(db)
    prov_model = ProveedorModel(db)
    prod_model = ProductoModel(db)

    if request.method == 'POST':
        try:
            header  = request.form
            # Los productos del formulario vienen como listas con el sufijo []
            detalle = {
                'producto_id':     request.form.getlist('producto_id[]'),
                'cantidad':        request.form.getlist('cantidad[]'),
                'precio_unitario': request.form.getlist('precio_unitario[]'),
            }
            model.create(header, detalle)
            flash('Orden de compra creada exitosamente.', 'success')
            return redirect(url_for('main.ordenes_lista'))
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            logger.error(f"ordenes_nueva POST error: {e}")
            flash('Error inesperado al crear la orden.', 'danger')

    proveedores  = prov_model.get_activos()
    productos    = prod_model.get_activos()
    numero_suger = model.generar_numero_orden()  # Número sugerido automáticamente
    hoy          = date.today().isoformat()
    return render_template('ordenes/form.html',
                           orden=None, detalle=[],
                           proveedores=proveedores, productos=productos,
                           numero_suger=numero_suger, hoy=hoy,
                           titulo='Nueva Orden de Compra')


@main.route('/ordenes/<int:orden_id>')
def ordenes_detalle(orden_id):
    """
    Muestra el detalle completo de una orden incluyendo todas sus líneas de productos.
    Retorna 404 si la orden no existe.
    """
    db    = get_db()
    model = OrdenCompraModel(db)
    try:
        orden   = model.get_by_id(orden_id)
        if not orden:
            abort(404)
        detalle = model.get_detalle(orden_id)
        return render_template('ordenes/detalle.html',
                               orden=orden, detalle=detalle, badge=BADGE_ESTADO)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"ordenes_detalle error: {e}")
        abort(500)


@main.route('/ordenes/<int:orden_id>/editar', methods=['GET', 'POST'])
def ordenes_editar(orden_id):
    """
    GET : Muestra el formulario de edición con los datos actuales de la orden.
           Solo permite editar si el estado es 'pendiente'.
    POST: Actualiza la cabecera y el detalle en una transacción.
    """
    db         = get_db()
    model      = OrdenCompraModel(db)
    prov_model = ProveedorModel(db)
    prod_model = ProductoModel(db)

    try:
        orden = model.get_by_id(orden_id)
        if not orden:
            abort(404)
        # Redirigir si la orden ya no es editable
        if orden['estado'] != 'pendiente':
            flash("Solo se pueden editar órdenes en estado 'pendiente'.", 'warning')
            return redirect(url_for('main.ordenes_detalle', orden_id=orden_id))
    except HTTPException:
        raise
    except Exception:
        abort(500)

    if request.method == 'POST':
        try:
            detalle = {
                'producto_id':     request.form.getlist('producto_id[]'),
                'cantidad':        request.form.getlist('cantidad[]'),
                'precio_unitario': request.form.getlist('precio_unitario[]'),
            }
            model.update(orden_id, request.form, detalle)
            flash('Orden de compra actualizada correctamente.', 'success')
            return redirect(url_for('main.ordenes_detalle', orden_id=orden_id))
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            logger.error(f"ordenes_editar POST error: {e}")
            flash('Error inesperado al actualizar la orden.', 'danger')

    proveedores = prov_model.get_activos()
    productos   = prod_model.get_activos()
    detalle     = model.get_detalle(orden_id)
    hoy         = date.today().isoformat()
    return render_template('ordenes/form.html',
                           orden=orden, detalle=detalle,
                           proveedores=proveedores, productos=productos,
                           numero_suger=orden['numero_orden'], hoy=hoy,
                           titulo='Editar Orden de Compra')


@main.route('/ordenes/<int:orden_id>/aprobar', methods=['POST'])
def ordenes_aprobar(orden_id):
    """
    Aprueba una orden de compra. Solo acepta POST.
    Transición válida: pendiente → aprobado.
    """
    db    = get_db()
    model = OrdenCompraModel(db)
    try:
        model.aprobar(orden_id)
        flash('Orden aprobada correctamente.', 'success')
    except ValueError as e:
        flash(str(e), 'danger')
    except Exception as e:
        logger.error(f"ordenes_aprobar error: {e}")
        flash('Error inesperado al aprobar la orden.', 'danger')
    return redirect(url_for('main.ordenes_detalle', orden_id=orden_id))


@main.route('/ordenes/<int:orden_id>/cancelar', methods=['POST'])
def ordenes_cancelar(orden_id):
    """
    Cancela una orden de compra. Solo acepta POST.
    Transición válida: pendiente → cancelado, aprobado → cancelado.
    """
    db    = get_db()
    model = OrdenCompraModel(db)
    try:
        model.cancelar(orden_id)
        flash('Orden cancelada.', 'warning')
    except ValueError as e:
        flash(str(e), 'danger')
    except Exception as e:
        logger.error(f"ordenes_cancelar error: {e}")
        flash('Error inesperado al cancelar la orden.', 'danger')
    return redirect(url_for('main.ordenes_detalle', orden_id=orden_id))


@main.route('/ordenes/<int:orden_id>/eliminar', methods=['POST'])
def ordenes_eliminar(orden_id):
    """
    Elimina permanentemente una orden. Solo acepta POST.
    Solo se permite si la orden está en estado 'pendiente' o 'cancelado'.
    """
    db    = get_db()
    model = OrdenCompraModel(db)
    try:
        model.delete(orden_id)
        flash('Orden eliminada correctamente.', 'success')
    except ValueError as e:
        flash(str(e), 'danger')
    except Exception as e:
        logger.error(f"ordenes_eliminar error: {e}")
        flash('Error inesperado al eliminar la orden.', 'danger')
    return redirect(url_for('main.ordenes_lista'))


@main.route('/ordenes/<int:orden_id>/recibir', methods=['GET', 'POST'])
def ordenes_recibir(orden_id):
    """
    GET : Muestra el formulario de recepción con el resumen de productos a recibir.
           Solo permite registrar si la orden está en estado 'aprobado'.
    POST: Registra la recepción, actualiza el stock de cada producto
           y cambia el estado de la orden a 'recibido', todo en una transacción.
    """
    db          = get_db()
    orden_model = OrdenCompraModel(db)
    rec_model   = RecepcionModel(db)

    try:
        orden = orden_model.get_by_id(orden_id)
        if not orden:
            abort(404)
        # Solo se pueden recibir órdenes aprobadas
        if orden['estado'] != 'aprobado':
            flash("Solo se pueden recibir órdenes en estado 'aprobado'.", 'warning')
            return redirect(url_for('main.ordenes_detalle', orden_id=orden_id))
        detalle = orden_model.get_detalle(orden_id)
    except HTTPException:
        raise
    except Exception:
        abort(500)

    if request.method == 'POST':
        try:
            # Pasar el orden_id junto con los datos del formulario al modelo
            rec_model.registrar(
                {**request.form, 'orden_id': orden_id},
                detalle
            )
            flash('Recepción de mercadería registrada. Stock actualizado.', 'success')
            return redirect(url_for('main.ordenes_detalle', orden_id=orden_id))
        except ValueError as e:
            flash(str(e), 'danger')
        except Exception as e:
            logger.error(f"ordenes_recibir POST error: {e}")
            flash('Error inesperado al registrar la recepción.', 'danger')

    hoy = date.today().isoformat()
    return render_template('recepciones/form.html',
                           orden=orden, detalle=detalle, hoy=hoy)


# ════════════════════════════════════════════════════════════════════
# RECEPCIONES
# ════════════════════════════════════════════════════════════════════

@main.route('/recepciones/')
def recepciones_lista():
    """
    Lista todas las recepciones de mercadería registradas,
    ordenadas por fecha de creación descendente.
    """
    db    = get_db()
    model = RecepcionModel(db)
    try:
        recepciones = model.get_all()
        return render_template('recepciones/lista.html', recepciones=recepciones)
    except Exception as e:
        logger.error(f"recepciones_lista error: {e}")
        flash('Error al cargar las recepciones.', 'danger')
        return render_template('recepciones/lista.html', recepciones=[])


@main.route('/recepciones/<int:recepcion_id>')
def recepciones_detalle(recepcion_id):
    """
    Muestra el detalle de una recepción junto con los productos recibidos
    (obtenidos del detalle de la orden asociada).
    Retorna 404 si la recepción no existe.
    """
    db    = get_db()
    model = RecepcionModel(db)
    try:
        recepcion = model.get_by_id(recepcion_id)
        if not recepcion:
            abort(404)
        # Obtener el detalle de la orden asociada para mostrar los productos recibidos
        orden_model = OrdenCompraModel(db)
        detalle     = orden_model.get_detalle(recepcion['orden_id'])
        return render_template('recepciones/detalle.html',
                               recepcion=recepcion, detalle=detalle)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"recepciones_detalle error: {e}")
        abort(500)
