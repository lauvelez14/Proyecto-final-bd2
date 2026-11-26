from flask import Blueprint, jsonify, request
import mysql.connector
from config import get_db_connection

ventas_bp = Blueprint('ventas', __name__, url_prefix='/api/ventas')

ESTADOS_VENTA_VALIDOS = ['Pendiente', 'Pagado', 'Anulado', 'Enviado', 'Por Pagar']

@ventas_bp.route('/', methods=['GET'])
def obtener_ventas():
    """
    Lista las ventas registradas con datos del cliente (tercero) y del usuario responsable.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT v.id_venta,
               v.fecha_venta,
               v.total_venta,
               v.estado_venta,
               v.usuarios_id_usuario,
               v.tercero_id_tercero,
               u.nombre AS nombre_usuario,
               t.nombre AS nombre_tercero,
               t.contacto AS contacto_tercero
        FROM ventas v
        LEFT JOIN usuarios u ON v.usuarios_id_usuario = u.id_usuario
        LEFT JOIN terceros t ON v.tercero_id_tercero = t.id_tercero
        ORDER BY v.id_venta DESC;
        """
        cursor.execute(sql)
        ventas = cursor.fetchall()
        return jsonify(ventas), 200
    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "codigo": err.errno, "sqlstate": err.sqlstate}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@ventas_bp.route('/<int:id_venta>', methods=['GET'])
