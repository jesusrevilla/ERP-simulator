-- =====================================================================
--  ECO de Hojas de Ruta - funciones y triggers - 184219
--  Requiere: Rutas/Scheme.sql y 01_eco_schema.sql
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- 1. Auditoria generica (hoja_ruta y hoja_ruta_operacion)
-- ---------------------------------------------------------------------
-- TG_ARGV[0] = nombre de la llave primaria de la tabla auditada.
CREATE FUNCTION fn_eco_auditar() RETURNS trigger AS $$
DECLARE
    v_old     JSONB := CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END;
    v_new     JSONB := CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END;
    v_fila    JSONB := COALESCE(v_new, v_old);
    v_cambios JSONB;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        SELECT jsonb_object_agg(n.key, jsonb_build_array(o.value, n.value))
          INTO v_cambios
          FROM jsonb_each(v_new) n
          JOIN jsonb_each(v_old) o USING (key)
         WHERE n.value IS DISTINCT FROM o.value;
        IF v_cambios IS NULL THEN
            RETURN NULL;  -- UPDATE sin cambios reales: no se registra
        END IF;
    END IF;

    INSERT INTO eco_auditoria (tabla, operacion, registro_id, hoja_ruta_id, eco_id,
                               datos_anteriores, datos_nuevos, cambios)
    VALUES (TG_TABLE_NAME, left(TG_OP, 1), (v_fila ->> TG_ARGV[0])::INTEGER,
            (v_fila ->> 'hoja_ruta_id')::INTEGER,
            NULLIF(current_setting('erp.eco_id', true), '')::INTEGER,
            v_old, v_new, v_cambios);
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_eco_auditar_hoja_ruta
AFTER INSERT OR UPDATE OR DELETE ON hoja_ruta
FOR EACH ROW EXECUTE FUNCTION fn_eco_auditar('hoja_ruta_id');

CREATE TRIGGER tr_eco_auditar_operacion
AFTER INSERT OR UPDATE OR DELETE ON hoja_ruta_operacion
FOR EACH ROW EXECUTE FUNCTION fn_eco_auditar('hoja_ruta_operacion_id');

-- ---------------------------------------------------------------------
-- 2. RN-13: solo una hoja en BORRADOR se edita; lo demas pasa por un ECO
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_eco_proteger_version() RETURNS trigger AS $$
DECLARE
    v_fila    JSONB := to_jsonb(COALESCE(NEW, OLD));
    v_hoja_id INTEGER;
    v_hoja    hoja_ruta%ROWTYPE;
BEGIN
    IF TG_TABLE_NAME = 'hoja_ruta_operacion' THEN
        v_hoja_id := (v_fila ->> 'hoja_ruta_id')::INTEGER;
    ELSE
        SELECT o.hoja_ruta_id INTO v_hoja_id
          FROM hoja_ruta_operacion o
         WHERE o.hoja_ruta_operacion_id = (v_fila ->> 'hoja_ruta_operacion_id')::INTEGER;
    END IF;

    -- Si la hoja ya no existe (borrado en cascada) no hay nada que proteger
    SELECT * INTO v_hoja FROM hoja_ruta WHERE hoja_ruta_id = v_hoja_id;
    IF FOUND AND v_hoja.estatus <> 'BORRADOR' THEN
        RAISE EXCEPTION 'RN-13: la hoja % version % esta en estatus %; los cambios se registran con un ECO',
            v_hoja.numero, v_hoja.version, v_hoja.estatus;
    END IF;
    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_eco_proteger_operacion
BEFORE INSERT OR UPDATE OR DELETE ON hoja_ruta_operacion
FOR EACH ROW EXECUTE FUNCTION fn_eco_proteger_version();

CREATE TRIGGER tr_eco_proteger_operacion_material
BEFORE INSERT OR UPDATE OR DELETE ON hoja_ruta_operacion_material
FOR EACH ROW EXECUTE FUNCTION fn_eco_proteger_version();

CREATE TRIGGER tr_eco_proteger_operacion_recurso
BEFORE INSERT OR UPDATE OR DELETE ON hoja_ruta_operacion_recurso
FOR EACH ROW EXECUTE FUNCTION fn_eco_proteger_version();

-- ---------------------------------------------------------------------
-- 3. Alta del ECO: parte de la ultima version liberada
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_eco_validar_alta() RETURNS trigger AS $$
DECLARE
    v_base hoja_ruta%ROWTYPE;
