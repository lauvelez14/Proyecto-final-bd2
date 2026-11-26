from flask import Blueprint, jsonify, request
import mysql.connector
from config import get_db_connection

terceros_bp = Blueprint('terceros', __name__, url_prefix='/api/terceros')

@terceros_bp.route('/', methods=['GET'])
def obtener_terceros():
    """
    Lista los terceros registrados.
    Soporta ?todos=1 o ?todos=true para ver inactivos.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        todos_param = request.args.get('todos', 'false').lower()
        mostrar_todos = todos_param in ('true', '1')

        if mostrar_todos:
            cursor.execute("SELECT id_tercero, nombre, correo, contacto, estado FROM terceros ORDER BY id_tercero DESC;")
        else:
            cursor.execute("SELECT id_tercero, nombre, correo, contacto, estado FROM terceros WHERE estado = 1 ORDER BY id_tercero DESC;")

        return jsonify(cursor.fetchall()), 200
    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "codigo": err.errno, "sqlstate": err.sqlstate}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@terceros_bp.route('/<int:id_tercero>', methods=['GET'])
def obtener_tercero(id_tercero):
    """Retorna un tercero por ID."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id_tercero, nombre, correo, contacto, estado FROM terceros WHERE id_tercero = %s;", (id_tercero,))
        tercero = cursor.fetchone()
        if not tercero:
            return jsonify({"error": f"Tercero {id_tercero} no encontrado."}), 404
        return jsonify(tercero), 200
    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "codigo": err.errno, "sqlstate": err.sqlstate}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@terceros_bp.route('/', methods=['POST'])
def crear_tercero():
    """
    Endpoint para registrar un nuevo tercero (Cliente o Proveedor).
    """
    datos = request.json or {}
    if not datos or not str(datos.get('nombre', '')).strip() or not str(datos.get('contacto', '')).strip():
        return jsonify({"error": "Los campos 'nombre' y 'contacto' son obligatorios."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = "INSERT INTO terceros (nombre, correo, contacto) VALUES (%s, %s, %s)"
        correo = str(datos.get('correo') or '').strip() or None
        valores = (
            str(datos['nombre']).strip(),
            correo,
            str(datos['contacto']).strip()
        )
        cursor.execute(sql, valores)
        conn.commit()
        id_nuevo = cursor.lastrowid

        return jsonify({
            "mensaje": "Tercero creado con éxito",
            "id_tercero": id_nuevo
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
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@terceros_bp.route('/<int:id_tercero>', methods=['PUT'])
def actualizar_tercero(id_tercero):
    """
    Trigger disparado en MySQL: terceros_BEFORE_UPDATE.
    Tarea por debajo: Si se intenta inactivar el tercero (estado = 0), cuenta si tiene ventas
    asociadas en la tabla ventas y bloquea la inactivación si existe al menos una.
    Error / SQLSTATE: SQLSTATE '45000' con mensaje 'Acción denegada: No se puede eliminar el cliente porque tiene ventas registradas en el sistema.'
    """
    datos = request.json or {}
    if not datos or not str(datos.get('nombre', '')).strip() or not str(datos.get('contacto', '')).strip():
        return jsonify({"error": "Los campos 'nombre' y 'contacto' son requeridos."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_tercero, estado FROM terceros WHERE id_tercero = %s", (id_tercero,))
        terc_exist = cursor.fetchone()
        if not terc_exist:
            return jsonify({"error": f"Tercero {id_tercero} no encontrado."}), 404

        nuevo_estado = int(datos.get('estado', terc_exist['estado']))
        correo = str(datos.get('correo') or '').strip() or None

        sql = """
        UPDATE terceros
        SET nombre = %s, correo = %s, contacto = %s, estado = %s
        WHERE id_tercero = %s
        """
        cursor.execute(sql, (str(datos['nombre']).strip(), correo, str(datos['contacto']).strip(), nuevo_estado, id_tercero))
        conn.commit()

        return jsonify({"mensaje": f"Tercero {id_tercero} actualizado con éxito."}), 200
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

@terceros_bp.route('/<int:id_tercero>', methods=['DELETE'])
def eliminar_tercero(id_tercero):
    """
    Trigger disparado en MySQL: terceros_BEFORE_UPDATE.
    Tarea por debajo: Al actualizar estado = 0, valida en la tabla ventas si el tercero tiene
    ventas registradas e impide el borrado lógico en caso afirmativo.
    Error / SQLSTATE: SQLSTATE '45000' con mensaje 'Acción denegada: No se puede eliminar el cliente porque tiene ventas registradas en el sistema.'
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("UPDATE terceros SET estado = 0 WHERE id_tercero = %s", (id_tercero,))
        conn.commit()

        if cursor.rowcount == 0:
            return jsonify({"error": "Tercero no encontrado o ya estaba inactivo."}), 404

        return jsonify({"mensaje": f"Tercero {id_tercero} inactivado correctamente."}), 200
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
