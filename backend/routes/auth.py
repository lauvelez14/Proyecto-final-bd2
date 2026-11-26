import hmac
import hashlib
import time
import base64
import json
from functools import wraps
from flask import Blueprint, jsonify, request, g
import mysql.connector
from config import get_db_connection

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

SECRET_KEY = "cotecnova_bd2_secret_key_2026"

def generar_token(usuario):
    """Genera un token firmado con HMAC-SHA256 con tiempo de expiración."""
    payload = {
        "id_usuario": usuario["id_usuario"],
        "nombre": usuario["nombre"],
        "correo": usuario["correo"],
        "roles_id_rol": usuario["roles_id_rol"],
        "exp": int(time.time()) + (3600 * 24) # 24 horas
    }
    raw = base64.b64encode(json.dumps(payload).encode('utf-8')).decode('utf-8')
    sig = hmac.new(SECRET_KEY.encode('utf-8'), raw.encode('utf-8'), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"

def verificar_token(token):
    """Valida la firma y expiración del token."""
    try:
        partes = token.split('.')
        if len(partes) != 2:
            return None
        raw, sig = partes
        esperada = hmac.new(SECRET_KEY.encode('utf-8'), raw.encode('utf-8'), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, esperada):
            return None
        payload = json.loads(base64.b64decode(raw.encode('utf-8')).decode('utf-8'))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except (ValueError, TypeError, UnicodeDecodeError):
        return None

def login_requerido(f):
    """
    Decorador @login_requerido para proteger endpoints críticos.
    Verifica el encabezado Authorization: Bearer <token> o X-Auth-Token.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        token = None
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        else:
            token = request.headers.get("X-Auth-Token")

        if not token:
            return jsonify({"error": "Autenticación requerida. Token no proporcionado."}), 401

        usuario = verificar_token(token)
        if not usuario:
            return jsonify({"error": "Token inválido o expirado. Inicie sesión nuevamente."}), 401

        g.usuario_actual = usuario
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.route('/login', methods=['POST'])
def login():
    """
    Punto 4: Módulo de Autenticación Básica y Seguridad.
    Valida credenciales (correo y contraseña) contra la tabla usuarios de MySQL.
    Retorna un token de acceso y los datos del perfil activo.
    """
    datos = request.get_json(silent=True) or {}
    correo = str(datos.get('correo', '')).strip().lower()
    password = str(datos.get('password') or datos.get('contrasena') or '').strip()

    if not correo or not password:
        return jsonify({"error": "Debe ingresar 'correo' y 'password' (o 'contrasena')."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
        SELECT u.id_usuario, u.nombre, u.correo, u.password, u.roles_id_rol, u.estado,
               r.nombre AS rol_nombre
        FROM usuarios u
        LEFT JOIN roles r ON u.roles_id_rol = r.id_rol
        WHERE LOWER(u.correo) = %s AND u.estado = 1
        LIMIT 1;
        """
        cursor.execute(sql, (correo,))
        usuario = cursor.fetchone()

        if not usuario or usuario['password'] != password:
            return jsonify({"error": "Credenciales inválidas o usuario inactivo."}), 401

        token = generar_token(usuario)

        return jsonify({
            "mensaje": f"Bienvenido(a), {usuario['nombre']}.",
            "token": token,
            "usuario": {
                "id_usuario": usuario["id_usuario"],
                "nombre": usuario["nombre"],
                "correo": usuario["correo"],
                "roles_id_rol": usuario["roles_id_rol"],
                "rol": usuario["rol_nombre"] or "Usuario"
            }
        }), 200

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

@auth_bp.route('/perfil', methods=['GET'])
@login_requerido
def perfil():
    """Retorna la información del usuario autenticado."""
    return jsonify({
        "usuario": g.usuario_actual,
        "autenticado": True
    }), 200
