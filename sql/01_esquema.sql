CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE medicos (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    especialidad VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE pacientes (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    fecha_nacimiento DATE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE consultas (
    id SERIAL PRIMARY KEY,
    paciente_id INT NOT NULL REFERENCES pacientes(id),
    medico_id INT NOT NULL REFERENCES medicos(id),
    fecha TIMESTAMP NOT NULL,
    diagnostico TEXT,
    tratamiento TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_consultas_paciente ON consultas(paciente_id);
CREATE INDEX idx_consultas_medico ON consultas(medico_id);

CREATE TABLE merkle_nodes (
    node_id SERIAL PRIMARY KEY,
    tree_name TEXT NOT NULL,
    level INTEGER NOT NULL,
    position BIGINT NOT NULL,
    hash_value BYTEA NOT NULL,
    data_id BIGINT,
    UNIQUE(tree_name, level, position)
);

CREATE TABLE merkle_queue (
    id SERIAL PRIMARY KEY,
    table_name TEXT NOT NULL,
    row_id BIGINT NOT NULL,
    operation CHAR(1) NOT NULL,
    processed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_queue_processed ON merkle_queue(processed);

CREATE TABLE table_roots (
    table_name TEXT PRIMARY KEY,
    current_root_hash BYTEA NOT NULL,
    last_update TIMESTAMP DEFAULT NOW(),
    total_leaves INTEGER DEFAULT 0
);
