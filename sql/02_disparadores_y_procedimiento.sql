CREATE OR REPLACE FUNCTION merkle_trigger_function()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO merkle_queue (table_name, row_id, operation, 
                             processed, created_at)
    VALUES (
        TG_TABLE_NAME, 
        CASE WHEN TG_OP = 'DELETE' THEN OLD.id ELSE NEW.id END,
        LEFT(TG_OP, 1),
        FALSE,
        NOW()
    );
    
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER medicos_audit_trigger
AFTER INSERT OR UPDATE OR DELETE ON medicos
FOR EACH ROW EXECUTE FUNCTION merkle_trigger_function();

CREATE TRIGGER pacientes_audit_trigger
AFTER INSERT OR UPDATE OR DELETE ON pacientes
FOR EACH ROW EXECUTE FUNCTION merkle_trigger_function();

CREATE TRIGGER consultas_audit_trigger
AFTER INSERT OR UPDATE OR DELETE ON consultas
FOR EACH ROW EXECUTE FUNCTION merkle_trigger_function();

CREATE OR REPLACE PROCEDURE procesar_cola_smt(batch_limit INTEGER)
LANGUAGE plpgsql AS $$
DECLARE
    r RECORD;
    ZERO_HASH BYTEA := decode(repeat('00', 32), 'hex');
    
    curr_hash BYTEA;
    curr_pos BIGINT;
    curr_level INTEGER;
    sibling_pos BIGINT;
    sibling_hash BYTEA;
    left_hash BYTEA;
    right_hash BYTEA;
    row_data TEXT;
    
    MAX_LEVEL INTEGER := 20; 
BEGIN
    FOR r IN 
        SELECT * FROM merkle_queue 
        WHERE processed = FALSE 
        ORDER BY id ASC 
        LIMIT batch_limit
        FOR UPDATE SKIP LOCKED 
    LOOP
        PERFORM pg_advisory_xact_lock(hashtext(r.table_name));

        curr_level := 0;
        curr_pos := r.row_id;

        IF r.operation = 'D' THEN
            curr_hash := ZERO_HASH;
        ELSE
            row_data := NULL;

            IF r.table_name = 'pacientes' THEN
                SELECT encode(digest(
                    COALESCE(id::text, '') || 
                    COALESCE(nombre, '') || 
                    COALESCE(fecha_nacimiento::text, ''), 
                    'sha256'), 'hex')
                INTO row_data
                FROM pacientes WHERE id = r.row_id;

            ELSIF r.table_name = 'medicos' THEN
                SELECT encode(digest(
                    COALESCE(id::text, '') || 
                    COALESCE(nombre, '') || 
                    COALESCE(especialidad, ''), 
                    'sha256'), 'hex')
                INTO row_data
                FROM medicos WHERE id = r.row_id;

            ELSIF r.table_name = 'consultas' THEN
                SELECT encode(digest(
                    COALESCE(id::text, '') || 
                    COALESCE(paciente_id::text, '') || 
                    COALESCE(medico_id::text, '') || 
                    COALESCE(fecha::text, '') || 
                    COALESCE(diagnostico, '') || 
                    COALESCE(tratamiento, ''), 
                    'sha256'), 'hex')
                INTO row_data
                FROM consultas WHERE id = r.row_id;
            END IF;
            
            IF row_data IS NOT NULL THEN
                curr_hash := decode(row_data, 'hex');
            ELSE
                curr_hash := ZERO_HASH;
            END IF;
        END IF;

        INSERT INTO merkle_nodes (tree_name, level, position, hash_value)
        VALUES (r.table_name, 0, curr_pos, curr_hash)
        ON CONFLICT (tree_name, level, position) 
        DO UPDATE SET hash_value = EXCLUDED.hash_value;

        WHILE curr_level < MAX_LEVEL LOOP
            sibling_pos := curr_pos # 1; 

            SELECT hash_value INTO sibling_hash
            FROM merkle_nodes
            WHERE tree_name = r.table_name 
                AND level = curr_level 
                AND position = sibling_pos;

            IF sibling_hash IS NULL THEN 
                sibling_hash := ZERO_HASH; 
            END IF;

            IF (curr_pos % 2 = 0) THEN
                left_hash := curr_hash; 
                right_hash := sibling_hash;
            ELSE
                left_hash := sibling_hash; 
                right_hash := curr_hash;
            END IF;

            curr_hash := digest(left_hash || right_hash, 'sha256');
            curr_level := curr_level + 1;
            curr_pos := curr_pos / 2; 

            INSERT INTO merkle_nodes (tree_name, level, position, hash_value)
            VALUES (r.table_name, curr_level, curr_pos, curr_hash)
            ON CONFLICT (tree_name, level, position) 
            DO UPDATE SET hash_value = EXCLUDED.hash_value;
        END LOOP;

        INSERT INTO table_roots (table_name, current_root_hash, 
                                last_update, total_leaves)
        VALUES (r.table_name, curr_hash, NOW(), 0)
        ON CONFLICT (table_name) 
        DO UPDATE SET current_root_hash = EXCLUDED.current_root_hash, 
                     last_update = NOW();

        UPDATE merkle_queue SET processed = TRUE WHERE id = r.id;
    END LOOP;
END;
$$;