BEGIN
    SELECT * INTO v_base FROM hoja_ruta WHERE hoja_ruta_id = NEW.hoja_ruta_id;

    IF v_base.estatus <> 'LIBERADA' THEN
        RAISE EXCEPTION 'El ECO % debe partir de una hoja LIBERADA (la hoja % v% esta %)',
            NEW.folio, v_base.numero, v_base.version, v_base.estatus;
    END IF;

    IF EXISTS (SELECT 1 FROM hoja_ruta
               WHERE numero = v_base.numero AND version > v_base.version) THEN
        RAISE EXCEPTION 'El ECO % parte de la version % de %, pero ya existe una version posterior',
            NEW.folio, v_base.version, v_base.numero;
    END IF;

    IF NEW.fecha_efectividad <= v_base.vigente_desde THEN
        RAISE EXCEPTION 'La efectividad % del ECO % debe ser posterior al inicio de vigencia de la version base (%)',
            NEW.fecha_efectividad, NEW.folio, v_base.vigente_desde;
    END IF;

    -- Solo un ECO en proceso por version base
    IF EXISTS (SELECT 1 FROM eco_solicitud
               WHERE hoja_ruta_id = NEW.hoja_ruta_id
                 AND estatus IN ('ABIERTA', 'EN_REVISION', 'APROBADA')) THEN
        RAISE EXCEPTION 'Ya existe un ECO en proceso para la hoja % version %',
            v_base.numero, v_base.version;
    END IF;

    NEW.estatus := 'ABIERTA';
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_eco_validar_alta
BEFORE INSERT ON eco_solicitud
FOR EACH ROW EXECUTE FUNCTION fn_eco_validar_alta();

-- ---------------------------------------------------------------------
-- 4. Transiciones de estatus del ECO
-- ---------------------------------------------------------------------
--   ABIERTA     -> EN_REVISION | CANCELADA
--   EN_REVISION -> APROBADA | RECHAZADA | ABIERTA
--   APROBADA    -> IMPLEMENTADA (solo fn_eco_implementar) | CANCELADA
--   RECHAZADA, IMPLEMENTADA, CANCELADA: finales
CREATE FUNCTION fn_eco_validar_transicion() RETURNS trigger AS $$
BEGIN
    IF NEW.estatus = OLD.estatus THEN
        RETURN NEW;
    END IF;

    IF NOT (   (OLD.estatus = 'ABIERTA'     AND NEW.estatus IN ('EN_REVISION', 'CANCELADA'))
            OR (OLD.estatus = 'EN_REVISION' AND NEW.estatus IN ('APROBADA', 'RECHAZADA', 'ABIERTA'))
            OR (OLD.estatus = 'APROBADA'    AND NEW.estatus IN ('IMPLEMENTADA', 'CANCELADA'))) THEN
        RAISE EXCEPTION 'Transicion no permitida del ECO %: % -> %', OLD.folio, OLD.estatus, NEW.estatus;
    END IF;

    IF NEW.estatus = 'EN_REVISION'
       AND NOT EXISTS (SELECT 1 FROM eco_detalle WHERE eco_id = NEW.eco_id) THEN
        RAISE EXCEPTION 'El ECO % no tiene detalle de cambios', NEW.folio;
    END IF;

    IF NEW.estatus = 'APROBADA' THEN
        NEW.aprobado_en := COALESCE(NEW.aprobado_en, CURRENT_TIMESTAMP);
    END IF;

    IF NEW.estatus = 'IMPLEMENTADA'
       AND current_setting('erp.eco_id', true) IS DISTINCT FROM NEW.eco_id::TEXT THEN
        RAISE EXCEPTION 'El ECO % solo se implementa con fn_eco_implementar', NEW.folio;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_eco_validar_transicion
BEFORE UPDATE OF estatus ON eco_solicitud
FOR EACH ROW EXECUTE FUNCTION fn_eco_validar_transicion();

-- ---------------------------------------------------------------------
-- 5. Detalle del ECO: coherente con la version base
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_eco_validar_detalle() RETURNS trigger AS $$
DECLARE
    v_eco      eco_solicitud%ROWTYPE;
    v_existe   BOOLEAN;
