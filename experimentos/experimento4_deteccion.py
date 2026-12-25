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

def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")

def calcular_hash_registro(table_name, row_id, conn):
    cur = conn.cursor()
    # Lógica idéntica a pgcrypto en PostgreSQL
    if table_name == 'pacientes':
        query = """
            SELECT encode(digest(
                COALESCE(id::text, '') || COALESCE(nombre, '') || 
                COALESCE(fecha_nacimiento::text, ''), 'sha256'), 'hex')
            FROM pacientes WHERE id = %s
        """
    else:
        return None
        
    cur.execute(query, (row_id,))
    result = cur.fetchone()
    return bytes.fromhex(result[0]) if result else None

def verificar_integridad(table_name, row_id, conn):
    cur = conn.cursor()
    
    # 1. Obtener hash almacenado en el árbol (Hoja)
    cur.execute("""
        SELECT hash_value FROM merkle_nodes 
        WHERE tree_name = %s AND level = 0 AND position = %s
    """, (table_name, row_id))
    result = cur.fetchone()
    
    if not result:
        return False, "Nodo no encontrado"
    
    hash_almacenado = bytes(result[0])
    
    # 2. Calcular hash actual del registro
    hash_actual = calcular_hash_registro(table_name, row_id, conn)
    
    if hash_almacenado == hash_actual:
        return True, "Integro"
    else:
        return False, "TAMPERING DETECTADO"

def esperar_procesamiento(conn, table, row_id):
    cur = conn.cursor()
    timeout = 10
    start = time.time()
    while time.time() - start < timeout:
        cur.execute("""
            SELECT COUNT(*) FROM merkle_queue 
            WHERE table_name = %s AND row_id = %s AND processed = FALSE
        """, (table, row_id))
        if cur.fetchone()[0] == 0:
            return True
        time.sleep(0.5)
    return False

def ejecutar_experimento():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = True
    cur = conn.cursor()
    
    test_id = 999999
    nombre_orig = "Paciente_Test_Integridad"
    nombre_malicioso = "REGISTRO_MODIFICADO_ILEGALMENTE"
    
    try:
        # 1. ESTADO BASE
        log("Creando registro base...")
        cur.execute("DELETE FROM pacientes WHERE id = %s", (test_id,))
        cur.execute("INSERT INTO pacientes (id, nombre, fecha_nacimiento) VALUES (%s, %s, '2000-01-01')", 
                   (test_id, nombre_orig))
        esperar_procesamiento(conn, 'pacientes', test_id)
        
        valido, msg = verificar_integridad('pacientes', test_id, conn)
        log(f"Estado inicial: {msg}")

        # 2. ATAQUE (Bypass de triggers)
        log("Simulando ataque (SQL UPDATE directo)...")
        cur.execute("ALTER TABLE pacientes DISABLE TRIGGER pacientes_audit_trigger;")
        cur.execute("UPDATE pacientes SET nombre = %s WHERE id = %s", (nombre_malicioso, test_id))
        cur.execute("ALTER TABLE pacientes ENABLE TRIGGER pacientes_audit_trigger;")
        
        # 3. DETECCIÓN
        valido, msg = verificar_integridad('pacientes', test_id, conn)
        log(f"Verificación post-ataque: {msg}")
        
        if not valido:
            hash_arbol = calcular_hash_registro('pacientes', test_id, conn) # Hash real actual
            # Recuperar el hash del arbol para mostrar diferencia
            cur.execute("SELECT hash_value FROM merkle_nodes WHERE position=%s AND level=0", (test_id,))
            hash_stored = bytes(cur.fetchone()[0])
            print(f"   Hash Árbol: {hash_stored.hex()[:10]}...")
            print(f"   Hash Datos: {hash_arbol.hex()[:10]}...")

        # 4. RESTAURACIÓN
        log("Restaurando datos legítimos...")
        cur.execute("UPDATE pacientes SET nombre = %s WHERE id = %s", (nombre_orig, test_id))
        esperar_procesamiento(conn, 'pacientes', test_id)
        
        valido, msg = verificar_integridad('pacientes', test_id, conn)
        log(f"Verificación final: {msg}")

    finally:
        cur.execute("DELETE FROM pacientes WHERE id = %s", (test_id,))
        conn.close()

if __name__ == "__main__":
    ejecutar_experimento()
