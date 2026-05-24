"""
models.py — Capa de acceso a datos (Data Access Layer).

Cada clase de modelo recibe un objeto `Database` como dependencia
(inyección de dependencias), lo que facilita el uso de mocks en pruebas
unitarias sin necesidad de una base de datos real.

Clases principales:
    - Database        : Wrapper de la conexión MySQL (inyectable)
    - ProveedorModel  : Operaciones CRUD sobre la tabla proveedores
    - ProductoModel   : Operaciones CRUD sobre la tabla productos
    - OrdenCompraModel: Operaciones CRUD y flujo de estados de órdenes
    - RecepcionModel  : Registro de recepciones de mercadería
"""

import logging
import MySQLdb.cursors
from datetime import date, datetime

# Logger del módulo para trazabilidad de errores
logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────
# Capa de infraestructura: wrapper de la conexión MySQL
# ──────────────────────────────────────────────────────────────────

class Database:
    """
    Abstracción sobre la conexión MySQL de Flask-MySQLdb.

    Centraliza la creación de cursores y el manejo de commits,
    facilitando la inyección de dependencias y el mocking en tests.
    """

    def __init__(self, mysql):
        """Recibe la instancia mysql de Flask-MySQLdb."""
        self._mysql = mysql

    def _cursor(self, dictionary=True):
        """Crea un cursor. Si dictionary=True devuelve filas como dicts."""
        if dictionary:
            return self._mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        return self._mysql.connection.cursor()

    def query(self, sql, params=None):
        """Ejecuta una consulta SELECT y devuelve todas las filas como lista de dicts."""
        cur = self._cursor()
        cur.execute(sql, params or ())
        rows = cur.fetchall()
        cur.close()
        return rows

    def query_one(self, sql, params=None):
        """Ejecuta SELECT y devuelve solo la primera fila como dict, o None si no hay resultado."""
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql, params=None):
        """
        Ejecuta INSERT, UPDATE o DELETE con autocommit activado.
        Devuelve el lastrowid (útil para INSERT).
        """
        cur = self._cursor(dictionary=False)
        cur.execute(sql, params or ())
        self._mysql.connection.commit()
        lastrowid = cur.lastrowid
        cur.close()
        return lastrowid

    def execute_transaction(self, operations):
        """
        Ejecuta una lista de (sql, params) dentro de una transacción atómica.
        Si alguna operación falla, hace rollback automático y relanza la excepción.
        Devuelve una lista con el lastrowid de cada operación ejecutada.
        """
        con = self._mysql.connection
        con.autocommit(False)  # Desactivar autocommit para la transacción
        cur = self._cursor(dictionary=False)
        results = []
        try:
            for sql, params in operations:
                cur.execute(sql, params or ())
                results.append(cur.lastrowid)
            con.commit()
        except Exception:
            con.rollback()  # Revertir todos los cambios si algo falla
            raise
        finally:
            cur.close()
            con.autocommit(True)  # Restaurar autocommit al estado original
        return results


# ──────────────────────────────────────────────────────────────────
# Utilidades de validación (funciones auxiliares internas)
# ──────────────────────────────────────────────────────────────────

def _required(value, nombre):
    """Verifica que un campo no esté vacío. Lanza ValueError si está vacío."""
    if value is None or str(value).strip() == '':
        raise ValueError(f"El campo '{nombre}' es obligatorio.")
    return str(value).strip()


def _min_length(value, nombre, minlen):
    """Verifica que un campo tenga al menos minlen caracteres."""
    if len(str(value).strip()) < minlen:
        raise ValueError(f"El campo '{nombre}' debe tener al menos {minlen} caracteres.")
    return str(value).strip()


def _requires_letter(value, nombre):
    """Verifica que un campo contenga al menos una letra del alfabeto."""
    import re
    if not re.search(r'[a-zA-ZáéíóúÁÉÍÓÚñÑüÜ]', str(value)):
        raise ValueError(f"El campo '{nombre}' debe contener al menos una letra.")
    return str(value).strip()