BEGIN
    SELECT * INTO v_eco FROM eco_solicitud
     WHERE eco_id = COALESCE(NEW.eco_id, OLD.eco_id);

    IF v_eco.estatus <> 'ABIERTA' THEN
        RAISE EXCEPTION 'El detalle del ECO % solo se edita en estatus ABIERTA (esta %)',
            v_eco.folio, v_eco.estatus;
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;

    SELECT EXISTS (SELECT 1 FROM hoja_ruta_operacion
                   WHERE hoja_ruta_id = v_eco.hoja_ruta_id
                     AND etapa_ruta_id = NEW.etapa_ruta_id)
      INTO v_existe;

    IF NEW.accion = 'AGREGAR' AND v_existe THEN
        RAISE EXCEPTION 'La etapa % ya existe en la version base; use MODIFICAR', NEW.etapa_ruta_id;
    END IF;
    IF NEW.accion IN ('MODIFICAR', 'ELIMINAR') AND NOT v_existe THEN
        RAISE EXCEPTION 'La etapa % no existe en la version base', NEW.etapa_ruta_id;
    END IF;

    IF NEW.centro_trabajo_id IS NOT NULL
       AND NOT (SELECT activo FROM centro_trabajo WHERE centro_trabajo_id = NEW.centro_trabajo_id) THEN
        RAISE EXCEPTION 'El centro de trabajo % esta inactivo', NEW.centro_trabajo_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_eco_validar_detalle
BEFORE INSERT OR UPDATE OR DELETE ON eco_detalle
FOR EACH ROW EXECUTE FUNCTION fn_eco_validar_detalle();

-- ---------------------------------------------------------------------
-- 6. Al liberar una version se cierra la vigencia de la anterior
-- ---------------------------------------------------------------------
-- Las versiones anteriores siguen LIBERADAS con vigente_hasta cerrada, asi
-- RN-14 escoge la correcta por fecha y las ordenes viejas conservan su ruta (F3).
CREATE FUNCTION fn_eco_cerrar_vigencia_anterior() RETURNS trigger AS $$
BEGIN
    UPDATE hoja_ruta
       SET vigente_hasta = NEW.vigente_desde - 1
     WHERE numero = NEW.numero
       AND hoja_ruta_id <> NEW.hoja_ruta_id
       AND liberado_en IS NOT NULL
       AND vigente_desde < NEW.vigente_desde
       AND (vigente_hasta IS NULL OR vigente_hasta >= NEW.vigente_desde);

    IF EXISTS (
        SELECT 1 FROM hoja_ruta h
        WHERE h.numero = NEW.numero
          AND h.hoja_ruta_id <> NEW.hoja_ruta_id
          AND h.liberado_en IS NOT NULL
          AND h.vigente_desde <= COALESCE(NEW.vigente_hasta, 'infinity'::DATE)
          AND NEW.vigente_desde <= COALESCE(h.vigente_hasta, 'infinity'::DATE)
    ) THEN
        RAISE EXCEPTION 'La vigencia de % version % se traslapa con otra version liberada',
            NEW.numero, NEW.version;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_eco_cerrar_vigencia_anterior
AFTER UPDATE OF estatus ON hoja_ruta
FOR EACH ROW WHEN (NEW.estatus = 'LIBERADA' AND OLD.estatus <> 'LIBERADA')
EXECUTE FUNCTION fn_eco_cerrar_vigencia_anterior();

-- ---------------------------------------------------------------------
-- 7. Funciones de consulta
-- ---------------------------------------------------------------------
-- Costo estandar de una operacion: (preparacion + ejecucion) en horas x costo/hora
CREATE FUNCTION fn_eco_costo_estandar(p_preparacion NUMERIC, p_ejecucion NUMERIC,
                                      p_costo_hora NUMERIC)
RETURNS NUMERIC AS $$
    SELECT round((p_preparacion + p_ejecucion) / 60.0 * p_costo_hora, 2);
$$ LANGUAGE sql IMMUTABLE;

