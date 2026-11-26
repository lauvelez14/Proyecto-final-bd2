from flask import Blueprint, jsonify
import mysql.connector
from config import get_db_connection

stats_bp = Blueprint('stats', __name__, url_prefix='/api/stats')

@stats_bp.route('/', methods=['GET'])
def obtener_estadisticas():
    """Retorna métricas consolidadas para el Dashboard principal."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # 1. Total ventas activas
        cursor.execute("SELECT COUNT(*) AS total_count, COALESCE(SUM(total_venta), 0) AS total_monto FROM ventas WHERE estado_venta != 'Anulado';")
        ventas_stat = cursor.fetchone()

        # 2. Total pedidos activos
        cursor.execute("SELECT COUNT(*) AS total_count, COALESCE(SUM(total_pedido), 0) AS total_monto FROM pedidos WHERE estado_pedido != 'Anulado';")
        pedidos_stat = cursor.fetchone()

        # 3. Productos y alertas de stock
        cursor.execute("SELECT COUNT(*) AS total_productos, COALESCE(SUM(cantidad_stock), 0) AS total_stock, SUM(CASE WHEN cantidad_stock <= nivel_minimo THEN 1 ELSE 0 END) AS stock_bajo FROM productos WHERE estado = 1;")
        productos_stat = cursor.fetchone()

        # 4. Terceros
        cursor.execute("SELECT COUNT(*) AS total_terceros FROM terceros WHERE estado = 1;")
        terceros_stat = cursor.fetchone()

        # 5. Últimas 5 ventas
        cursor.execute("""
        SELECT v.id_venta, v.fecha_venta, v.total_venta, v.estado_venta, t.nombre AS nombre_tercero
        FROM ventas v
        LEFT JOIN terceros t ON v.id_tercero = t.id_tercero
        ORDER BY v.id_venta DESC LIMIT 5;
        """)
        ultimas_ventas = cursor.fetchall()
        for uv in ultimas_ventas:
            if uv.get('total_venta') is not None:
                uv['total_venta'] = float(uv['total_venta'])
            if uv.get('fecha_venta') is not None:
                uv['fecha_venta'] = str(uv['fecha_venta'])

        # 6. Últimos 5 pedidos
        cursor.execute("""
        SELECT p.id_pedido, p.fecha_pedido, p.total_pedido, p.estado_pedido, t.nombre AS nombre_tercero
        FROM pedidos p
        LEFT JOIN terceros t ON p.id_tercero = t.id_tercero
        ORDER BY p.id_pedido DESC LIMIT 5;
        """)
        ultimos_pedidos = cursor.fetchall()
        for up in ultimos_pedidos:
            if up.get('total_pedido') is not None:
                up['total_pedido'] = float(up['total_pedido'])
            if up.get('fecha_pedido') is not None:
                up['fecha_pedido'] = str(up['fecha_pedido'])

        return jsonify({
            "ventas": {
                "cantidad": int(ventas_stat['total_count']),
                "monto_total": float(ventas_stat['total_monto'])
            },
            "pedidos": {
                "cantidad": int(pedidos_stat['total_count']),
                "monto_total": float(pedidos_stat['total_monto'])
            },
            "productos": {
                "total": int(productos_stat['total_productos']),
                "stock_unidades": int(productos_stat['total_stock']),
                "alerta_stock_bajo": int(productos_stat['stock_bajo'] or 0)
            },
            "terceros": {
                "total": int(terceros_stat['total_terceros'])
            },
            "ultimas_ventas": ultimas_ventas,
            "ultimos_pedidos": ultimos_pedidos
        }), 200

    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "sqlstate": err.sqlstate, "codigo": err.errno}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
