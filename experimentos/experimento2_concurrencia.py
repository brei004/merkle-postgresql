import os
import psycopg2
import time
import threading
from datetime import datetime
import random

# CONFIGURACIÓN
DB_CONFIG = {
    "host": os.environ.get("PGHOST", "localhost"),
    "database": os.environ.get("PGDATABASE", "merkle_tesis"),
    "user": os.environ.get("PGUSER", "postgres"),
    "password": os.environ.get("PGPASSWORD", ""),
    "port": os.environ.get("PGPORT", "5432")
}

EXPERIMENTOS = [
    {"nombre": "1_usuario", "num_usuarios": 1, "registros_por_usuario": 2500},
    {"nombre": "5_usuarios", "num_usuarios": 5, "registros_por_usuario": 500},
    {"nombre": "10_usuarios", "num_usuarios": 10, "registros_por_usuario": 250},
]

ID_BASE = 60000

def log(mensaje):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
    print(f"[{timestamp}] {mensaje}")

def insertar_registros(usuario_id, num_registros, id_offset, resultados, barrera):
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        cursor = conn.cursor()
        
        barrera.wait()
        
        tiempo_inicio = time.time()
        for i in range(num_registros):
            id_registro = id_offset + i
            cursor.execute("""
                INSERT INTO pacientes (id, nombre, fecha_nacimiento)
                VALUES (%s, %s, CURRENT_DATE - (random() * 365 * 50)::int)
            """, (id_registro, f'Test Usuario{usuario_id} Reg{i}'))
        
        tiempo_fin = time.time()
        duracion = tiempo_fin - tiempo_inicio
        
        resultados[usuario_id] = {
            "duracion": duracion,
            "registros": num_registros
        }
    except Exception as e:
        log(f"Error Usuario {usuario_id}: {e}")
    finally:
        if conn: conn.close()

def monitorear_cola(detener_evento, estadisticas):
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cursor = conn.cursor()
    
    tamaño_max = 0
    muestras = []
    
    try:
        while not detener_evento.is_set():
            cursor.execute("SELECT COUNT(*) FROM merkle_queue WHERE processed = FALSE")
            pendientes = cursor.fetchone()[0]
            muestras.append((time.time(), pendientes))
            
            if pendientes > tamaño_max:
                tamaño_max = pendientes
            
            time.sleep(0.2)
        
        while True:
            cursor.execute("SELECT COUNT(*) FROM merkle_queue WHERE processed = FALSE")
            if cursor.fetchone()[0] == 0:
                break
            time.sleep(0.5)
        
        estadisticas["tamaño_max_cola"] = tamaño_max
        estadisticas["tiempo_convergencia"] = time.time()
        
    finally:
        conn.close()

def limpiar_registros_prueba(id_inicio, id_fin):
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = True
        cursor = conn.cursor()
        cursor.execute("DELETE FROM pacientes WHERE id BETWEEN %s AND %s", (id_inicio, id_fin))
        conn.close()
    except Exception as e:
        log(f"Error limpieza: {e}")

def ejecutar_experimento(config):
    nombre = config["nombre"]
    num_usuarios = config["num_usuarios"]
    registros_por_usuario = config["registros_por_usuario"]
    total_registros = num_usuarios * registros_por_usuario
    
    log(f"Iniciando {nombre}: {num_usuarios} usuarios, {total_registros} registros totales")
    
    resultados = {}
    estadisticas = {}
    barrera = threading.Barrier(num_usuarios)
    
    detener_monitor = threading.Event()
    monitor_thread = threading.Thread(target=monitorear_cola, args=(detener_monitor, estadisticas))
    monitor_thread.start()
    
    threads = []
    tiempo_experimento_inicio = time.time()
    
    for i in range(num_usuarios):
        id_offset = ID_BASE + (i * registros_por_usuario)
        t = threading.Thread(
            target=insertar_registros,
            args=(i+1, registros_por_usuario, id_offset, resultados, barrera)
        )
        threads.append(t)
        t.start()
    
    for t in threads:
        t.join()
    
    tiempo_experimento_fin = time.time()
    detener_monitor.set()
    monitor_thread.join()
    
    tiempo_insert_total = tiempo_experimento_fin - tiempo_experimento_inicio
    tiempo_convergencia_total = estadisticas["tiempo_convergencia"] - tiempo_experimento_inicio
    throughput_sistema = total_registros / tiempo_convergencia_total if tiempo_convergencia_total > 0 else 0
    
    limpiar_registros_prueba(ID_BASE, ID_BASE + total_registros)
    
    return {
        "nombre": nombre,
        "tiempo_insert": tiempo_insert_total,
        "tiempo_convergencia": tiempo_convergencia_total,
        "cola_max": estadisticas["tamaño_max_cola"],
        "throughput": throughput_sistema
    }

if __name__ == "__main__":
    for config in EXPERIMENTOS:
        res = ejecutar_experimento(config)
        print(f"{res['nombre']}: T.Inserts={res['tiempo_insert']:.3f}s, "
              f"T.Conv={res['tiempo_convergencia']:.3f}s, "
              f"ColaMax={res['cola_max']}, OPS={res['throughput']:.1f}")
        time.sleep(5)
