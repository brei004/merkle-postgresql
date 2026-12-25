# Verificación de integridad en PostgreSQL con árboles de Merkle

Código del trabajo de investigación *Verificación Criptográfica de Integridad de Datos en PostgreSQL mediante Árboles de Merkle y Triggers Nativos*, Facultad de Ciencias, Universidad Nacional de Ingeniería.

El sistema guarda el hash SHA-256 de cada fila en un árbol de Merkle disperso. Los disparadores anotan cada cambio en una cola y un proceso en Python actualiza el árbol por lotes. Si alguien modifica una fila sin pasar por los disparadores, su hash deja de coincidir con el guardado.

## Contenido

| Archivo | Qué hace |
|---|---|
| `sql/01_esquema.sql` | Tablas de negocio y tablas del árbol |
| `sql/02_disparadores_y_procedimiento.sql` | Disparadores y procedimiento que procesa la cola |
| `sql/03_datos_de_prueba.sql` | 100 médicos, 11,000 pacientes y 107,000 consultas generados |
| `worker.py` | Proceso de fondo que actualiza el árbol |
| `experimentos/` | Consultas y scripts de los cuatro experimentos |

## Cómo usarlo

Requiere PostgreSQL 16 y Python 3 con `psycopg2`.

```bash
pip install psycopg2-binary
export PGHOST=localhost PGPORT=5432 PGUSER=postgres PGDATABASE=merkle_tesis PGPASSWORD=tu_clave
createdb merkle_tesis
psql -f sql/01_esquema.sql -f sql/02_disparadores_y_procedimiento.sql
python worker.py                                   # en otra terminal
python experimentos/experimento4_deteccion.py
```

Los experimentos 2, 3 y 4 necesitan que `worker.py` esté corriendo. Para el experimento 3 se abren uno, dos o tres.

## Limitaciones

- Un administrador que también pueda modificar las tablas del árbol podría alterar los datos y sus hashes.
- Los campos se concatenan sin separador, así que un cambio que desplace caracteres entre campos vecinos puede no detectarse.
- La verificación detecta los cambios después de que ocurren, no los evita.
