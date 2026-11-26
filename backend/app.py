import os
from flask import Flask, jsonify, render_template, send_from_directory
from flask_cors import CORS
from routes.productos import productos_bp
from routes.terceros import terceros_bp
from routes.ventas import ventas_bp
from routes.pedidos import pedidos_bp
from routes.usuarios import usuarios_bp
from routes.stats import stats_bp
from routes.reportes import reportes_bp
from routes.auth import auth_bp
from routes.cartera import cartera_bp

app = Flask(__name__, template_folder='templates', static_folder='static')
app.url_map.strict_slashes = False
CORS(app)

# Registro de Blueprints de la API REST (Sin ORMs - SQL Crudo con dictionary=True)
# Módulos Base, Punto 1 (Reversión) y Punto 2 (Analítica y Reportes)
app.register_blueprint(productos_bp)
app.register_blueprint(terceros_bp)
app.register_blueprint(ventas_bp)
app.register_blueprint(pedidos_bp)
app.register_blueprint(usuarios_bp)
app.register_blueprint(stats_bp)
app.register_blueprint(reportes_bp)

# Punto 4: Autenticación, Seguridad y Cartera de Crédito
app.register_blueprint(auth_bp)
app.register_blueprint(cartera_bp)

# Servir archivos estáticos subidos (/uploads/<filename> y /static/uploads/<filename>)
@app.route('/uploads/<path:filename>')
@app.route('/static/uploads/<path:filename>')
def serve_uploads(filename):
    uploads_dir = os.path.join(app.root_path, 'static', 'uploads')
    return send_from_directory(uploads_dir, filename)

@app.route('/', methods=['GET'])
def inicio():
    """Servicio de la interfaz gráfica interactiva (SPA) del ERP."""
    return render_template('index.html')

@app.route('/health', methods=['GET'])
def health():
    """Endpoint de monitoreo y verificación de salud de la API."""
    return jsonify({
        "status": "online",
        "service": "ERP Backend BD2 - COTECNOVA",
        "fase": "Módulos Base, Punto 1 (Reversión), Punto 2 (Analítica), Punto 3 (Filtros/Paginación) y Punto 4 (Seguridad/Cartera/Archivos)",
        "endpoints": [
            "/api/productos/",
            "/api/productos/<id>/imagen",
            "/api/terceros/",
            "/api/ventas/",
            "/api/ventas/<id>/anular",
            "/api/pedidos/",
            "/api/pedidos/<id>/anular",
            "/api/usuarios/",
            "/api/stats/",
            "/api/reportes/top-productos",
            "/api/reportes/inventario-critico",
            "/api/reportes/ventas-mensuales",
            "/api/auth/login",
            "/api/auth/perfil",
            "/api/cartera/pendientes",
            "/api/cartera/abonos"
        ]
    }), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
