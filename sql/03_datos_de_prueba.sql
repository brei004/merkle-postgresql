-- Insertar 100 medicos
INSERT INTO medicos (nombre, especialidad)
SELECT 
    'Dr. Medico_' || i,
    (ARRAY['Cardiologia', 'Pediatria', 'Neurologia', 
           'Traumatologia', 'Dermatologia'])[1 + (i % 5)]
FROM generate_series(1, 100) AS i;

-- Insertar 11,000 pacientes
INSERT INTO pacientes (nombre, fecha_nacimiento)
SELECT 
    'Paciente_' || i,
    DATE '1950-01-01' + (random() * 20000)::int
FROM generate_series(1, 11000) AS i;

-- Insertar 107,000 consultas
INSERT INTO consultas (paciente_id, medico_id, fecha, 
                       diagnostico, tratamiento)
SELECT 
    1 + (random() * 10999)::int,
    1 + (random() * 99)::int,
    TIMESTAMP '2020-01-01' + (random() * 1500)::int * INTERVAL '1 day',
    'Diagnostico tipo ' || (1 + (i % 20)),
    'Tratamiento tipo ' || (1 + (i % 15))
FROM generate_series(1, 107000) AS i;
