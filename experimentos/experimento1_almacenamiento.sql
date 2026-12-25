-- Tamaño de tablas de negocio
SELECT 
    tablename,
    pg_size_pretty(pg_total_relation_size(tablename::regclass)) AS size,
    pg_total_relation_size(tablename::regclass) AS bytes
FROM pg_tables
WHERE tablename IN ('medicos', 'pacientes', 'consultas')
ORDER BY bytes DESC;

-- Tamaño de tablas del sistema Merkle
SELECT 
    tablename,
    pg_size_pretty(pg_total_relation_size(tablename::regclass)) AS size,
    pg_total_relation_size(tablename::regclass) AS bytes
FROM pg_tables
WHERE tablename IN ('merkle_nodes', 'merkle_queue', 'table_roots')
ORDER BY bytes DESC;

-- Distribución de nodos por nivel
SELECT 
    tree_name,
    level,
    COUNT(*) as node_count
FROM merkle_nodes
GROUP BY tree_name, level
ORDER BY tree_name, level;

-- Verificar convergencia completa
SELECT COUNT(*) FROM merkle_queue WHERE processed = FALSE;