-- Diferencias operacion por operacion entre dos versiones (se empatan por etapa)
CREATE FUNCTION fn_eco_comparar_versiones(p_hoja_base INTEGER, p_hoja_nueva INTEGER)
RETURNS TABLE (
    etapa           VARCHAR,
    cambio          VARCHAR,
    secuencia_base  INTEGER,
    secuencia_nueva INTEGER,
    centro_base     VARCHAR,
    centro_nuevo    VARCHAR,
    tiempo_base     NUMERIC,
    tiempo_nuevo    NUMERIC,
    delta_min       NUMERIC,
    costo_base      NUMERIC,
    costo_nuevo     NUMERIC,
    delta_costo     NUMERIC
) AS $$
    WITH a AS (
        SELECT o.*, c.codigo AS centro, c.costo_hora
        FROM hoja_ruta_operacion o
        JOIN centro_trabajo c USING (centro_trabajo_id)
        WHERE o.hoja_ruta_id = p_hoja_base
    ), b AS (
        SELECT o.*, c.codigo AS centro, c.costo_hora
        FROM hoja_ruta_operacion o
        JOIN centro_trabajo c USING (centro_trabajo_id)
        WHERE o.hoja_ruta_id = p_hoja_nueva
    )
    SELECT e.codigo,
           CASE
               WHEN a.etapa_ruta_id IS NULL THEN 'AGREGADA'
               WHEN b.etapa_ruta_id IS NULL THEN 'ELIMINADA'
               WHEN (a.centro_trabajo_id, a.tiempo_preparacion_min, a.tiempo_ejecucion_min,
                     a.dias_espera, a.descripcion)
                    IS DISTINCT FROM
                    (b.centro_trabajo_id, b.tiempo_preparacion_min, b.tiempo_ejecucion_min,
                     b.dias_espera, b.descripcion) THEN 'MODIFICADA'
               WHEN a.secuencia <> b.secuencia THEN 'REORDENADA'
               ELSE 'SIN_CAMBIO'
           END::VARCHAR,
           a.secuencia, b.secuencia, a.centro, b.centro,
           a.tiempo_preparacion_min + a.tiempo_ejecucion_min,
           b.tiempo_preparacion_min + b.tiempo_ejecucion_min,
           COALESCE(b.tiempo_preparacion_min + b.tiempo_ejecucion_min, 0)
             - COALESCE(a.tiempo_preparacion_min + a.tiempo_ejecucion_min, 0),
           fn_eco_costo_estandar(a.tiempo_preparacion_min, a.tiempo_ejecucion_min, a.costo_hora),
           fn_eco_costo_estandar(b.tiempo_preparacion_min, b.tiempo_ejecucion_min, b.costo_hora),
           COALESCE(fn_eco_costo_estandar(b.tiempo_preparacion_min, b.tiempo_ejecucion_min, b.costo_hora), 0)
             - COALESCE(fn_eco_costo_estandar(a.tiempo_preparacion_min, a.tiempo_ejecucion_min, a.costo_hora), 0)
    FROM a
    FULL JOIN b ON b.etapa_ruta_id = a.etapa_ruta_id
    JOIN etapa_ruta e ON e.etapa_ruta_id = COALESCE(a.etapa_ruta_id, b.etapa_ruta_id)
    ORDER BY COALESCE(b.secuencia, a.secuencia), a.secuencia NULLS FIRST;
$$ LANGUAGE sql STABLE;

-- Version que aplicaba a una fecha (consulta "as-of" sobre el historial)
CREATE FUNCTION fn_eco_ruta_vigente(p_numero VARCHAR, p_fecha DATE)
RETURNS TABLE (
    hoja_ruta_id     INTEGER,
    version          INTEGER,
    estatus          VARCHAR,
    vigente_desde    DATE,
    vigente_hasta    DATE,
    tiempo_total_min NUMERIC
) AS $$
    SELECT h.hoja_ruta_id, h.version, h.estatus, h.vigente_desde, h.vigente_hasta, h.tiempo_total_min
    FROM hoja_ruta h
    WHERE h.numero = p_numero
      AND h.liberado_en IS NOT NULL
      AND h.vigente_desde <= p_fecha
      AND (h.vigente_hasta IS NULL OR h.vigente_hasta >= p_fecha)
    ORDER BY h.version DESC
    LIMIT 1;
$$ LANGUAGE sql STABLE;

-- Minutos que el ECO agrega (+) o quita (-) al Total Run Time de la version base
CREATE FUNCTION fn_eco_delta_tiempo(p_eco_id INTEGER) RETURNS NUMERIC AS $$
    SELECT COALESCE(SUM(
        CASE d.accion
            WHEN 'AGREGAR'  THEN COALESCE(d.tiempo_preparacion_min, 0) + d.tiempo_ejecucion_min
            WHEN 'ELIMINAR' THEN -(o.tiempo_preparacion_min + o.tiempo_ejecucion_min)
            ELSE COALESCE(d.tiempo_preparacion_min, o.tiempo_preparacion_min)
               + COALESCE(d.tiempo_ejecucion_min, o.tiempo_ejecucion_min)
               - (o.tiempo_preparacion_min + o.tiempo_ejecucion_min)
        END), 0)
    FROM eco_detalle d
    JOIN eco_solicitud s ON s.eco_id = d.eco_id
    LEFT JOIN hoja_ruta_operacion o
           ON o.hoja_ruta_id = s.hoja_ruta_id AND o.etapa_ruta_id = d.etapa_ruta_id
    WHERE d.eco_id = p_eco_id;
