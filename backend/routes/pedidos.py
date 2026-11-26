from flask import Blueprint, jsonify, request
import mysql.connector
from config import get_db_connection

pedidos_bp = Blueprint('pedidos', __name__, url_prefix='/api/pedidos')

ESTADOS_PEDIDO_VALIDOS = ['Pendiente', 'Pagado', 'Anulado', 'Enviado', 'Por Pagar']

@pedidos_bp.route('/', methods=['GET'])
def obtener_pedidos():
    """
    Lista todos los pedidos de compra con joins a terceros (proveedores) y usuarios.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT p.id_pedido, p.fecha_pedido, p.total_pedido, p.estado_pedido,
               p.usuarios_id_usuario, p.tercero_id_tercero,
               u.nombre AS nombre_usuario,
               t.nombre AS nombre_tercero, t.contacto AS contacto_tercero
        FROM pedidos p
        LEFT JOIN usuarios u ON p.usuarios_id_usuario = u.id_usuario
        LEFT JOIN terceros t ON p.tercero_id_tercero = t.id_tercero
        ORDER BY p.id_pedido DESC;
        """
        cursor.execute(sql)
        pedidos = cursor.fetchall()
        return jsonify(pedidos), 200
    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "codigo": err.errno, "sqlstate": err.sqlstate}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@pedidos_bp.route('/<int:id_pedido>', methods=['GET'])
