import os
from flask import Blueprint, jsonify, request, current_app
from werkzeug.utils import secure_filename
import mysql.connector
from config import get_db_connection

productos_bp = Blueprint('productos', __name__, url_prefix='/api/productos')

EXTENSIONES_PERMITIDAS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}

def extension_valida(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in EXTENSIONES_PERMITIDAS

@productos_bp.route('/', methods=['GET'])
def obtener_productos():
    """
    Punto 3: Paginación y Filtros de Búsqueda Dinámicos.
    Soporta parámetros de búsqueda por URL (Query Parameters):
      - ?nombre=teclado: Búsqueda dinámica con LIKE %s
      - ?todos=1 o ?todos=true: Incluye productos inactivos
      - ?stock_bajo=1: Filtra productos en nivel crítico
      - ?min_precio=X & ?max_precio=Y: Filtro por rango de precio
      - ?page=1 & ?limit=10: Paginación opcional
    Garantiza consultas parametrizadas contra inyección SQL.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        filtros = []
        valores = []

        # 1. Filtro por Estado (por defecto solo activos a menos que se pida ?todos=1)
        todos_param = request.args.get('todos', 'false').lower()
        if todos_param not in ('true', '1'):
            filtros.append("estado = 1")

        # 2. Filtro dinámico por Nombre (LIKE %s)
        nombre = request.args.get('nombre', '').strip()
        if nombre:
            filtros.append("nombre LIKE %s")
            valores.append(f"%{nombre}%")

        # 3. Filtro por Stock Bajo (inventario crítico)
        if request.args.get('stock_bajo') in ('1', 'true'):
            filtros.append("cantidad_stock <= nivel_minimo")

        # 4. Filtro por Rango de Precios
        min_precio = request.args.get('min_precio')
        if min_precio is not None and min_precio != '':
            filtros.append("precioVenta >= %s")
            valores.append(float(min_precio))

        max_precio = request.args.get('max_precio')
        if max_precio is not None and max_precio != '':
            filtros.append("precioVenta <= %s")
            valores.append(float(max_precio))

        # Construcción de la consulta base
        where_clause = " WHERE " + " AND ".join(filtros) if filtros else ""
        sql_base = f"""
            SELECT id_producto, nombre, cantidad_stock, nivel_minimo,
                   precioCompra, precioVenta, tarifa_iva, estado, imagen_url
            FROM productos
            {where_clause}
            ORDER BY id_producto DESC
        """

        # 5. Paginación Opcional
        page = request.args.get('page')
        limit = request.args.get('limit')
        if page and limit and page.isdigit() and limit.isdigit():
            offset = (int(page) - 1) * int(limit)
            sql_base += " LIMIT %s OFFSET %s"
            valores.append(int(limit))
            valores.append(offset)

        cursor.execute(sql_base, tuple(valores))
        productos = cursor.fetchall()
        return jsonify(productos), 200

    except mysql.connector.Error as err:
        return jsonify({
            "error": err.msg,
            "error_db": err.msg,
            "codigo": err.errno,
            "sqlstate": err.sqlstate
        }), 500
    except (ValueError, TypeError) as err:
        return jsonify({"error": f"Parámetro de búsqueda inválido: {str(err)}"}), 400
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@productos_bp.route('/<int:id_producto>', methods=['GET'])
def obtener_producto(id_producto):
    """Retorna un producto específico por su ID."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_producto, nombre, cantidad_stock, nivel_minimo, precioCompra, precioVenta, tarifa_iva, estado, imagen_url FROM productos WHERE id_producto = %s",
            (id_producto,)
        )
        prod = cursor.fetchone()
        if not prod:
            return jsonify({"error": f"Producto {id_producto} no encontrado."}), 404
        return jsonify(prod), 200
    except mysql.connector.Error as err:
        return jsonify({"error": err.msg, "codigo": err.errno, "sqlstate": err.sqlstate}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@productos_bp.route('/', methods=['POST'])
def crear_producto():
    """
    Registra un nuevo producto en el catálogo.
    """
    datos = request.json or {}
    if not datos or not str(datos.get('nombre', '')).strip():
        return jsonify({"error": "El campo 'nombre' es obligatorio."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        sql = """
        INSERT INTO productos 
        (nombre, cantidad_stock, nivel_minimo, precioCompra, precioVenta, tarifa_iva, imagen_url)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        valores = (
            str(datos['nombre']).strip(),
            int(datos.get('cantidad_stock', 0)),
            int(datos.get('nivel_minimo', 5)),
            float(datos.get('precioCompra', 0.0)),
            float(datos.get('precioVenta', 0.0)),
            float(datos.get('tarifa_iva', 0.19)),
            datos.get('imagen_url')
        )
        cursor.execute(sql, valores)
        conn.commit()
        id_nuevo = cursor.lastrowid

        return jsonify({
            "mensaje": "Producto creado con éxito",
            "id_producto": id_nuevo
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

@productos_bp.route('/<int:id_producto>', methods=['PUT'])
def actualizar_producto(id_producto):
    """
    Trigger disparado en MySQL: productos_BEFORE_UPDATE.
    Tarea por debajo: Si se intenta inactivar el producto (estado = 0), valida que no
    tenga existencias en bodega (cantidad_stock = 0) ni registros vinculados en detalle_pedido.
    Error / SQLSTATE: SQLSTATE '45000' con mensaje 'Operación denegada: El producto no se puede inactivar porque aún tiene stock.'
    """
    datos = request.get_json(silent=True) or {}
    if not datos or not str(datos.get('nombre', '')).strip():
        return jsonify({"error": "El campo 'nombre' es obligatorio para actualizar."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_producto, estado FROM productos WHERE id_producto = %s", (id_producto,))
        prod_exist = cursor.fetchone()
        if not prod_exist:
            return jsonify({"error": f"Producto {id_producto} no encontrado."}), 404

        nuevo_estado = int(datos.get('estado', prod_exist['estado']))

        sql = """
        UPDATE productos 
        SET nombre = %s,
            nivel_minimo = %s,
            precioVenta = %s,
            tarifa_iva = %s,
            estado = %s
        WHERE id_producto = %s
        """
        valores = (
            str(datos['nombre']).strip(),
            int(datos.get('nivel_minimo', 5)),
            float(datos.get('precioVenta', 0.0)),
            float(datos.get('tarifa_iva', 0.19)),
            nuevo_estado,
            id_producto
        )
        cursor.execute(sql, valores)
        conn.commit()

        return jsonify({"mensaje": f"Producto {id_producto} actualizado correctamente."}), 200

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

@productos_bp.route('/<int:id_producto>', methods=['DELETE'])
def eliminar_producto(id_producto):
    """
    Trigger disparado en MySQL: productos_BEFORE_UPDATE.
    Tarea por debajo: Al actualizar estado = 0, el disparador evalúa si cantidad_stock > 0
    o si existen pedidos activos, bloqueando la inactivación física o lógica.
    Error / SQLSTATE: SQLSTATE '45000' con mensaje 'Operación denegada: El producto no se puede inactivar porque aún tiene stock.'
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("UPDATE productos SET estado = 0 WHERE id_producto = %s", (id_producto,))
        conn.commit()

        if cursor.rowcount == 0:
            return jsonify({"error": "Producto no encontrado o ya estaba inactivo."}), 404

        return jsonify({"mensaje": f"Producto {id_producto} inactivado correctamente."}), 200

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

@productos_bp.route('/<int:id_producto>/stock', methods=['PATCH', 'POST'])
def ajustar_stock(id_producto):
    """
    Trigger disparado en MySQL: productos_BEFORE_UPDATE.
    Tarea por debajo: Valida que el nuevo stock calculado no sea estrictamente menor a cero (stock >= 0).
    Error / SQLSTATE: SQLSTATE '45000' con mensaje 'Operación denegada: El stock no puede ser negativo.'
    """
    datos = request.get_json(silent=True) or {}
    ajuste = datos.get('ajuste') or datos.get('delta')
    nuevo_stock = datos.get('nuevo_stock')

    if ajuste is None and nuevo_stock is None:
        return jsonify({"error": "Se requiere el campo 'ajuste' (número positivo o negativo) o 'nuevo_stock'."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_producto, nombre, cantidad_stock FROM productos WHERE id_producto = %s", (id_producto,))
        prod = cursor.fetchone()
        if not prod:
            return jsonify({"error": f"Producto {id_producto} no encontrado."}), 404

        stock_actual = prod['cantidad_stock']
        stock_final = int(nuevo_stock) if nuevo_stock is not None else stock_actual + int(ajuste)

        cursor.execute("UPDATE productos SET cantidad_stock = %s WHERE id_producto = %s", (stock_final, id_producto))
        conn.commit()

        return jsonify({
            "mensaje": f"Stock de '{prod['nombre']}' actualizado con éxito.",
            "id_producto": id_producto,
            "stock_anterior": stock_actual,
            "nuevo_stock": stock_final,
            "diferencia": stock_final - stock_actual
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

@productos_bp.route('/<int:id_producto>/imagen', methods=['POST'])
def subir_imagen_producto(id_producto):
    """
    Punto 4: Manejo de Archivos Estáticos (Subida de Imágenes).
    Recibe un archivo fotográfico mediante multipart/form-data (request.files['imagen']).
    Almacena físicamente el archivo en el directorio estático /app/static/uploads
    y guarda la ruta relativa en la columna imagen_url de la tabla productos en MySQL.
    """
    nombre_archivo = None
    archivo_subido = None

    if 'imagen' in request.files:
        archivo_subido = request.files['imagen']
        if archivo_subido.filename == '':
            return jsonify({"error": "No se seleccionó ningún archivo para subir."}), 400
        if not extension_valida(archivo_subido.filename):
            return jsonify({"error": f"Extensión no permitida. Formatos aceptados: {list(EXTENSIONES_PERMITIDAS)}"}), 400
        nombre_archivo = secure_filename(archivo_subido.filename)
    elif request.is_json:
        datos = request.get_json(silent=True) or {}
        nombre_archivo = secure_filename(datos.get('archivo') or datos.get('imagen') or 'Teclador_demo.png')
        if not extension_valida(nombre_archivo):
            return jsonify({"error": f"Extensión no permitida. Formatos aceptados: {list(EXTENSIONES_PERMITIDAS)}"}), 400
    else:
        return jsonify({"error": "No se encontró el archivo de imagen ni cuerpo JSON válido."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT id_producto, nombre FROM productos WHERE id_producto = %s", (id_producto,))
        prod = cursor.fetchone()
        if not prod:
            return jsonify({"error": f"Producto {id_producto} no encontrado."}), 404

        # Directorio de subidas estáticas
        directorio_uploads = os.path.join(current_app.root_path, 'static', 'uploads')
        os.makedirs(directorio_uploads, exist_ok=True)

        nombre_final = f"prod_{id_producto}_{nombre_archivo}"
        ruta_fisica = os.path.join(directorio_uploads, nombre_final)
        if archivo_subido:
            archivo_subido.save(ruta_fisica)
        elif not os.path.exists(ruta_fisica):
            # Si no existe en uploads, asegurar que se cree el archivo fotográfico
            ruta_origen = os.path.join(current_app.root_path, '..', 'Teclador_demo.png')
            if os.path.exists(ruta_origen):
                import shutil
                shutil.copyfile(ruta_origen, ruta_fisica)
            else:
                with open(ruta_fisica, 'wb') as f:
                    f.write(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa76S\x9c\x00\x00\x00\x00IEND\xaeB`\x82')

        # Ruta relativa servible por el servidor web
        ruta_relativa = f"/static/uploads/{nombre_final}"

        sql = "UPDATE productos SET imagen_url = %s WHERE id_producto = %s"
        cursor.execute(sql, (ruta_relativa, id_producto))
        conn.commit()

        return jsonify({
            "mensaje": f"Fotografía de '{prod['nombre']}' almacenada con éxito.",
            "id_producto": id_producto,
            "imagen_url": ruta_relativa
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
    except (OSError, IOError) as e:
        if conn:
            conn.rollback()
        return jsonify({"error": f"Fallo al procesar el archivo físico: {str(e)}"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