def obtener_venta_completa(id_venta):
    """
    Retorna la cabecera de la venta junto a su lista de productos en detalle.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql_cabecera = """
        SELECT v.id_venta,
               v.fecha_venta,
               v.total_venta,
               v.estado_venta,
               v.usuarios_id_usuario,
               v.tercero_id_tercero,
               u.nombre AS nombre_usuario,
               t.nombre AS nombre_tercero,
               t.correo AS correo_tercero,
               t.contacto AS contacto_tercero
        FROM ventas v
        LEFT JOIN usuarios u ON v.usuarios_id_usuario = u.id_usuario
        LEFT JOIN terceros t ON v.tercero_id_tercero = t.id_tercero
        WHERE v.id_venta = %s;
        """
        cursor.execute(sql_cabecera, (id_venta,))
        cabecera = cursor.fetchone()

        if not cabecera:
            return jsonify({"error": f"Venta {id_venta} no encontrada."}), 404

        sql_detalles = """
        SELECT dv.id_detalle_venta,
               dv.id_producto,
               prod.nombre AS nombre_producto,
               dv.cantidad,
               dv.precioUnitario,
               dv.subtotal,
               dv.porcentaje_iva,
               dv.total_venta AS total_linea
        FROM detalleventa dv
        INNER JOIN productos prod ON dv.id_producto = prod.id_producto
        WHERE dv.id_venta = %s;
        """
        cursor.execute(sql_detalles, (id_venta,))
        cabecera['detalles'] = cursor.fetchall()
        return jsonify(cabecera), 200

    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "codigo": err.errno, "sqlstate": err.sqlstate}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@ventas_bp.route('/', methods=['POST'])
def crear_venta():
    """
    Trigger disparado en MySQL:
      1. ventas_BEFORE_INSERT: Valida que el cliente/tercero no esté inactivo (estado = 0).
      2. detalleventa_BEFORE_INSERT: Valida que producto esté activo, cantidad > 0, existencias suficientes en stock y precioUnitario >= precioCompra.
      3. detalleventa_AFTER_INSERT: Descuenta cantidad_stock en productos y suma total con IVA en ventas.
    Tarea por debajo: Inserta cabecera y detalles en una sola transacción atómica, delegando validaciones al motor relacional.
    Error / SQLSTATE:
      - SQLSTATE '45000': 'Operación denegada: No se puede registrar una venta a un cliente inactivo.'
      - SQLSTATE '45000': 'Existencias insuficientes para realizar la venta.'
      - SQLSTATE '45000': 'El precio de venta no puede ser menor al costo de compra.'
    """
    datos = request.get_json(silent=True) or {}
    id_tercero = datos.get('tercero_id_tercero') or datos.get('id_tercero')
    id_usuario = datos.get('usuarios_id_usuario') or datos.get('id_usuario')
    detalles = datos.get('detalles')
    estado = datos.get('estado_venta', 'Pendiente')

    if not id_tercero or not id_usuario or not isinstance(detalles, list) or len(detalles) == 0:
        return jsonify({"error": "Debe enviar tercero (cliente), usuario y al menos un detalle de producto."}), 400

    if estado not in ESTADOS_VENTA_VALIDOS:
        return jsonify({"error": f"Estado de venta inválido. Permitidos: {ESTADOS_VENTA_VALIDOS}"}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql_venta = """
        INSERT INTO ventas (id_usuario, id_tercero, estado_venta)
        VALUES (%s, %s, %s)
        """
        cursor.execute(sql_venta, (int(id_usuario), int(id_tercero), estado))
        id_venta_generado = cursor.lastrowid

        sql_detalle = """
        INSERT INTO detalleventa (id_venta, id_producto, cantidad, precioUnitario, porcentaje_iva)
        VALUES (%s, %s, %s, %s, %s)
        """
        for item in detalles:
            if not isinstance(item, dict):
                raise ValueError("Detalle de producto inválido.")
            id_producto = int(item['id_producto'])
            cantidad = int(item['cantidad'])
            precio = float(item.get('precioUnitario') if item.get('precioUnitario') is not None else item.get('precio_unitario', 0))
            iva = float(item.get('porcentaje_iva', 0.19))

            if cantidad <= 0 or precio <= 0 or iva < 0 or iva > 1:
                raise ValueError("Cantidad, precio unitario e IVA deben ser números positivos válidos.")

            cursor.execute(sql_detalle, (id_venta_generado, id_producto, cantidad, precio, iva))

        conn.commit()

        return jsonify({
            "mensaje": "Venta registrada con éxito.",
            "id_venta": id_venta_generado
        }), 201

    except mysql.connector.Error as err:
        if conn:
            conn.rollback()
        return jsonify({
            "error": err.msg,
            "error_db": err.msg,
            "codigo": err.errno,
            "sqlstate": err.sqlstate
        }), 400
    except (ValueError, KeyError, TypeError) as err:
        if conn:
            conn.rollback()
        return jsonify({"error": str(err)}), 400
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@ventas_bp.route('/<int:id_venta>/estado', methods=['PATCH', 'PUT'])
def cambiar_estado_venta(id_venta):
    """
    Trigger disparado en MySQL: ventas_BEFORE_UPDATE y ventas_AFTER_UPDATE.
    Tarea por debajo: BEFORE UPDATE impide alterar ventas que ya estén en 'Anulado'.
    AFTER UPDATE reingresa stock automáticamente si el estado cambia a 'Anulado'.
    Error / SQLSTATE: SQLSTATE '45000' con mensaje 'Error: Una venta anulada no puede volver a cambiarse de estado por seguridad contable.'
    """
    datos = request.get_json(silent=True) or {}
    nuevo_estado = datos.get('estado_venta')

    if not nuevo_estado:
        return jsonify({"error": "El campo 'estado_venta' es obligatorio."}), 400

    if nuevo_estado not in ESTADOS_VENTA_VALIDOS:
        return jsonify({"error": f"Estado inválido. Opciones permitidas: {ESTADOS_VENTA_VALIDOS}"}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_venta, estado_venta FROM ventas WHERE id_venta = %s", (id_venta,))
        venta_existente = cursor.fetchone()
        if not venta_existente:
            return jsonify({"error": f"Venta {id_venta} no encontrada."}), 404

        if venta_existente['estado_venta'] == nuevo_estado:
            return jsonify({
                "mensaje": f"La venta {id_venta} ya se encuentra en estado '{nuevo_estado}'."
            }), 200

        cursor.execute("UPDATE ventas SET estado_venta = %s WHERE id_venta = %s", (nuevo_estado, id_venta))
        conn.commit()

        return jsonify({
            "mensaje": f"Estado de la venta {id_venta} actualizado a '{nuevo_estado}' con éxito.",
            "estado_anterior": venta_existente['estado_venta'],
            "nuevo_estado": nuevo_estado
        }), 200

    except mysql.connector.Error as err:
        if conn:
            conn.rollback()
        return jsonify({
            "error": err.msg,
            "error_db": err.msg,
            "codigo": err.errno,
            "sqlstate": err.sqlstate
        }), 400
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@ventas_bp.route('/<int:id_venta>/anular', methods=['PUT'])
@ventas_bp.route('/<int:id_venta>', methods=['DELETE'])
def anular_venta(id_venta):
    """
    Trigger disparado en MySQL: ventas_BEFORE_UPDATE y ventas_AFTER_UPDATE.
    Tarea por debajo:
      1. BEFORE UPDATE valida que la venta NO se encuentre previamente en estado 'Anulado' para preservar la historia contable.
      2. El código Python NO calcula stock; únicamente ejecuta el UPDATE estado_venta = 'Anulado'.
      3. AFTER UPDATE recorre automáticamente los registros en detalleventa y suma de regreso las unidades vendidas a productos.cantidad_stock.
    Error / SQLSTATE:
      - SQLSTATE '45000': 'Error: Una venta anulada no puede volver a cambiarse de estado por seguridad contable.'
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # 1. Verificamos existencia
        cursor.execute("SELECT id_venta, estado_venta FROM ventas WHERE id_venta = %s", (id_venta,))
        venta = cursor.fetchone()
        if not venta:
            return jsonify({"error": f"Venta {id_venta} no encontrada."}), 404

        # 2. Ejecutamos la orden de anulación en SQL. Los triggers de MySQL asumen la validación y el recálculo
        cursor.execute("UPDATE ventas SET estado_venta = 'Anulado' WHERE id_venta = %s", (id_venta,))
        conn.commit()

        return jsonify({
            "mensaje": f"Venta {id_venta} anulada correctamente.",
            "id_venta": id_venta,
            "estado_anterior": venta['estado_venta'],
            "nuevo_estado": "Anulado"
        }), 200

    except mysql.connector.Error as err:
        if conn:
            conn.rollback()
        return jsonify({
            "error": err.msg,
            "error_db": err.msg,
            "codigo": err.errno,
            "sqlstate": err.sqlstate
        }), 400
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

