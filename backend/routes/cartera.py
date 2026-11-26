from flask import Blueprint, jsonify, request
import mysql.connector
from config import get_db_connection

cartera_bp = Blueprint('cartera', __name__, url_prefix='/api/cartera')

METODOS_PAGO_VALIDOS = ['Efectivo', 'Transferencia', 'Tarjeta', 'Cheque']

@cartera_bp.route('/', methods=['GET'])
@cartera_bp.route('/pendientes', methods=['GET'])
def listar_facturas_pendientes():
    """
    Punto 4: Transacciones Financieras (Cartera y Abonos)
    Lista las facturas de venta a crédito o pendientes de cobro (estado 'Por Pagar' o 'Pendiente'),
    calculando en tiempo real el total de la venta, el monto total abonado y el saldo pendiente.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
        SELECT 
            v.id_venta,
            v.fecha_venta,
            v.total_venta,
            v.estado_venta,
            t.id_tercero,
            t.nombre AS nombre_cliente,
            t.contacto AS contacto_cliente,
            CAST(IFNULL(SUM(rc.monto_abono), 0) AS DECIMAL(12,2)) AS total_abonado,
            CAST((v.total_venta - IFNULL(SUM(rc.monto_abono), 0)) AS DECIMAL(12,2)) AS saldo_pendiente
        FROM ventas v
        INNER JOIN terceros t ON v.tercero_id_tercero = t.id_tercero
        LEFT JOIN recibos_caja rc ON v.id_venta = rc.id_venta
        WHERE v.estado_venta IN ('Por Pagar', 'Pendiente')
        GROUP BY v.id_venta, v.fecha_venta, v.total_venta, v.estado_venta, t.id_tercero, t.nombre, t.contacto
        HAVING saldo_pendiente > 0
        ORDER BY v.id_venta DESC;
        """
        cursor.execute(sql)
        pendientes = cursor.fetchall()
        return jsonify(pendientes), 200

    except mysql.connector.Error as err:
        return jsonify({
            "error": err.msg,
            "error_db": err.msg,
            "codigo": err.errno,
            "sqlstate": err.sqlstate
        }), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@cartera_bp.route('/abonos', methods=['POST'])
def registrar_abono():
    """
    Trigger disparado en MySQL:
      1. recibos_caja_BEFORE_INSERT: Valida que monto_abono > 0, que la factura no esté anulada ni ya pagada, y que el abono no supere el saldo pendiente.
      2. recibos_caja_AFTER_INSERT: Suma todos los recibos de caja para id_venta; si la sumatoria iguala o supera el total de la venta, actualiza automáticamente ventas.estado_venta = 'Pagado', de lo contrario fija 'Por Pagar'.
    Tarea por debajo: El trigger gestiona el cambio de estado financiero de la factura sin lógica manual en Python.
    Error / SQLSTATE:
      - SQLSTATE '45000': 'Error: El monto del abono debe ser estrictamente mayor a cero.'
      - SQLSTATE '45000': 'Error: No se pueden registrar abonos a una factura de venta que ha sido anulada.'
      - SQLSTATE '45000': 'Error: La factura de venta ya se encuentra completamente pagada.'
      - SQLSTATE '45000': 'Error: El abono supera el saldo pendiente de la factura.'
    """
    datos = request.get_json(silent=True) or {}
    id_venta = datos.get('id_venta')
    monto_abono = datos.get('monto_abono') if datos.get('monto_abono') is not None else datos.get('monto')
    metodo_pago = datos.get('metodo_pago') or datos.get('medio_pago') or 'Efectivo'
    observaciones = datos.get('observaciones', 'Abono a factura')

    if not id_venta or monto_abono is None:
        return jsonify({"error": "Los campos 'id_venta' y 'monto_abono' son obligatorios."}), 400

    if metodo_pago not in METODOS_PAGO_VALIDOS:
        return jsonify({"error": f"Método de pago inválido. Permitidos: {METODOS_PAGO_VALIDOS}"}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
        INSERT INTO recibos_caja (id_venta, monto_abono, metodo_pago, observaciones)
        VALUES (%s, %s, %s, %s)
        """
        cursor.execute(sql, (int(id_venta), float(monto_abono), metodo_pago, observaciones))
        conn.commit()
        id_recibo = cursor.lastrowid

        # Consultar estado resultante tras la ejecución de los triggers
        cursor.execute("""
            SELECT v.id_venta, v.total_venta, v.estado_venta,
                   CAST(IFNULL(SUM(rc.monto_abono), 0) AS DECIMAL(12,2)) AS total_abonado,
                   CAST((v.total_venta - IFNULL(SUM(rc.monto_abono), 0)) AS DECIMAL(12,2)) AS nuevo_saldo
            FROM ventas v
            LEFT JOIN recibos_caja rc ON v.id_venta = rc.id_venta
            WHERE v.id_venta = %s
            GROUP BY v.id_venta, v.total_venta, v.estado_venta;
        """, (int(id_venta),))
        estado_final = cursor.fetchone()

        return jsonify({
            "mensaje": f"Recibo de caja #{id_recibo} registrado con éxito. Trigger evaluó el estado.",
            "id_recibo": id_recibo,
            "id_venta": int(id_venta),
            "monto_abonado": float(monto_abono),
            "nuevo_estado_venta": estado_final['estado_venta'],
            "saldo_restante": float(estado_final['nuevo_saldo'])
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
    except (ValueError, TypeError) as err:
        if conn:
            conn.rollback()
        return jsonify({"error": f"Datos numéricos inválidos: {str(err)}"}), 400
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@cartera_bp.route('/<int:id_venta>/abonos', methods=['GET'])
@cartera_bp.route('/ventas/<int:id_venta>/abonos', methods=['GET'])
def consultar_abonos_venta(id_venta):
    """
    Retorna el historial completo de recibos de caja asociados a una factura de venta,
    junto al resumen de amortización de cartera.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT v.id_venta, v.fecha_venta, v.total_venta, v.estado_venta,
                   t.nombre AS nombre_cliente
            FROM ventas v
            INNER JOIN terceros t ON v.tercero_id_tercero = t.id_tercero
            WHERE v.id_venta = %s;
        """, (id_venta,))
        venta = cursor.fetchone()

        if not venta:
            return jsonify({"error": f"Venta {id_venta} no encontrada."}), 404

        cursor.execute("""
            SELECT id_recibo, monto_abono, fecha_abono, metodo_pago, observaciones
            FROM recibos_caja
            WHERE id_venta = %s
            ORDER BY id_recibo ASC;
        """, (id_venta,))
        recibos = cursor.fetchall()

        total_abonado = sum(float(r['monto_abono']) for r in recibos)
        saldo_pendiente = float(venta['total_venta']) - total_abonado

        venta['recibos'] = recibos
        venta['total_abonado'] = total_abonado
        venta['saldo_pendiente'] = saldo_pendiente

        return jsonify(venta), 200

    except mysql.connector.Error as err:
        return jsonify({
            "error": err.msg,
            "codigo": err.errno,
            "sqlstate": err.sqlstate
        }), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
