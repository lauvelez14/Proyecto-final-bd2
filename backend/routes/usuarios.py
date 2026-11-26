from flask import Blueprint, jsonify
import mysql.connector
from config import get_db_connection

usuarios_bp = Blueprint('usuarios', __name__, url_prefix='/api/usuarios')

@usuarios_bp.route('/', methods=['GET'])
def obtener_usuarios():
    """Retorna la lista de usuarios activos para selección en pedidos y ventas."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        sql = """
        SELECT u.id_usuario, u.nombre, u.correo, u.estado, u.roles_id_rol, r.nombre AS rol
        FROM usuarios u
        LEFT JOIN roles r ON u.roles_id_rol = r.id_rol
        WHERE u.estado = 1
        ORDER BY u.id_usuario ASC;
        """
        cursor.execute(sql)
        return jsonify(cursor.fetchall()), 200
    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "sqlstate": err.sqlstate, "codigo": err.errno}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
