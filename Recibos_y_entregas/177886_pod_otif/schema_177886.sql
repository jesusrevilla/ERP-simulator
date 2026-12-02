-- ============================================================================
-- Proyecto Integrador Base de Datos - Matrícula: 177886
-- Módulo: Control de Envíos, Pruebas de Entrega (POD) y Cumplimiento OTIF
-- Motor: PostgreSQL 16
-- ============================================================================

DROP VIEW IF EXISTS vw_guias_riesgo_sla_177886 CASCADE;
DROP VIEW IF EXISTS vw_ranking_otif_transportistas_177886 CASCADE;

DROP TABLE IF EXISTS incidencias_entrega_177886 CASCADE;
DROP TABLE IF EXISTS pruebas_entrega_pod_177886 CASCADE;
DROP TABLE IF EXISTS eventos_transito_177886 CASCADE;
DROP TABLE IF EXISTS guias_embarque_177886 CASCADE;
DROP TABLE IF EXISTS zonas_entrega_177886 CASCADE;
DROP TABLE IF EXISTS transportistas_177886 CASCADE;

-- ----------------------------------------------------------------------------
-- 1. TABLAS PRINCIPALES (6 ENTIDADES)
-- ----------------------------------------------------------------------------

CREATE TABLE transportistas_177886 (
    transportista_id SERIAL PRIMARY KEY,
    codigo           VARCHAR(20) NOT NULL UNIQUE,
    nombre           VARCHAR(120) NOT NULL,
    tipo_servicio    VARCHAR(30) NOT NULL
                     CHECK (tipo_servicio IN ('DEDICADO', 'ESTANDAR', 'ECONOMICO')),
    activo           BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE zonas_entrega_177886 (
    zona_id       SERIAL PRIMARY KEY,
    codigo_zona   VARCHAR(20) NOT NULL UNIQUE,
    nombre        VARCHAR(120) NOT NULL,
    sla_horas_max INTEGER NOT NULL CHECK (sla_horas_max > 0)
);

CREATE TABLE guias_embarque_177886 (
    guia_id           SERIAL PRIMARY KEY,
    folio_guia        VARCHAR(30) NOT NULL UNIQUE,
    folio_entrega_ref VARCHAR(30) NOT NULL,
    cliente           VARCHAR(120) NOT NULL,
    transportista_id  INTEGER NOT NULL REFERENCES transportistas_177886(transportista_id),
    zona_id           INTEGER NOT NULL REFERENCES zonas_entrega_177886(zona_id),
    bultos_enviados   INTEGER NOT NULL CHECK (bultos_enviados > 0),
    fecha_despacho    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_compromiso  TIMESTAMPTZ NOT NULL,
    estatus           VARCHAR(20) NOT NULL DEFAULT 'EN_TRANSITO'
                      CHECK (estatus IN ('EN_TRANSITO', 'ENTREGADA', 'CON_INCIDENCIA', 'CANCELADA')),
    CONSTRAINT chk_fechas_guia_177886
        CHECK (fecha_compromiso >= fecha_despacho)
);

CREATE TABLE eventos_transito_177886 (
    evento_id     SERIAL PRIMARY KEY,
    guia_id       INTEGER NOT NULL REFERENCES guias_embarque_177886(guia_id),
    ubicacion     VARCHAR(120) NOT NULL,
    tipo_evento   VARCHAR(30) NOT NULL
                  CHECK (tipo_evento IN ('SALIDA_PLANTA', 'EN_RUTA', 'DEMORA_TRANSITO', 'EN_DESTINO')),
    fecha_evento  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    observaciones TEXT
);

CREATE TABLE pruebas_entrega_pod_177886 (
    pod_id             SERIAL PRIMARY KEY,
    guia_id            INTEGER NOT NULL UNIQUE REFERENCES guias_embarque_177886(guia_id),
    receptor_nombre    VARCHAR(120) NOT NULL,
    bultos_recibidos   INTEGER NOT NULL CHECK (bultos_recibidos >= 0),
    fecha_entrega_real TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cumplio_tiempo     BOOLEAN NOT NULL,
    cumplio_completo   BOOLEAN NOT NULL,
    es_otif            BOOLEAN NOT NULL
);

CREATE TABLE incidencias_entrega_177886 (
    incidencia_id    SERIAL PRIMARY KEY,
    folio_incidencia VARCHAR(40) NOT NULL UNIQUE,
    guia_id          INTEGER NOT NULL REFERENCES guias_embarque_177886(guia_id),
    transportista_id INTEGER NOT NULL REFERENCES transportistas_177886(transportista_id),
    tipo_incidencia  VARCHAR(30) NOT NULL
                     CHECK (tipo_incidencia IN ('RETRASO_SLA', 'FALTANTE_BULTOS', 'RETRASO_Y_FALTANTE')),
    bultos_faltantes INTEGER NOT NULL DEFAULT 0 CHECK (bultos_faltantes >= 0),
    estatus          VARCHAR(20) NOT NULL DEFAULT 'ABIERTA'
                     CHECK (estatus IN ('ABIERTA', 'RESUELTA')),
    fecha_registro   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ----------------------------------------------------------------------------
-- 2. ÍNDICES DE RENDIMIENTO
-- ----------------------------------------------------------------------------

CREATE INDEX idx_guias_transportista_zona_177886
    ON guias_embarque_177886 (transportista_id, zona_id);

CREATE INDEX idx_guias_estatus_compromiso_177886
    ON guias_embarque_177886 (estatus, fecha_compromiso);

CREATE INDEX idx_eventos_guia_fecha_177886
    ON eventos_transito_177886 (guia_id, fecha_evento);

CREATE INDEX idx_incidencias_estatus_177886
    ON incidencias_entrega_177886 (estatus, transportista_id);

-- ----------------------------------------------------------------------------
-- 3. TRIGGERS DE INTEGRIDAD
-- ----------------------------------------------------------------------------

-- Regla 1: Bloquear nuevos eventos sobre guías ya ENTREGADA o CANCELADA
CREATE OR REPLACE FUNCTION fn_validar_evento_transito_177886()
RETURNS TRIGGER AS $$
DECLARE
    v_estatus VARCHAR(20);
    v_folio   VARCHAR(30);
BEGIN
    SELECT folio_guia, estatus
      INTO v_folio, v_estatus
      FROM guias_embarque_177886
     WHERE guia_id = NEW.guia_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'La guía con ID % no existe.', NEW.guia_id;
    END IF;

    IF v_estatus IN ('ENTREGADA', 'CANCELADA') THEN
        RAISE EXCEPTION 'Evento bloqueado: la guía % tiene estatus %.', v_folio, v_estatus;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validar_evento_transito_177886
BEFORE INSERT ON eventos_transito_177886
FOR EACH ROW
EXECUTE FUNCTION fn_validar_evento_transito_177886();

-- Regla 2: Bloquear POD sobre guías CANCELADA o con bultos_recibidos > bultos_enviados
CREATE OR REPLACE FUNCTION fn_validar_pod_177886()
RETURNS TRIGGER AS $$
DECLARE
    v_guia RECORD;
BEGIN
    SELECT folio_guia, bultos_enviados, estatus
      INTO v_guia
      FROM guias_embarque_177886
     WHERE guia_id = NEW.guia_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'La guía con ID % no existe.', NEW.guia_id;
    END IF;

    IF v_guia.estatus = 'CANCELADA' THEN
        RAISE EXCEPTION 'POD bloqueado: la guía % está CANCELADA.', v_guia.folio_guia;
    END IF;

    IF NEW.bultos_recibidos > v_guia.bultos_enviados THEN
        RAISE EXCEPTION 'POD bloqueado: bultos recibidos (%) excede bultos enviados (%).',
            NEW.bultos_recibidos, v_guia.bultos_enviados;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validar_pod_177886
BEFORE INSERT ON pruebas_entrega_pod_177886
FOR EACH ROW
EXECUTE FUNCTION fn_validar_pod_177886();

-- ----------------------------------------------------------------------------
-- 4. PROCEDIMIENTO ALMACENADO: REGISTRO DE POD, CÁLCULO OTIF E INCIDENCIAS
-- ----------------------------------------------------------------------------

-- Regla 3: Calcula OTIF, actualiza la guía y crea incidencia automática si falla tiempo o bultos
CREATE OR REPLACE PROCEDURE sp_registrar_pod(
    p_guia_id            INTEGER,
    p_receptor_nombre    VARCHAR,
    p_bultos_recibidos   INTEGER,
    p_fecha_entrega_real TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_guia            RECORD;
    v_cumplio_tiempo  BOOLEAN;
    v_cumplio_comp    BOOLEAN;
    v_es_otif         BOOLEAN;
    v_tipo_incidencia VARCHAR(30);
    v_faltantes       INTEGER;
    v_folio_inc       VARCHAR(40);
BEGIN
    SELECT guia_id, folio_guia, transportista_id, bultos_enviados, fecha_compromiso, estatus
      INTO v_guia
      FROM guias_embarque_177886
     WHERE guia_id = p_guia_id
       FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'No existe la guía con ID %.', p_guia_id;
    END IF;

    IF v_guia.estatus <> 'EN_TRANSITO' THEN
        RAISE EXCEPTION 'La guía % no está EN_TRANSITO (estatus actual: %).',
            v_guia.folio_guia, v_guia.estatus;
    END IF;

    IF p_bultos_recibidos < 0 OR p_bultos_recibidos > v_guia.bultos_enviados THEN
        RAISE EXCEPTION 'Bultos recibidos (%) fuera de rango válido (0 a %).',
            p_bultos_recibidos, v_guia.bultos_enviados;
    END IF;

    v_cumplio_tiempo := (p_fecha_entrega_real <= v_guia.fecha_compromiso);
    v_cumplio_comp   := (p_bultos_recibidos = v_guia.bultos_enviados);
    v_es_otif        := (v_cumplio_tiempo AND v_cumplio_comp);

    INSERT INTO pruebas_entrega_pod_177886 (
        guia_id, receptor_nombre, bultos_recibidos, fecha_entrega_real,
        cumplio_tiempo, cumplio_completo, es_otif
    ) VALUES (
        p_guia_id, p_receptor_nombre, p_bultos_recibidos, p_fecha_entrega_real,
        v_cumplio_tiempo, v_cumplio_comp, v_es_otif
    );

    UPDATE guias_embarque_177886
       SET estatus = CASE WHEN v_es_otif THEN 'ENTREGADA' ELSE 'CON_INCIDENCIA' END
     WHERE guia_id = p_guia_id;

    IF NOT v_es_otif THEN
        v_faltantes := v_guia.bultos_enviados - p_bultos_recibidos;
        v_tipo_incidencia := CASE
            WHEN (NOT v_cumplio_tiempo) AND (NOT v_cumplio_comp) THEN 'RETRASO_Y_FALTANTE'
            WHEN NOT v_cumplio_tiempo THEN 'RETRASO_SLA'
            ELSE 'FALTANTE_BULTOS'
        END;
        v_folio_inc := 'INC-' || v_guia.folio_guia;

        INSERT INTO incidencias_entrega_177886 (
            folio_incidencia, guia_id, transportista_id,
            tipo_incidencia, bultos_faltantes, estatus
        ) VALUES (
            v_folio_inc, p_guia_id, v_guia.transportista_id,
            v_tipo_incidencia, v_faltantes, 'ABIERTA'
        );
    END IF;
END;
$$;

-- ----------------------------------------------------------------------------
-- 5. VISTAS ANALÍTICAS (CONSUMIDAS POR CONSULTAS SQL Y AGENTE IA)
-- ----------------------------------------------------------------------------

CREATE OR REPLACE VIEW vw_ranking_otif_transportistas_177886 AS
SELECT
    t.transportista_id,
    t.codigo,
    t.nombre,
    t.tipo_servicio,
    COUNT(pod.pod_id)                                     AS total_entregas_evaluadas,
    COUNT(pod.pod_id) FILTER (WHERE pod.cumplio_tiempo)   AS entregas_a_tiempo,
    COUNT(pod.pod_id) FILTER (WHERE pod.cumplio_completo) AS entregas_completas,
    COUNT(pod.pod_id) FILTER (WHERE pod.es_otif)          AS entregas_otif,
    COUNT(DISTINCT inc.incidencia_id)                     AS total_incidencias,
    CASE
        WHEN COUNT(pod.pod_id) = 0 THEN 100.00
        ELSE ROUND(
            (COUNT(pod.pod_id) FILTER (WHERE pod.es_otif)::NUMERIC
            / COUNT(pod.pod_id)::NUMERIC) * 100,
            2
        )
    END AS porcentaje_otif
FROM transportistas_177886 t
LEFT JOIN guias_embarque_177886 g       ON g.transportista_id = t.transportista_id
LEFT JOIN pruebas_entrega_pod_177886 pod ON pod.guia_id = g.guia_id
LEFT JOIN incidencias_entrega_177886 inc ON inc.guia_id = g.guia_id
GROUP BY t.transportista_id, t.codigo, t.nombre, t.tipo_servicio
ORDER BY porcentaje_otif DESC, total_incidencias ASC;

CREATE OR REPLACE VIEW vw_guias_riesgo_sla_177886 AS
SELECT
    g.guia_id,
    g.folio_guia,
    g.folio_entrega_ref,
    g.cliente,
    t.codigo AS transportista_codigo,
    t.nombre AS transportista,
    z.codigo_zona,
    z.nombre AS zona,
    g.bultos_enviados,
    g.fecha_despacho,
    g.fecha_compromiso,
    ROUND(EXTRACT(EPOCH FROM (g.fecha_compromiso - CURRENT_TIMESTAMP)) / 3600.0, 2) AS horas_restantes,
    CASE
        WHEN g.fecha_compromiso < CURRENT_TIMESTAMP THEN 'VENCIDO'
        WHEN g.fecha_compromiso <= CURRENT_TIMESTAMP + INTERVAL '12 hours' THEN 'PROXIMO_A_VENCER'
        ELSE 'EN_TIEMPO'
    END AS riesgo_sla
FROM guias_embarque_177886 g
JOIN transportistas_177886 t ON t.transportista_id = g.transportista_id
JOIN zonas_entrega_177886 z  ON z.zona_id = g.zona_id
WHERE g.estatus = 'EN_TRANSITO'
ORDER BY g.fecha_compromiso ASC;