$$ LANGUAGE sql STABLE;

-- Ordenes abiertas que usan la version base y que hacer con cada una (F3)
CREATE FUNCTION fn_eco_impacto_ordenes(p_eco_id INTEGER)
RETURNS TABLE (
    folio           VARCHAR,
    estatus         VARCHAR,
    fecha_inicio    DATE,
    cantidad        NUMERIC,
    delta_min_ruta  NUMERIC,
    accion_sugerida VARCHAR
) AS $$
    SELECT o.folio, o.estatus, o.fecha_inicio, o.cantidad,
           fn_eco_delta_tiempo(s.eco_id),
           CASE
               WHEN o.estatus = 'LIBERADA'
                   THEN 'CONSERVAR: la orden liberada mantiene su ruta (F3)'
               WHEN o.fecha_inicio >= s.fecha_efectividad
                   THEN 'RECREAR: inicia despues de la efectividad del ECO'
               ELSE 'CONSERVAR: inicia antes de la efectividad del ECO'
           END::VARCHAR
    FROM eco_solicitud s
    JOIN orden_produccion o ON o.hoja_ruta_id = s.hoja_ruta_id
    WHERE s.eco_id = p_eco_id
      AND o.estatus IN ('PLANIFICADA', 'LIBERADA')
    ORDER BY o.fecha_inicio, o.folio;
$$ LANGUAGE sql STABLE;

-- ---------------------------------------------------------------------
-- 8. Implementacion del ECO: genera la version siguiente en BORRADOR
-- ---------------------------------------------------------------------
-- Copia la version base, aplica el detalle, reenumera la secuencia 1..n
-- (C1 / D3) y copia materiales, recursos y asignaciones por etapa.
-- La nueva version sigue el flujo normal: revision y liberacion (RN-12).
CREATE FUNCTION fn_eco_implementar(p_eco_id INTEGER, p_usuario_id INTEGER)
RETURNS INTEGER AS $$
DECLARE
    v_eco   eco_solicitud%ROWTYPE;
    v_base  hoja_ruta%ROWTYPE;
    v_nueva INTEGER;
