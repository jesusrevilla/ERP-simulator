-- =====================================================================
-- demand_forecasts.sql
-- Previsiones de demanda para el MRP (ERP inteligente)
-- Matricula: 182698 | Issue: #401
-- Motor: PostgreSQL 16
-- Apoya al Agente de Planeacion de Demanda para el MRP (Issue #343)
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. TABLAS
-- ---------------------------------------------------------------------

-- Previsiones de demanda por articulo, periodo y version
CREATE TABLE IF NOT EXISTS demand_forecasts (
    forecast_id      BIGSERIAL     PRIMARY KEY,
    item_code        VARCHAR(30)   NOT NULL,
    period_start     DATE          NOT NULL,
    period_end       DATE          NOT NULL,
    version          INTEGER       NOT NULL DEFAULT 1,
    forecast_qty     NUMERIC(12,2) NOT NULL,
    forecast_method  VARCHAR(30)   NOT NULL DEFAULT 'MANUAL',
    confidence       NUMERIC(3,2)  NOT NULL DEFAULT 0.80,
    status           VARCHAR(10)   NOT NULL DEFAULT 'DRAFT',
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT ck_df_qty        CHECK (forecast_qty >= 0),
    CONSTRAINT ck_df_period     CHECK (period_end >= period_start),
    CONSTRAINT ck_df_confidence CHECK (confidence BETWEEN 0 AND 1),
    CONSTRAINT ck_df_status     CHECK (status IN ('DRAFT', 'APPROVED', 'REJECTED')),
    CONSTRAINT ck_df_version    CHECK (version >= 1),
    CONSTRAINT uq_df_item_period_version
        UNIQUE (item_code, period_start, period_end, version)
);

-- Bitacora de cambios de las previsiones
CREATE TABLE IF NOT EXISTS demand_forecasts_audit (
    audit_id     BIGSERIAL     PRIMARY KEY,
    forecast_id  BIGINT        NOT NULL REFERENCES demand_forecasts (forecast_id),
    action       VARCHAR(10)   NOT NULL,
    old_qty      NUMERIC(12,2),
    new_qty      NUMERIC(12,2),
    old_status   VARCHAR(10),
    new_status   VARCHAR(10),
    changed_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CONSTRAINT ck_dfa_action CHECK (action IN ('INSERT', 'UPDATE'))
);

-- Demanda real, para comparar contra lo previsto
CREATE TABLE IF NOT EXISTS demand_actuals (
    actual_id     BIGSERIAL     PRIMARY KEY,
    item_code     VARCHAR(30)   NOT NULL,
    period_start  DATE          NOT NULL,
    period_end    DATE          NOT NULL,
    actual_qty    NUMERIC(12,2) NOT NULL,
    CONSTRAINT ck_da_qty    CHECK (actual_qty >= 0),
    CONSTRAINT ck_da_period CHECK (period_end >= period_start),
    CONSTRAINT uq_da_item_period UNIQUE (item_code, period_start, period_end)
);

-- ---------------------------------------------------------------------
-- 2. INDICES
-- ---------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_df_item_period ON demand_forecasts (item_code, period_start);
CREATE INDEX IF NOT EXISTS idx_df_status      ON demand_forecasts (status);
CREATE INDEX IF NOT EXISTS idx_dfa_forecast   ON demand_forecasts_audit (forecast_id);

-- ---------------------------------------------------------------------
-- 3. TRIGGERS Y REGLAS DE INTEGRIDAD
-- ---------------------------------------------------------------------

-- Una prevision aprobada no se edita: se reemplaza con una version nueva.
-- Tambien actualiza updated_at en cada modificacion.
CREATE OR REPLACE FUNCTION fn_df_before_update()
RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'APPROVED' AND (
           NEW.item_code    IS DISTINCT FROM OLD.item_code
        OR NEW.period_start IS DISTINCT FROM OLD.period_start
        OR NEW.period_end   IS DISTINCT FROM OLD.period_end
        OR NEW.version      IS DISTINCT FROM OLD.version
        OR NEW.forecast_qty IS DISTINCT FROM OLD.forecast_qty
    ) THEN
        RAISE EXCEPTION
            'La prevision % esta aprobada y no puede modificarse; cree una nueva version',
            OLD.forecast_id;
    END IF;
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_df_before_update ON demand_forecasts;
CREATE TRIGGER trg_df_before_update
    BEFORE UPDATE ON demand_forecasts
    FOR EACH ROW EXECUTE FUNCTION fn_df_before_update();

-- Registra en la bitacora las altas y los cambios de cantidad o de estado.
CREATE OR REPLACE FUNCTION fn_df_audit()
RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO demand_forecasts_audit (forecast_id, action, new_qty, new_status)
        VALUES (NEW.forecast_id, 'INSERT', NEW.forecast_qty, NEW.status);
    ELSIF NEW.forecast_qty IS DISTINCT FROM OLD.forecast_qty
       OR NEW.status       IS DISTINCT FROM OLD.status THEN
        INSERT INTO demand_forecasts_audit
            (forecast_id, action, old_qty, new_qty, old_status, new_status)
        VALUES
            (NEW.forecast_id, 'UPDATE', OLD.forecast_qty, NEW.forecast_qty,
             OLD.status, NEW.status);
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_df_audit ON demand_forecasts;
CREATE TRIGGER trg_df_audit
    AFTER INSERT OR UPDATE ON demand_forecasts
    FOR EACH ROW EXECUTE FUNCTION fn_df_audit();

-- ---------------------------------------------------------------------
-- 4. VISTAS
-- ---------------------------------------------------------------------

-- Previsiones vigentes: solo aprobadas y, por articulo y periodo, la ultima version
CREATE OR REPLACE VIEW v_demand_forecasts_current AS
SELECT DISTINCT ON (item_code, period_start, period_end)
       forecast_id, item_code, period_start, period_end, version,
       forecast_qty, forecast_method, confidence
FROM demand_forecasts
WHERE status = 'APPROVED'
ORDER BY item_code, period_start, period_end, version DESC;

-- Previsiones pendientes de aprobacion
CREATE OR REPLACE VIEW v_demand_forecasts_pending AS
SELECT forecast_id, item_code, period_start, period_end, version,
       forecast_qty, forecast_method, confidence, created_at
FROM demand_forecasts
WHERE status = 'DRAFT';

-- ---------------------------------------------------------------------
-- 5. DATOS DE EJEMPLO (Gaming PC de TechAssembly S.A.)
-- ---------------------------------------------------------------------
INSERT INTO demand_forecasts
    (item_code, period_start, period_end, version, forecast_qty, forecast_method, confidence, status)
VALUES
    ('GAMING-PC',      '2026-10-01', '2026-10-31', 1, 100, 'MOVING_AVERAGE', 0.85, 'APPROVED'),
    ('GAMING-PC',      '2026-11-01', '2026-11-30', 1, 110, 'MOVING_AVERAGE', 0.85, 'APPROVED'),
    ('GAMING-PC',      '2026-12-01', '2026-12-31', 1, 100, 'MOVING_AVERAGE', 0.85, 'APPROVED'),
    ('GAMING-PC',      '2027-01-01', '2027-01-31', 1, 120, 'MOVING_AVERAGE', 0.80, 'APPROVED'),
    ('GAMING-PC',      '2027-02-01', '2027-02-28', 1,  90, 'MANUAL',         0.70, 'DRAFT'),
    ('GAMING-PC-PRO',  '2026-12-01', '2026-12-31', 1,  40, 'MANUAL',         0.75, 'APPROVED'),
    ('GAMING-PC-PRO',  '2026-12-01', '2026-12-31', 2,  55, 'EXPONENTIAL',    0.90, 'APPROVED'),
    ('GAMING-PC-LITE', '2026-12-01', '2026-12-31', 1,  60, 'MANUAL',         0.60, 'REJECTED')
ON CONFLICT ON CONSTRAINT uq_df_item_period_version DO NOTHING;

INSERT INTO demand_actuals (item_code, period_start, period_end, actual_qty)
VALUES
    ('GAMING-PC', '2026-10-01', '2026-10-31',  95),
    ('GAMING-PC', '2026-11-01', '2026-11-30', 118)
ON CONFLICT ON CONSTRAINT uq_da_item_period DO NOTHING;

-- ---------------------------------------------------------------------
-- 6. CONSULTAS
-- ---------------------------------------------------------------------

-- Q1. Previsiones vigentes (aprobadas, ultima version) por articulo
SELECT item_code, period_start, period_end, version, forecast_qty, confidence
FROM v_demand_forecasts_current
ORDER BY item_code, period_start;

-- Q2. Demanda total prevista por articulo en un rango de fechas
--     (consulta que usa el Agente de Planeacion de Demanda)
SELECT item_code, SUM(forecast_qty) AS demanda_prevista
FROM v_demand_forecasts_current
WHERE period_start >= DATE '2026-12-01'
  AND period_end   <= DATE '2027-01-31'
GROUP BY item_code
ORDER BY item_code;

-- Q3. Articulos con prevision pendiente de aprobacion
SELECT item_code, period_start, period_end, forecast_qty
FROM v_demand_forecasts_pending
ORDER BY item_code, period_start;

-- Q4. Demanda prevista vs demanda real (error de pronostico)
SELECT f.item_code,
       f.period_start,
       f.forecast_qty,
       a.actual_qty,
       a.actual_qty - f.forecast_qty AS desviacion,
       ROUND(ABS(a.actual_qty - f.forecast_qty) / NULLIF(a.actual_qty, 0) * 100, 1) AS error_pct
FROM v_demand_forecasts_current f
JOIN demand_actuals a
  ON  a.item_code    = f.item_code
  AND a.period_start = f.period_start
  AND a.period_end   = f.period_end
ORDER BY f.item_code, f.period_start;
