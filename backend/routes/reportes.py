from flask import Blueprint, jsonify, request
from datetime import date
import mysql.connector
from config import get_db_connection

reportes_bp = Blueprint('reportes', __name__, url_prefix='/api/reportes')

@reportes_bp.route('/top-productos', methods=['GET'])
def top_productos():
    """
    Punto 2: Analítica y Reportes
    Retorna los 5 productos más vendidos históricamente mediante agrupación (GROUP BY),
    sumatoria de cantidades vendidas (SUM) y unión con la tabla productos (INNER JOIN).
    Excluye ventas anuladas para garantizar métricas reales de negocio.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        sql = """
        SELECT 
            p.id_producto,
            p.nombre,
            p.precioVenta,
            p.cantidad_stock,
            CAST(SUM(dv.cantidad) AS SIGNED) AS total_unidades_vendidas,
            CAST(SUM(dv.cantidad) AS SIGNED) AS total_vendido,
            CAST(SUM(dv.subtotal) AS DECIMAL(14,2)) AS ingresos_totales,
            CAST(SUM(dv.subtotal) AS DECIMAL(14,2)) AS total_recaudado
        FROM detalleventa dv
        INNER JOIN productos p ON dv.id_producto = p.id_producto
        INNER JOIN ventas v ON dv.id_venta = v.id_venta
        WHERE v.estado_venta <> 'Anulado'
        GROUP BY p.id_producto, p.nombre, p.precioVenta, p.cantidad_stock
        ORDER BY total_unidades_vendidas DESC, p.id_producto ASC
        LIMIT 5;
        """
        cursor.execute(sql)
        resultados = cursor.fetchall()
        return jsonify(resultados), 200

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

@reportes_bp.route('/inventario-critico', methods=['GET'])
def inventario_critico():
    """
    Punto 2: Analítica y Reportes
    Retorna los productos cuya cantidad_stock actual sea menor o igual
    a su nivel_minimo de seguridad, calculando el déficit de existencias para reabastecimiento.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
        SELECT 
            id_producto,
            nombre,
            cantidad_stock,
            nivel_minimo,
            precioCompra,
            precioVenta,
            estado,
            (nivel_minimo - cantidad_stock) AS unidades_faltantes,
            (nivel_minimo - cantidad_stock) AS deficit_unidades
        FROM productos
        WHERE cantidad_stock <= nivel_minimo
        ORDER BY cantidad_stock ASC, id_producto ASC;
        """
        cursor.execute(sql)
        criticos = cursor.fetchall()
        return jsonify(criticos), 200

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

@reportes_bp.route('/ventas-mensuales', methods=['GET'])
def ventas_mensuales():
    """
    Punto 2: Analítica y Reportes
    Retorna el total de ingresos por ventas agrupado por mes durante el año en curso
    o el año recibido como parámetro por URL (?anio=YYYY).
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        anio_param = request.args.get("anio")
        filtro_anio = "YEAR(v.fecha_venta) = YEAR(CURDATE())"
        params = []
        if anio_param is not None and anio_param.isdigit():
            filtro_anio = "YEAR(v.fecha_venta) = %s"
            params.append(int(anio_param))

        sql = f"""
        SELECT 
            MONTH(v.fecha_venta) AS mes,
            MONTH(v.fecha_venta) AS mes_numero,
            MONTHNAME(v.fecha_venta) AS nombre_mes,
            MONTHNAME(v.fecha_venta) AS mes_nombre,
            YEAR(v.fecha_venta) AS anio,
            COUNT(DISTINCT v.id_venta) AS total_ventas,
            COUNT(v.id_venta) AS total_transacciones,
            CAST(IFNULL(SUM(v.total_venta), 0) AS DECIMAL(14,2)) AS total_ingresos
        FROM ventas v
        WHERE v.estado_venta <> 'Anulado'
          AND {filtro_anio}
        GROUP BY YEAR(v.fecha_venta), MONTH(v.fecha_venta), MONTHNAME(v.fecha_venta)
        ORDER BY mes ASC;
        """
        cursor.execute(sql, tuple(params))
        mensuales = cursor.fetchall()
        return jsonify(mensuales), 200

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