def _positive_decimal(value, nombre):
    """Convierte a decimal y verifica que no sea negativo. Lanza ValueError si es inválido."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"El campo '{nombre}' debe ser un número.")
    if v < 0:
        raise ValueError(f"El campo '{nombre}' no puede ser negativo.")
    return round(v, 2)


def _positive_int(value, nombre):
    """Convierte a entero y verifica que no sea negativo. Lanza ValueError si es inválido."""
    try:
        v = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"El campo '{nombre}' debe ser un número entero.")
    if v < 0:
        raise ValueError(f"El campo '{nombre}' no puede ser negativo.")
    return v


def _validate_ruc(ruc):
    """Valida que el RUC tenga exactamente 11 dígitos numéricos."""
    ruc = str(ruc).strip()
    if not ruc.isdigit() or len(ruc) != 11:
        raise ValueError("El RUC debe tener exactamente 11 dígitos numéricos.")
    return ruc


def _validate_telefono(telefono):
    """
    Valida el teléfono: solo permite dígitos, +, - y espacios.
    Mínimo 7 caracteres, máximo 20. Campo opcional (puede estar vacío).
    """
    import re
    telefono = str(telefono).strip()
    if telefono == '':
        return telefono
    if len(telefono) < 7:
        raise ValueError("El teléfono debe tener al menos 7 caracteres.")
    if len(telefono) > 20:
        raise ValueError("El teléfono no puede exceder 20 caracteres.")
    if not re.match(r'^[\d\+\-\s]+$', telefono):
        raise ValueError("El teléfono solo puede contener números, +, - y espacios.")
    if not re.search(r'\d', telefono):
        raise ValueError("El teléfono debe contener al menos un número.")
    return telefono


def _validate_date(value, nombre):
    """Valida que el valor sea una fecha con formato YYYY-MM-DD y no sea futura."""
    value = str(value).strip()
    try:
        fecha = datetime.strptime(value, '%Y-%m-%d').date()
    except ValueError:
        raise ValueError(f"El campo '{nombre}' debe ser una fecha válida (YYYY-MM-DD).")
    if fecha > date.today():
        raise ValueError(f"El campo '{nombre}' no puede ser una fecha futura.")
    return value


# ──────────────────────────────────────────────────────────────────
# Modelo: Proveedor
# ──────────────────────────────────────────────────────────────────

class ProveedorModel:
    """Gestiona todas las operaciones de base de datos para la entidad Proveedor."""

    def __init__(self, db: Database):
        """Recibe la instancia Database como dependencia inyectada."""
        self.db = db

    def get_all(self, search=None, estado=None):
        """
        Retorna todos los proveedores ordenados por nombre.
        Permite filtrar por texto (nombre, RUC o email) y por estado (1=activo, 0=inactivo).
        """
        try:
            sql = "SELECT * FROM proveedores WHERE 1=1"
            params = []
            if search:
                # Búsqueda parcial en nombre, RUC y email simultáneamente
                sql += " AND (nombre LIKE %s OR ruc LIKE %s OR email LIKE %s)"
                params += [f'%{search}%', f'%{search}%', f'%{search}%']
            if estado is not None:
                sql += " AND estado = %s"
                params.append(estado)
            sql += " ORDER BY nombre ASC"
            return self.db.query(sql, params)
        except Exception as e:
            logger.error(f"ProveedorModel.get_all error: {e}")
            raise

    def get_by_id(self, proveedor_id):
        """Retorna un proveedor por su ID, o None si no existe."""
        try:
            return self.db.query_one(
                "SELECT * FROM proveedores WHERE id = %s", (proveedor_id,)
            )
        except Exception as e:
            logger.error(f"ProveedorModel.get_by_id error: {e}")
            raise

    def get_activos(self):
        """
        Retorna solo los proveedores con estado activo (estado=1).
        Usado para poblar los selectores en formularios de productos y órdenes.
        """
        try:
            return self.db.query(
                "SELECT id, nombre, ruc FROM proveedores WHERE estado = 1 ORDER BY nombre"
            )
        except Exception as e:
            logger.error(f"ProveedorModel.get_activos error: {e}")
            raise

    def validate(self, data):
        """
        Valida y normaliza los datos de un proveedor.
        Lanza ValueError con un mensaje descriptivo si algún campo es inválido.
        Retorna un dict con los datos limpios listos para insertar/actualizar.
        """
        nombre    = _requires_letter(_min_length(_required(data.get('nombre'), 'nombre'), 'nombre', 3), 'nombre')
        ruc       = _validate_ruc(data.get('ruc', ''))
        direccion = str(data.get('direccion', '') or '').strip()
        telefono  = _validate_telefono(data.get('telefono', '') or '')
        email     = str(data.get('email', '') or '').strip()
        estado    = int(data.get('estado', 1))
        if estado not in (0, 1):
            raise ValueError("El campo 'estado' debe ser 0 o 1.")
        if email:
            import re
            if not re.match(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$', email):
                raise ValueError("El email no tiene un formato válido (ej: nombre@dominio.com).")
        return dict(nombre=nombre, ruc=ruc, direccion=direccion,
                    telefono=telefono, email=email, estado=estado)

    def create(self, data):
        """
        Valida los datos e inserta un nuevo proveedor en la BD.
        Retorna el ID del proveedor creado.
        """
        try:
            d = self.validate(data)
            return self.db.execute(
                """INSERT INTO proveedores (nombre, ruc, direccion, telefono, email, estado)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (d['nombre'], d['ruc'], d['direccion'],
                 d['telefono'], d['email'], d['estado'])
            )
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"ProveedorModel.create error: {e}")
            raise

    def update(self, proveedor_id, data):
        """
        Valida los datos y actualiza un proveedor existente en la BD.
        No retorna valor; lanza excepción si falla.
        """
        try:
            d = self.validate(data)
            self.db.execute(
                """UPDATE proveedores
                   SET nombre=%s, ruc=%s, direccion=%s, telefono=%s, email=%s, estado=%s
                   WHERE id=%s""",
                (d['nombre'], d['ruc'], d['direccion'],
                 d['telefono'], d['email'], d['estado'], proveedor_id)
            )
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"ProveedorModel.update error: {e}")
            raise

    def delete(self, proveedor_id):
        """
        Elimina un proveedor de la BD.
        Lanza ValueError si el proveedor tiene productos u órdenes asociadas,
        ya que eliminarlo rompería la integridad referencial.
        """
        try:
            # Verificar que no tenga productos asociados
            en_uso = self.db.query_one(
                "SELECT COUNT(*) AS cnt FROM productos WHERE proveedor_id = %s",
                (proveedor_id,)
            )
            if en_uso and en_uso['cnt'] > 0:
                raise ValueError(
                    "No se puede eliminar: el proveedor tiene productos asociados."
                )
            # Verificar que no tenga órdenes de compra asociadas
            ordenes = self.db.query_one(
                "SELECT COUNT(*) AS cnt FROM ordenes_compra WHERE proveedor_id = %s",
                (proveedor_id,)
            )
            if ordenes and ordenes['cnt'] > 0:
                raise ValueError(
                    "No se puede eliminar: el proveedor tiene órdenes de compra asociadas."
                )
            self.db.execute("DELETE FROM proveedores WHERE id = %s", (proveedor_id,))
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"ProveedorModel.delete error: {e}")
            raise

    def ruc_exists(self, ruc, exclude_id=None):
        """
        Verifica si ya existe un proveedor con el RUC dado.
        exclude_id se usa al editar para ignorar el registro actual.
        Retorna True si existe duplicado, False si no.
        """
        try:
            if exclude_id:
                row = self.db.query_one(
                    "SELECT id FROM proveedores WHERE ruc=%s AND id != %s", (ruc, exclude_id)
                )
            else:
                row = self.db.query_one(
                    "SELECT id FROM proveedores WHERE ruc=%s", (ruc,)
                )
            return row is not None
        except Exception as e:
            logger.error(f"ProveedorModel.ruc_exists error: {e}")
            raise


