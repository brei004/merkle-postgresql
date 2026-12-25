import os
import psycopg2
import time
from datetime import datetime
import sys

DB_CONFIG = {
    "host": os.environ.get("PGHOST", "localhost"),
    "database": os.environ.get("PGDATABASE", "merkle_tesis"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", ""),
    "port": os.environ.get("PGPORT", "5432")
}

BATCH_SIZE = 350
SLEEP_IDLE = 2
SLEEP_ERROR = 5
RECONNECT_ATTEMPTS = 3

def log(mensaje, tipo="INFO"):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    iconos = {"INFO": "i", "SUCCESS": "OK", "WARNING": "!", 
              "ERROR": "X", "PROCESS": "*", "IDLE": "-"}
    icono = iconos.get(tipo, "-")
    print(f"[{timestamp}] {icono} {mensaje}")

def conectar_db():
    for intento in range(1, RECONNECT_ATTEMPTS + 1):
        try:
            conn = psycopg2.connect(**DB_CONFIG)
            conn.autocommit = True
            return conn
        except psycopg2.OperationalError as e:
            if intento < RECONNECT_ATTEMPTS:
                log(f"Error conexion (intento {intento}/{RECONNECT_ATTEMPTS})",
                    "WARNING")
                time.sleep(SLEEP_ERROR)
            else:
                log(f"Conexion fallida tras {RECONNECT_ATTEMPTS} intentos",
                    "ERROR")
                return None
    return None

log("Merkle Tree Worker iniciando...", "INFO")
log(f"Base de datos: {DB_CONFIG['host']}:{DB_CONFIG['port']}/"\
    f"{DB_CONFIG['database']}", "INFO")
log(f"Configuracion: Batch={BATCH_SIZE}, Sleep={SLEEP_IDLE}s", "INFO")

conn_inicial = conectar_db()
if not conn_inicial:
    log("No se pudo establecer conexion inicial. Abortando.", "ERROR")
    sys.exit(1)

cursor = conn_inicial.cursor()
try:
    cursor.execute("SELECT COUNT(*) FROM merkle_queue "\
                  "WHERE processed = FALSE")
    pendientes = cursor.fetchone()[0]
    log(f"Conexion exitosa. Eventos pendientes: {pendientes}", "SUCCESS")
except Exception as e:
    log(f"Error al consultar cola: {e}", "ERROR")
    sys.exit(1)
finally:
    conn_inicial.close()

log("Iniciando loop de procesamiento (Ctrl+C para detener)", "INFO")

ciclo = 0
eventos_procesados_total = 0

while True:
    conn = None
    try:
        conn = conectar_db()
        if not conn:
            log("Reconexion fallida. Reintentando...", "WARNING")
            time.sleep(SLEEP_ERROR)
            continue
        
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM merkle_queue "\
                      "WHERE processed = FALSE")
        pendientes_antes = cursor.fetchone()[0]
        
        if pendientes_antes > 0:
            log(f"Procesando cola... ({pendientes_antes} pendientes)",
                "PROCESS")
            
            cursor.execute("CALL procesar_cola_smt(%s)", (BATCH_SIZE,))
            
            cursor.execute("SELECT COUNT(*) FROM merkle_queue "\
                          "WHERE processed = FALSE")
            pendientes_despues = cursor.fetchone()[0]
            
            procesados_ciclo = pendientes_antes - pendientes_despues
            eventos_procesados_total += procesados_ciclo
            
            if procesados_ciclo > 0:
                log(f"Procesados: {procesados_ciclo} | "\
                    f"Pendientes: {pendientes_despues} | "\
                    f"Total: {eventos_procesados_total}", "SUCCESS")
            else:
                log("No se proceso nada (puede haber lock o error)",
                    "WARNING")
            
            if pendientes_despues > 0:
                time.sleep(0.5)
            else:
                time.sleep(SLEEP_IDLE)
        else:
            ciclo += 1
            if ciclo % 10 == 0:
                log(f"Sin eventos pendientes (ciclo {ciclo}, "\
                    f"total procesado: {eventos_procesados_total})", "IDLE")
            time.sleep(SLEEP_IDLE)
        
    except KeyboardInterrupt:
        log("Worker detenido por usuario", "INFO")
        log(f"Total procesado en esta sesion: "\
            f"{eventos_procesados_total} eventos", "INFO")
        break
    
    except psycopg2.Error as e:
        log(f"Error de base de datos: {e}", "ERROR")
        time.sleep(SLEEP_ERROR)
    
    except Exception as e:
        log(f"Error inesperado: {type(e).__name__}: {e}", "ERROR")
        time.sleep(SLEEP_ERROR)
    
    finally:
        if conn:
            conn.close()

log("Worker finalizado", "INFO")