BEGIN
    SELECT * INTO v_eco FROM eco_solicitud WHERE eco_id = p_eco_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe el ECO %', p_eco_id;
    END IF;
    IF v_eco.estatus <> 'APROBADA' THEN
        RAISE EXCEPTION 'El ECO % esta en estatus %; solo se implementa APROBADA',
            v_eco.folio, v_eco.estatus;
    END IF;

    SELECT * INTO v_base FROM hoja_ruta WHERE hoja_ruta_id = v_eco.hoja_ruta_id;
    IF EXISTS (SELECT 1 FROM hoja_ruta WHERE numero = v_base.numero AND version > v_base.version) THEN
        RAISE EXCEPTION 'Ya existe una version posterior a % v%', v_base.numero, v_base.version;
    END IF;
    IF EXISTS (SELECT 1 FROM hoja_ruta_operacion WHERE hoja_ruta_id = v_base.hoja_ruta_id
               GROUP BY etapa_ruta_id HAVING count(*) > 1) THEN
        RAISE EXCEPTION 'La version base repite etapas; no se puede comparar por etapa';
    END IF;

    -- Todo lo que se audite a partir de aqui queda ligado al ECO
    PERFORM set_config('erp.eco_id', p_eco_id::TEXT, true);

    INSERT INTO hoja_ruta (numero, version, descripcion, estatus, vigente_desde,
                           hoja_origen_id, creado_por)
    VALUES (v_base.numero, v_base.version + 1, v_base.descripcion, 'BORRADOR',
            v_eco.fecha_efectividad, v_base.hoja_ruta_id, p_usuario_id)
    RETURNING hoja_ruta_id INTO v_nueva;

    -- Clave de orden: la base usa secuencia*10; un destino se coloca antes
    -- (al subir o agregar) o despues (al bajar) de quien ocupa esa posicion.
    INSERT INTO hoja_ruta_operacion (hoja_ruta_id, secuencia, etapa_ruta_id, centro_trabajo_id,
                                     descripcion, tiempo_preparacion_min, tiempo_ejecucion_min,
                                     dias_espera)
    SELECT v_nueva, row_number() OVER (ORDER BY x.orden, x.etapa_ruta_id),
           x.etapa_ruta_id, x.centro_trabajo_id, x.descripcion,
           x.tiempo_preparacion_min, x.tiempo_ejecucion_min, x.dias_espera
    FROM (
        SELECT o.etapa_ruta_id,
               COALESCE(d.centro_trabajo_id, o.centro_trabajo_id)           AS centro_trabajo_id,
               COALESCE(d.descripcion, o.descripcion)                       AS descripcion,
               COALESCE(d.tiempo_preparacion_min, o.tiempo_preparacion_min) AS tiempo_preparacion_min,
               COALESCE(d.tiempo_ejecucion_min, o.tiempo_ejecucion_min)     AS tiempo_ejecucion_min,
               COALESCE(d.dias_espera, o.dias_espera)                       AS dias_espera,
               CASE
                   WHEN d.secuencia_destino IS NULL THEN o.secuencia * 10
                   WHEN d.secuencia_destino > o.secuencia THEN d.secuencia_destino * 10 + 5
                   ELSE d.secuencia_destino * 10 - 5
               END AS orden
        FROM hoja_ruta_operacion o
        LEFT JOIN eco_detalle d ON d.eco_id = p_eco_id AND d.etapa_ruta_id = o.etapa_ruta_id
        WHERE o.hoja_ruta_id = v_base.hoja_ruta_id
          AND d.accion IS DISTINCT FROM 'ELIMINAR'
        UNION ALL
        SELECT d.etapa_ruta_id, d.centro_trabajo_id, d.descripcion,
               COALESCE(d.tiempo_preparacion_min, 0), d.tiempo_ejecucion_min,
               COALESCE(d.dias_espera, 0), d.secuencia_destino * 10 - 5
        FROM eco_detalle d
        WHERE d.eco_id = p_eco_id AND d.accion = 'AGREGAR'
    ) x;

    INSERT INTO hoja_ruta_operacion_material (hoja_ruta_operacion_id, material_id,
                                              cantidad_base, almacen_id)
    SELECT n.hoja_ruta_operacion_id, m.material_id, m.cantidad_base, m.almacen_id
    FROM hoja_ruta_operacion n
    JOIN hoja_ruta_operacion b
      ON b.hoja_ruta_id = v_base.hoja_ruta_id AND b.etapa_ruta_id = n.etapa_ruta_id
    JOIN hoja_ruta_operacion_material m ON m.hoja_ruta_operacion_id = b.hoja_ruta_operacion_id
    WHERE n.hoja_ruta_id = v_nueva;

    INSERT INTO hoja_ruta_operacion_recurso (hoja_ruta_operacion_id, recurso_id, horas_base)
    SELECT n.hoja_ruta_operacion_id, r.recurso_id, r.horas_base
    FROM hoja_ruta_operacion n
    JOIN hoja_ruta_operacion b
      ON b.hoja_ruta_id = v_base.hoja_ruta_id AND b.etapa_ruta_id = n.etapa_ruta_id
    JOIN hoja_ruta_operacion_recurso r ON r.hoja_ruta_operacion_id = b.hoja_ruta_operacion_id
    WHERE n.hoja_ruta_id = v_nueva;

    INSERT INTO hoja_ruta_asignacion (hoja_ruta_id, material_id, lote_minimo, lote_maximo)
    SELECT v_nueva, a.material_id, a.lote_minimo, a.lote_maximo
    FROM hoja_ruta_asignacion a
    WHERE a.hoja_ruta_id = v_base.hoja_ruta_id;

    -- RF-07: el historial de la hoja registra el origen de la version
    INSERT INTO hoja_ruta_historial (hoja_ruta_id, estatus_anterior, estatus_nuevo, usuario_id, motivo)
    VALUES (v_nueva, NULL, 'BORRADOR', p_usuario_id,
            format('Version %s creada por el ECO %s', v_base.version + 1, v_eco.folio));

    UPDATE eco_solicitud
       SET estatus = 'IMPLEMENTADA',
           hoja_ruta_nueva_id = v_nueva,
           implementado_en = CURRENT_TIMESTAMP
     WHERE eco_id = p_eco_id;

    PERFORM set_config('erp.eco_id', '', true);
    RETURN v_nueva;
END;
$$ LANGUAGE plpgsql;

COMMIT;
