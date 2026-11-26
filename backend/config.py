import os
import mysql.connector
from dotenv import load_dotenv

# Carga variables de entorno del archivo .env
load_dotenv()

def get_db_connection():
    """Retorna una nueva conexión a la base de datos ERP."""
    host = os.getenv("DB_HOST", "servidor_db_2")
    port = int(os.getenv("DB_PORT", 3306))
    user = os.getenv("MYSQL_USER", "estudiante")
    password = os.getenv("MYSQL_PASSWORD", "cotecnova2026")
    database = os.getenv("MYSQL_DATABASE", "erp")

    try:
        return mysql.connector.connect(
            host=host,
            user=user,
            password=password,
            database=database,
            port=port,
            connection_timeout=5
        )
    except mysql.connector.Error:
        # Fallback si se ejecuta localmente fuera del contenedor Docker
        if host == "servidor_db_2":
            return mysql.connector.connect(
                host="127.0.0.1",
                user=user,
                password=password,
                database=database,
                port=3307,
                connection_timeout=5
            )
        raise