# ──────────────────────────────────────────────────────────────────
# Modelo: Producto
# ──────────────────────────────────────────────────────────────────

class ProductoModel:
    """Gestiona todas las operaciones de base de datos para la entidad Producto."""

    def __init__(self, db: Database):
        """Recibe la instancia Database como dependencia inyectada."""
        self.db = db

    def get_all(self, search=None, categoria=None, proveedor_id=None):
        """
        Retorna todos los productos con JOIN al proveedor, ordenados por nombre.
        Permite filtrar por texto (nombre o código), categoría y proveedor.
        """
        try:
            sql = """SELECT p.*, pr.nombre AS nombre_proveedor
                     FROM productos p
                     LEFT JOIN proveedores pr ON p.proveedor_id = pr.id
                     WHERE 1=1"""
            params = []
            if search:
                sql += " AND (p.nombre LIKE %s OR p.codigo LIKE %s)"
                params += [f'%{search}%', f'%{search}%']
            if categoria:
                sql += " AND p.categoria = %s"
                params.append(categoria)
            if proveedor_id:
                sql += " AND p.proveedor_id = %s"
                params.append(proveedor_id)
            sql += " ORDER BY p.nombre ASC"
            return self.db.query(sql, params)
        except Exception as e:
            logger.error(f"ProductoModel.get_all error: {e}")
            raise

    def get_by_id(self, producto_id):
        """Retorna un producto por su ID incluyendo el nombre del proveedor, o None si no existe."""
        try:
            return self.db.query_one(
                """SELECT p.*, pr.nombre AS nombre_proveedor
                   FROM productos p
                   LEFT JOIN proveedores pr ON p.proveedor_id = pr.id
                   WHERE p.id = %s""",
                (producto_id,)
            )
        except Exception as e:
            logger.error(f"ProductoModel.get_by_id error: {e}")
            raise

    def get_activos(self):
        """
        Retorna los campos mínimos de productos activos para los selectores
        del formulario de órdenes de compra.
        """
        try:
            return self.db.query(
                """SELECT id, codigo, nombre, precio_compra, stock
                   FROM productos WHERE estado = 1 ORDER BY nombre"""
            )
        except Exception as e:
            logger.error(f"ProductoModel.get_activos error: {e}")
            raise

    def get_categorias(self):
        """Retorna la lista de categorías únicas registradas en productos."""
        try:
            rows = self.db.query(
                "SELECT DISTINCT categoria FROM productos WHERE categoria IS NOT NULL ORDER BY categoria"
            )
            return [r['categoria'] for r in rows if r['categoria']]
        except Exception as e:
            logger.error(f"ProductoModel.get_categorias error: {e}")
            raise

    def validate(self, data):
        """
        Valida y normaliza los datos de un producto.
        Lanza ValueError con un mensaje descriptivo si algún campo es inválido.
        Retorna un dict con los datos limpios listos para insertar/actualizar.
        """
        codigo        = _min_length(_required(data.get('codigo'), 'codigo'), 'codigo', 3)
        nombre        = _requires_letter(_min_length(_required(data.get('nombre'), 'nombre'), 'nombre', 3), 'nombre')
        descripcion   = str(data.get('descripcion', '') or '').strip()
        if len(descripcion) > 500:
            raise ValueError("La descripción no puede exceder 500 caracteres.")
        precio_compra = _positive_decimal(data.get('precio_compra', 0), 'precio_compra')
        if precio_compra <= 0:
            raise ValueError("El precio de compra debe ser mayor que cero.")
        stock         = _positive_int(data.get('stock', 0), 'stock')
        if stock > 999999:
            raise ValueError("El stock no puede ser mayor a 999,999 unidades.")
        categoria     = str(data.get('categoria', '') or '').strip()
        proveedor_id  = data.get('proveedor_id') or None
        if proveedor_id is not None:
            proveedor_id = int(proveedor_id)
        estado = int(data.get('estado', 1))
        if estado not in (0, 1):
            raise ValueError("El campo 'estado' debe ser 0 o 1.")
        return dict(codigo=codigo, nombre=nombre, descripcion=descripcion,
                    precio_compra=precio_compra, stock=stock, categoria=categoria,
                    proveedor_id=proveedor_id, estado=estado)

    def create(self, data):
        """
        Valida los datos e inserta un nuevo producto en la BD.
        Retorna el ID del producto creado.
        """
        try:
            d = self.validate(data)
            return self.db.execute(
                """INSERT INTO productos
                   (codigo, nombre, descripcion, precio_compra, stock, categoria, proveedor_id, estado)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (d['codigo'], d['nombre'], d['descripcion'], d['precio_compra'],
                 d['stock'], d['categoria'], d['proveedor_id'], d['estado'])
            )
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"ProductoModel.create error: {e}")
            raise

    def update(self, producto_id, data):
        """
        Valida los datos y actualiza un producto existente en la BD.
        No retorna valor; lanza excepción si falla.
        """
        try:
            d = self.validate(data)
            self.db.execute(
                """UPDATE productos
                   SET codigo=%s, nombre=%s, descripcion=%s, precio_compra=%s,
                       stock=%s, categoria=%s, proveedor_id=%s, estado=%s
                   WHERE id=%s""",
                (d['codigo'], d['nombre'], d['descripcion'], d['precio_compra'],
                 d['stock'], d['categoria'], d['proveedor_id'], d['estado'], producto_id)
            )
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"ProductoModel.update error: {e}")
            raise

    def delete(self, producto_id):
        """
        Elimina un producto de la BD.
        Lanza ValueError si el producto aparece en alguna línea de detalle de orden,
        para proteger la integridad referencial de los datos históricos.
        """
        try:
            # Verificar que el producto no esté en ninguna orden de compra
            en_detalle = self.db.query_one(
                "SELECT COUNT(*) AS cnt FROM detalle_orden WHERE producto_id = %s",
                (producto_id,)
            )
            if en_detalle and en_detalle['cnt'] > 0:
                raise ValueError(
                    "No se puede eliminar: el producto está en órdenes de compra."
                )
            self.db.execute("DELETE FROM productos WHERE id = %s", (producto_id,))
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"ProductoModel.delete error: {e}")
            raise

    def codigo_exists(self, codigo, exclude_id=None):
        """
        Verifica si ya existe un producto con el código dado.
        exclude_id se usa al editar para ignorar el registro actual.
        Retorna True si existe duplicado, False si no.
        """
        try:
            if exclude_id:
                row = self.db.query_one(
                    "SELECT id FROM productos WHERE codigo=%s AND id != %s", (codigo, exclude_id)
                )
            else:
                row = self.db.query_one(
                    "SELECT id FROM productos WHERE codigo=%s", (codigo,)
                )
            return row is not None
        except Exception as e:
            logger.error(f"ProductoModel.codigo_exists error: {e}")
            raise

    def update_stock(self, producto_id, cantidad):
        """
        Incrementa el stock del producto en la cantidad indicada.
        cantidad puede ser negativa para decrementar el stock.
        """
        try:
            self.db.execute(
                "UPDATE productos SET stock = stock + %s WHERE id = %s",
                (cantidad, producto_id)
            )
        except Exception as e:
            logger.error(f"ProductoModel.update_stock error: {e}")
            raise


# ──────────────────────────────────────────────────────────────────
# Modelo: Orden de Compra
# ──────────────────────────────────────────────────────────────────

# Estados permitidos en la tabla ordenes_compra
ESTADOS_VALIDOS = ('pendiente', 'aprobado', 'recibido', 'cancelado')


class OrdenCompraModel:
    """
    Gestiona las operaciones de base de datos para Órdenes de Compra.

    Flujo de estados permitido:
        pendiente → aprobado → recibido
        pendiente → cancelado
        aprobado  → cancelado
    """

    def __init__(self, db: Database):
        """Recibe la instancia Database como dependencia inyectada."""
        self.db = db

    def get_all(self, estado=None, fecha_desde=None, fecha_hasta=None, search=None):
        """
        Retorna todas las órdenes con JOIN al proveedor, ordenadas por fecha de creación DESC.
        Permite filtrar por estado, rango de fechas y texto (número de orden o proveedor).
        """
        try:
            sql = """SELECT o.*, p.nombre AS nombre_proveedor
                     FROM ordenes_compra o
                     JOIN proveedores p ON o.proveedor_id = p.id
                     WHERE 1=1"""
            params = []
            if estado:
                sql += " AND o.estado = %s"
                params.append(estado)
            if fecha_desde:
                sql += " AND o.fecha >= %s"
                params.append(fecha_desde)
            if fecha_hasta:
                sql += " AND o.fecha <= %s"
                params.append(fecha_hasta)
            if search:
                sql += " AND (o.numero_orden LIKE %s OR p.nombre LIKE %s)"
                params += [f'%{search}%', f'%{search}%']
            sql += " ORDER BY o.created_at DESC"
            return self.db.query(sql, params)
        except Exception as e:
            logger.error(f"OrdenCompraModel.get_all error: {e}")
            raise

    def get_by_id(self, orden_id):
        """Retorna una orden por su ID con el nombre del proveedor, o None si no existe."""
        try:
            return self.db.query_one(
                """SELECT o.*, p.nombre AS nombre_proveedor
                   FROM ordenes_compra o
                   JOIN proveedores p ON o.proveedor_id = p.id
                   WHERE o.id = %s""",
                (orden_id,)
            )
        except Exception as e:
            logger.error(f"OrdenCompraModel.get_by_id error: {e}")
            raise

    def get_detalle(self, orden_id):
        """
        Retorna las líneas de detalle de una orden (productos, cantidades, precios).
        Incluye nombre y código del producto para mostrar en las vistas.
        """
        try:
            return self.db.query(
                """SELECT d.*, p.nombre AS nombre_producto, p.codigo AS codigo_producto
                   FROM detalle_orden d
                   JOIN productos p ON d.producto_id = p.id
                   WHERE d.orden_id = %s""",
                (orden_id,)
            )
        except Exception as e:
            logger.error(f"OrdenCompraModel.get_detalle error: {e}")
            raise

    def generar_numero_orden(self):
        """
        Genera un número de orden único con formato OC-YYYYMMDD-NNN.
        El contador NNN se reinicia cada día y se incrementa por orden creada ese día.
        """
        try:
            hoy    = date.today()
            prefix = f"OC-{hoy.strftime('%Y%m%d')}-"
            # Contar cuántas órdenes ya existen con el prefijo de hoy
            row    = self.db.query_one(
                "SELECT COUNT(*) AS cnt FROM ordenes_compra WHERE numero_orden LIKE %s",
                (f"{prefix}%",)
            )
            n = (row['cnt'] + 1) if row else 1
            return f"{prefix}{n:03d}"
        except Exception as e:
            logger.error(f"OrdenCompraModel.generar_numero_orden error: {e}")
            raise

    def validate_header(self, data):
        """
        Valida los datos de cabecera de la orden (número, fecha, proveedor, observaciones).
        Lanza ValueError si algún campo obligatorio está vacío o es inválido.
        """
        numero_orden  = _required(data.get('numero_orden'), 'numero_orden')
        fecha         = _validate_date(data.get('fecha', ''), 'fecha')
        proveedor_id  = data.get('proveedor_id')
        if not proveedor_id:
            raise ValueError("Debe seleccionar un proveedor.")
        proveedor_id  = int(proveedor_id)
        observaciones = str(data.get('observaciones', '') or '').strip()
        if len(observaciones) > 500:
            raise ValueError("Las observaciones no pueden exceder 500 caracteres.")
        return dict(numero_orden=numero_orden, fecha=fecha,
                    proveedor_id=proveedor_id, observaciones=observaciones)

    def validate_detalle(self, producto_ids, cantidades, precios):
        """
        Valida y retorna la lista de líneas de detalle de la orden.
        Verifica que haya al menos un producto, que las cantidades y precios sean positivos,
        y que no haya productos duplicados en la misma orden.
        """
        if not producto_ids:
            raise ValueError("La orden debe tener al menos un producto.")
        items = []
        for pid, cant, precio in zip(producto_ids, cantidades, precios):
            if not pid:
                raise ValueError("Todos los productos deben estar seleccionados.")
            pid    = int(pid)
            cant   = _positive_int(cant, 'cantidad')
            precio = _positive_decimal(precio, 'precio_unitario')
            if cant == 0:
                raise ValueError("La cantidad debe ser mayor que cero.")
            if precio == 0:
                raise ValueError("El precio unitario debe ser mayor que cero.")
            items.append(dict(
                producto_id=pid,
                cantidad=cant,
                precio_unitario=precio,
                subtotal=round(cant * precio, 2)
            ))
        # Detectar productos duplicados en la misma orden
        pids = [i['producto_id'] for i in items]
        if len(pids) != len(set(pids)):
            raise ValueError("No puede agregar el mismo producto más de una vez.")
        return items

    def create(self, header_data, detalle_data):
        """
        Crea la orden y todas sus líneas de detalle dentro de una transacción atómica.
        Si alguna inserción falla, se revierte todo.
        Retorna el ID de la orden creada.
        """
        try:
            h = self.validate_header(header_data)
            # Verificar que el número de orden no esté ya registrado
            existente = self.db.query_one(
                "SELECT id FROM ordenes_compra WHERE numero_orden = %s", (h['numero_orden'],)
            )
            if existente:
                raise ValueError("Ya existe una orden con ese número de orden.")
            detalle = self.validate_detalle(
                detalle_data.get('producto_id', []),
                detalle_data.get('cantidad', []),
                detalle_data.get('precio_unitario', [])
            )
            # Calcular el total sumando los subtotales de cada línea
            total = sum(item['subtotal'] for item in detalle)

            # Ejecutar manualmente para poder pasar el orden_id a las líneas de detalle
            con = self.db._mysql.connection
            con.autocommit(False)
            cur = self.db._mysql.connection.cursor()
            try:
                # 1. Insertar la cabecera de la orden
                cur.execute(
                    """INSERT INTO ordenes_compra
                       (numero_orden, fecha, proveedor_id, estado, total, observaciones)
                       VALUES (%s, %s, %s, 'pendiente', %s, %s)""",
                    (h['numero_orden'], h['fecha'], h['proveedor_id'], total, h['observaciones'])
                )
                orden_id = cur.lastrowid  # ID generado para las líneas de detalle

                # 2. Insertar cada línea de detalle con el orden_id obtenido
                for item in detalle:
                    cur.execute(
                        """INSERT INTO detalle_orden
                           (orden_id, producto_id, cantidad, precio_unitario, subtotal)
                           VALUES (%s, %s, %s, %s, %s)""",
                        (orden_id, item['producto_id'], item['cantidad'],
                         item['precio_unitario'], item['subtotal'])
                    )
                con.commit()
            except Exception:
                con.rollback()
                raise
            finally:
                cur.close()
                con.autocommit(True)
            return orden_id
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"OrdenCompraModel.create error: {e}")
            raise

    def update(self, orden_id, header_data, detalle_data):
        """
        Actualiza la cabecera y el detalle de una orden dentro de una transacción.
        Solo permite editar órdenes en estado 'pendiente'.
        La estrategia es: eliminar el detalle existente y reinsertar las líneas nuevas.
        """
        try:
            orden = self.get_by_id(orden_id)
            if not orden:
                raise ValueError("Orden no encontrada.")
            if orden['estado'] != 'pendiente':
                raise ValueError("Solo se pueden editar órdenes en estado 'pendiente'.")

            h = self.validate_header(header_data)
            # Verificar que el nuevo número de orden no esté usado por otra orden
            existente = self.db.query_one(
                "SELECT id FROM ordenes_compra WHERE numero_orden = %s AND id != %s",
                (h['numero_orden'], orden_id)
            )
            if existente:
                raise ValueError("Ya existe otra orden con ese número de orden.")
            detalle = self.validate_detalle(
                detalle_data.get('producto_id', []),
                detalle_data.get('cantidad', []),
                detalle_data.get('precio_unitario', [])
            )
            total = sum(item['subtotal'] for item in detalle)

            con = self.db._mysql.connection
            con.autocommit(False)
            cur = con.cursor()
            try:
                # Actualizar cabecera
                cur.execute(
                    """UPDATE ordenes_compra
                       SET numero_orden=%s, fecha=%s, proveedor_id=%s, total=%s, observaciones=%s
                       WHERE id=%s""",
                    (h['numero_orden'], h['fecha'], h['proveedor_id'],
                     total, h['observaciones'], orden_id)
                )
                # Eliminar líneas de detalle anteriores y reinsertar las nuevas
                cur.execute("DELETE FROM detalle_orden WHERE orden_id = %s", (orden_id,))
                for item in detalle:
                    cur.execute(
                        """INSERT INTO detalle_orden
                           (orden_id, producto_id, cantidad, precio_unitario, subtotal)
                           VALUES (%s, %s, %s, %s, %s)""",
                        (orden_id, item['producto_id'], item['cantidad'],
                         item['precio_unitario'], item['subtotal'])
                    )
                con.commit()
            except Exception:
                con.rollback()
                raise
            finally:
                cur.close()
                con.autocommit(True)
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"OrdenCompraModel.update error: {e}")
            raise

    def cambiar_estado(self, orden_id, nuevo_estado, estados_permitidos):
        """
        Cambia el estado de la orden validando que la transición sea permitida.
        estados_permitidos es la lista de estados desde los cuales se puede hacer el cambio.
        """
        try:
            if nuevo_estado not in ESTADOS_VALIDOS:
                raise ValueError(f"Estado '{nuevo_estado}' no es válido.")
            orden = self.get_by_id(orden_id)
            if not orden:
                raise ValueError("Orden no encontrada.")
            if orden['estado'] not in estados_permitidos:
                raise ValueError(
                    f"No se puede cambiar a '{nuevo_estado}' desde el estado '{orden['estado']}'."
                )
            self.db.execute(
                "UPDATE ordenes_compra SET estado=%s WHERE id=%s",
                (nuevo_estado, orden_id)
            )
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"OrdenCompraModel.cambiar_estado error: {e}")
            raise

    def aprobar(self, orden_id):
        """Aprueba una orden: transición válida solo desde estado 'pendiente'."""
        self.cambiar_estado(orden_id, 'aprobado', ['pendiente'])

    def cancelar(self, orden_id):
        """Cancela una orden: transición válida desde 'pendiente' o 'aprobado'."""
        self.cambiar_estado(orden_id, 'cancelado', ['pendiente', 'aprobado'])

    def delete(self, orden_id):
        """
        Elimina una orden permanentemente.
        Solo se permite eliminar órdenes en estado 'pendiente' o 'cancelado'.
        El detalle se elimina en cascada por la FK con ON DELETE CASCADE.
        """
        try:
            orden = self.get_by_id(orden_id)
            if not orden:
                raise ValueError("Orden no encontrada.")
            if orden['estado'] not in ('pendiente', 'cancelado'):
                raise ValueError(
                    "Solo se pueden eliminar órdenes en estado 'pendiente' o 'cancelado'."
                )
            self.db.execute("DELETE FROM ordenes_compra WHERE id = %s", (orden_id,))
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"OrdenCompraModel.delete error: {e}")
            raise

    def get_stats(self):
        """
        Retorna un dict con el conteo de órdenes agrupado por estado.
        Usado para mostrar los resúmenes en el dashboard principal.
        Ejemplo: {'pendiente': 3, 'aprobado': 1, 'recibido': 5}
        """
        try:
            rows = self.db.query(
                "SELECT estado, COUNT(*) AS cnt FROM ordenes_compra GROUP BY estado"
            )
            return {r['estado']: r['cnt'] for r in rows}
        except Exception as e:
            logger.error(f"OrdenCompraModel.get_stats error: {e}")
            raise


# ──────────────────────────────────────────────────────────────────
# Modelo: Recepción de Mercadería
# ──────────────────────────────────────────────────────────────────

class RecepcionModel:
    """
    Gestiona el registro de recepciones de mercadería.

    Al registrar una recepción se ejecutan 3 operaciones en una sola transacción:
        1. Insertar el registro en la tabla recepciones
        2. Actualizar el stock de cada producto recibido
        3. Cambiar el estado de la orden a 'recibido'
    """

    def __init__(self, db: Database):
        """Recibe la instancia Database como dependencia inyectada."""
        self.db = db

    def get_all(self):
        """
        Retorna todas las recepciones con datos de la orden y el proveedor,
        ordenadas por fecha de creación descendente.
        """
        try:
            return self.db.query(
                """SELECT r.*, o.numero_orden, p.nombre AS nombre_proveedor
                   FROM recepciones r
                   JOIN ordenes_compra o ON r.orden_id = o.id
                   JOIN proveedores p ON o.proveedor_id = p.id
                   ORDER BY r.created_at DESC"""
            )
        except Exception as e:
            logger.error(f"RecepcionModel.get_all error: {e}")
            raise

    def get_by_id(self, recepcion_id):
        """Retorna una recepción por su ID con datos de la orden y proveedor, o None si no existe."""
        try:
            return self.db.query_one(
                """SELECT r.*, o.numero_orden, p.nombre AS nombre_proveedor
                   FROM recepciones r
                   JOIN ordenes_compra o ON r.orden_id = o.id
                   JOIN proveedores p ON o.proveedor_id = p.id
                   WHERE r.id = %s""",
                (recepcion_id,)
            )
        except Exception as e:
            logger.error(f"RecepcionModel.get_by_id error: {e}")
            raise

    def validate(self, data):
        """
        Valida los datos del formulario de recepción.
        Lanza ValueError con mensaje descriptivo si algún campo es inválido.
        Retorna un dict con los datos limpios.
        """
        orden_id        = data.get('orden_id')
        if not orden_id:
            raise ValueError("Se requiere una orden de compra.")
        orden_id        = int(orden_id)
        fecha_recepcion = _validate_date(data.get('fecha_recepcion', ''), 'fecha_recepcion')
        observaciones   = str(data.get('observaciones', '') or '').strip()
        if len(observaciones) > 500:
            raise ValueError("Las observaciones no pueden exceder 500 caracteres.")
        usuario         = _min_length(_required(data.get('usuario'), 'usuario'), 'usuario', 3)
        if len(usuario) > 50:
            raise ValueError("El campo 'usuario' no puede exceder 50 caracteres.")
        return dict(orden_id=orden_id, fecha_recepcion=fecha_recepcion,
                    observaciones=observaciones, usuario=usuario)

    def registrar(self, data, detalle_orden):
        """
        Registra la recepción de mercadería en una transacción atómica que:
            1. Inserta el registro de recepción
            2. Actualiza el stock de cada producto según las cantidades de la orden
            3. Cambia el estado de la orden a 'recibido'

        detalle_orden: lista de dicts con 'producto_id' y 'cantidad' de cada línea.
        Retorna el ID de la recepción creada.
        """
        try:
            d = self.validate(data)

            # Verificar que la orden esté en estado aprobado antes de registrar
            orden = self.db.query_one(
                "SELECT estado FROM ordenes_compra WHERE id = %s", (d['orden_id'],)
            )
            if not orden:
                raise ValueError("La orden de compra no existe.")
            if orden['estado'] != 'aprobado':
                raise ValueError(
                    f"Solo se puede recibir una orden en estado 'aprobado'. "
                    f"Estado actual: '{orden['estado']}'."
                )

            con = self.db._mysql.connection
            con.autocommit(False)
            cur = con.cursor()
            try:
                # Paso 1: Insertar el registro de recepción
                cur.execute(
                    """INSERT INTO recepciones (orden_id, fecha_recepcion, observaciones, usuario)
                       VALUES (%s, %s, %s, %s)""",
                    (d['orden_id'], d['fecha_recepcion'], d['observaciones'], d['usuario'])
                )
                # Capturar el ID antes de los UPDATEs (que sobrescribirían lastrowid)
                recepcion_id = cur.lastrowid

                # Paso 2: Incrementar el stock de cada producto recibido
                for item in detalle_orden:
                    cur.execute(
                        "UPDATE productos SET stock = stock + %s WHERE id = %s",
                        (item['cantidad'], item['producto_id'])
                    )

                # Paso 3: Marcar la orden como recibida
                cur.execute(
                    "UPDATE ordenes_compra SET estado='recibido' WHERE id=%s",
                    (d['orden_id'],)
                )
                con.commit()
                return recepcion_id
            except Exception:
                con.rollback()  # Revertir si algún paso falla
                raise
            finally:
                cur.close()
                con.autocommit(True)
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"RecepcionModel.registrar error: {e}")
            raise
