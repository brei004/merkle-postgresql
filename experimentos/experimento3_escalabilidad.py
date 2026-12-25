import os
import psycopg2
import time
from datetime import datetime

# CONFIGURACIÓN
DB_CONFIG = {
    "host": os.environ.get("PGHOST", "localhost"),
    "database": os.environ.get("PGDATABASE", "merkle_tesis"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", ""),
    "port": os.environ.get("PGPORT", "5432")
}

START_ID = 900000
REGISTROS_POR_TABLA = 3333 

def log(msg):
    timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
    print(f"[{timestamp}] {msg}")

def preparar_carga():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cur = conn.cursor()
    
    try:
        # Limpieza previa
        cur.execute("DELETE FROM consultas WHERE id >= %s", (START_ID,))
        cur.execute("DELETE FROM medicos WHERE id >= %s", (START_ID,))
        cur.execute("DELETE FROM pacientes WHERE id >= %s", (START_ID,))
        cur.execute("TRUNCATE merkle_queue RESTART IDENTITY;")
        
        # Generación de carga
        log("Insertando registros masivos...")
        
        cur.execute(f"""
            INSERT INTO pacientes (id, nombre, fecha_nacimiento) 
            SELECT i, 'Paciente_'||i, CURRENT_DATE - (random() * 365 * 50)::int
            FROM generate_series({START_ID}, {START_ID + REGISTROS_POR_TABLA - 1}) AS i;
        """)
        
        cur.execute(f"""
            INSERT INTO medicos (id, nombre, especialidad) 
            SELECT i, 'Medico_'||i, 'Especialidad_'||(i % 10)
            FROM generate_series({START_ID}, {START_ID + REGISTROS_POR_TABLA - 1}) AS i;
        """)
        
        cur.execute(f"""
            INSERT INTO consultas (id, paciente_id, medico_id, fecha, diagnostico, tratamiento) 
            SELECT 
                i, 
                {START_ID} + (i % {REGISTROS_POR_TABLA}),
                {START_ID} + (i % {REGISTROS_POR_TABLA}),
                NOW() - (random() * 365)::int * INTERVAL '1 day',
                'Diagnostico_'||i,
                'Tratamiento_'||i
            FROM generate_series({START_ID}, {START_ID + REGISTROS_POR_TABLA - 1}) AS i;
        """)
        
        cur.execute("SELECT COUNT(*) FROM merkle_queue WHERE processed = FALSE")
        total = cur.fetchone()[0]
        return True, total
        
    except Exception as e:
        log(f"Error preparando carga: {e}")
        return False, 0
    finally:
        conn.close()

def monitorear_convergencia():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cur = conn.cursor()
    
    tiempo_inicio = time.time()
    max_cola = 0
    
    try:
        while True:
            cur.execute("SELECT COUNT(*) FROM merkle_queue WHERE processed = FALSE")
            pendientes = cur.fetchone()[0]
            
            if pendientes > max_cola:
                max_cola = pendientes
            
            if pendientes == 0:
                break
            
            time.sleep(0.3)
        
        tiempo_total = time.time() - tiempo_inicio
        return tiempo_total, max_cola
    finally:
        conn.close()

def limpiar_datos():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("DELETE FROM consultas WHERE id >= %s", (START_ID,))
    cur.execute("DELETE FROM medicos WHERE id >= %s", (START_ID,))
    cur.execute("DELETE FROM pacientes WHERE id >= %s", (START_ID,))
    conn.close()

if __name__ == "__main__":
    # Nota: Los workers externos deben iniciarse manualmente antes de ejecutar este script
    log("Iniciando Experimento 3")
    
    exito, eventos_totales = preparar_carga()
    if exito:
        tiempo, max_cola = monitorear_convergencia()
        
        throughput = eventos_totales / tiempo if tiempo > 0 else 0
        
        print(f"Eventos: {eventos_totales}")
        print(f"Tiempo convergencia: {tiempo:.3f}s")
        print(f"Cola máxima: {max_cola}")
        print(f"Throughput: {throughput:.1f} ops/seg")
        
        limpiar_datos()