def obtener_pedido_completo(id_pedido):
    """
    Retorna la cabecera del pedido junto a su lista de productos en detalle.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql_cabecera = """
        SELECT p.id_pedido, p.fecha_pedido, p.total_pedido, p.estado_pedido,
               p.usuarios_id_usuario, p.tercero_id_tercero,
               u.nombre AS nombre_usuario,
               t.nombre AS nombre_tercero, t.correo AS correo_tercero, t.contacto AS contacto_tercero
        FROM pedidos p
        LEFT JOIN usuarios u ON p.usuarios_id_usuario = u.id_usuario
        LEFT JOIN terceros t ON p.tercero_id_tercero = t.id_tercero
        WHERE p.id_pedido = %s;
        """
        cursor.execute(sql_cabecera, (id_pedido,))
        cabecera = cursor.fetchone()

        if not cabecera:
            return jsonify({"error": f"Pedido {id_pedido} no encontrado."}), 404

        sql_detalles = """
        SELECT dp.id_detalle_pedido, dp.id_producto, prod.nombre AS nombre_producto,
               dp.cantidad, dp.precioUnitario, dp.subtotal,
               dp.porcentaje_iva, dp.total_producto AS total_linea
        FROM detalle_pedido dp
        INNER JOIN productos prod ON dp.id_producto = prod.id_producto
        WHERE dp.id_pedido = %s;
        """
        cursor.execute(sql_detalles, (id_pedido,))
        cabecera['detalles'] = cursor.fetchall()
        return jsonify(cabecera), 200

    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "codigo": err.errno, "sqlstate": err.sqlstate}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@pedidos_bp.route('/', methods=['POST'])
def crear_pedido():
    """
    Trigger disparado en MySQL:
      1. pedidos_BEFORE_INSERT: Valida que el proveedor/tercero no se encuentre inactivo (estado = 0).
      2. detalle_pedido_BEFORE_INSERT: Valida que el producto esté activo y la cantidad > 0.
      3. detalle_pedido_AFTER_INSERT: Suma cantidad_stock en productos, actualiza precioCompra y suma al total_pedido con IVA.
    Tarea por debajo: Inserta cabecera y detalles en una sola transacción atómica, garantizando que el stock suba en la base de datos.
    Error / SQLSTATE:
      - SQLSTATE '45000': 'Operación denegada: No se puede registrar un pedido con un proveedor inactivo.'
      - SQLSTATE '45000': 'El producto se encuentra inactivo'
      - SQLSTATE '45000': 'Cantidad menor a cero, por favor ingrese un valor positivo.'
    """
    datos = request.get_json(silent=True) or {}
    id_tercero = datos.get('tercero_id_tercero') or datos.get('id_tercero')
    id_usuario = datos.get('usuarios_id_usuario') or datos.get('id_usuario')
    detalles = datos.get('detalles')
    estado = datos.get('estado_pedido', 'Pendiente')

    if not id_tercero or not id_usuario or not isinstance(detalles, list) or len(detalles) == 0:
        return jsonify({"error": "Debe enviar tercero (proveedor), usuario y al menos un detalle de producto."}), 400

    if estado not in ESTADOS_PEDIDO_VALIDOS:
        return jsonify({"error": f"Estado de pedido inválido. Permitidos: {ESTADOS_PEDIDO_VALIDOS}"}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql_pedido = """
        INSERT INTO pedidos (id_usuario, id_tercero, estado_pedido)
        VALUES (%s, %s, %s)
        """
        cursor.execute(sql_pedido, (int(id_usuario), int(id_tercero), estado))
        id_pedido_generado = cursor.lastrowid

        sql_detalle = """
        INSERT INTO detalle_pedido (id_pedido, id_producto, cantidad, precioUnitario, porcentaje_iva)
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

            cursor.execute(sql_detalle, (id_pedido_generado, id_producto, cantidad, precio, iva))

        conn.commit()

        return jsonify({
            "mensaje": "Pedido registrado con éxito.",
            "id_pedido": id_pedido_generado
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

@pedidos_bp.route('/<int:id_pedido>/estado', methods=['PATCH', 'PUT'])
def cambiar_estado_pedido(id_pedido):
    """
    Trigger disparado en MySQL: pedidos_BEFORE_UPDATE y pedidos_AFTER_UPDATE.
    Tarea por debajo: BEFORE UPDATE bloquea cualquier cambio si el pedido ya está en 'Anulado'.
    AFTER UPDATE descuenta stock en productos si el nuevo estado pasa a 'Anulado'.
    Error / SQLSTATE: SQLSTATE '45000' con mensaje 'Error: Un pedido anulado no puede volver a cambiarse de estado por seguridad contable.'
    """
    datos = request.get_json(silent=True) or {}
    nuevo_estado = datos.get('estado_pedido')

    if not nuevo_estado:
        return jsonify({"error": "El campo 'estado_pedido' es obligatorio."}), 400

    if nuevo_estado not in ESTADOS_PEDIDO_VALIDOS:
        return jsonify({"error": f"Estado inválido. Opciones permitidas: {ESTADOS_PEDIDO_VALIDOS}"}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_pedido, estado_pedido FROM pedidos WHERE id_pedido = %s", (id_pedido,))
        pedido_existente = cursor.fetchone()
        if not pedido_existente:
            return jsonify({"error": f"Pedido {id_pedido} no encontrado."}), 404

        if pedido_existente['estado_pedido'] == nuevo_estado:
            return jsonify({
                "mensaje": f"El pedido {id_pedido} ya se encuentra en estado '{nuevo_estado}'."
            }), 200

        cursor.execute("UPDATE pedidos SET estado_pedido = %s WHERE id_pedido = %s", (nuevo_estado, id_pedido))
        conn.commit()

        return jsonify({
            "mensaje": f"Estado del pedido {id_pedido} actualizado a '{nuevo_estado}' con éxito.",
            "estado_anterior": pedido_existente['estado_pedido'],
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

@pedidos_bp.route('/<int:id_pedido>/anular', methods=['PUT'])
@pedidos_bp.route('/<int:id_pedido>', methods=['DELETE'])
def anular_pedido(id_pedido):
    """
    Trigger disparado en MySQL: pedidos_BEFORE_UPDATE y pedidos_AFTER_UPDATE.
    Tarea por debajo:
      1. BEFORE UPDATE valida que el pedido NO se encuentre previamente en estado 'Anulado'.
      2. El código Python NO descuenta stock por fuera; únicamente ejecuta UPDATE estado_pedido = 'Anulado'.
      3. AFTER UPDATE recorre detalle_pedido y resta las existencias ingresadas a productos.cantidad_stock.
    Error / SQLSTATE:
      - SQLSTATE '45000': 'Error: Un pedido anulado no puede volver a cambiarse de estado por seguridad contable.'
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_pedido, estado_pedido FROM pedidos WHERE id_pedido = %s", (id_pedido,))
        pedido = cursor.fetchone()
        if not pedido:
            return jsonify({"error": f"Pedido {id_pedido} no encontrado."}), 404

        cursor.execute("UPDATE pedidos SET estado_pedido = 'Anulado' WHERE id_pedido = %s", (id_pedido,))
        conn.commit()

        return jsonify({
            "mensaje": f"Pedido {id_pedido} anulado correctamente.",
            "id_pedido": id_pedido,
            "estado_anterior": pedido['estado_pedido'],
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

