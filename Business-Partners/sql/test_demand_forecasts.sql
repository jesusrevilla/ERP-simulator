-- =====================================================================
-- test_demand_forecasts.sql
-- Pruebas de restricciones, triggers y vistas de demand_forecasts
-- Matricula: 182698 | Issue: #401
-- Se ejecuta despues de demand_forecasts.sql. Todo corre dentro de una
-- transaccion que se revierte al final, asi no deja datos de prueba.
-- =====================================================================
BEGIN;

DO $$
DECLARE
    ok  boolean;
    q   numeric;
    n   integer;
    fid bigint;
BEGIN
    -- T1. Cantidad negativa rechazada
    ok := false;
    BEGIN
        INSERT INTO demand_forecasts (item_code, period_start, period_end, forecast_qty)
        VALUES ('T-NEG', '2026-12-01', '2026-12-31', -1);
    EXCEPTION WHEN check_violation THEN
        ok := true;
    END;
    IF NOT ok THEN RAISE EXCEPTION 'T1 FALLO: se acepto una cantidad negativa'; END IF;
    RAISE NOTICE 'T1 OK: cantidad negativa rechazada';

    -- T2. Periodo invertido rechazado
    ok := false;
    BEGIN
        INSERT INTO demand_forecasts (item_code, period_start, period_end, forecast_qty)
        VALUES ('T-PER', '2026-12-31', '2026-12-01', 10);
    EXCEPTION WHEN check_violation THEN
        ok := true;
    END;
    IF NOT ok THEN RAISE EXCEPTION 'T2 FALLO: se acepto un periodo invertido'; END IF;
    RAISE NOTICE 'T2 OK: periodo invertido rechazado';

    -- T3. Confianza fuera de 0 a 1 rechazada
    ok := false;
    BEGIN
        INSERT INTO demand_forecasts (item_code, period_start, period_end, forecast_qty, confidence)
        VALUES ('T-CONF', '2026-12-01', '2026-12-31', 10, 1.5);
    EXCEPTION WHEN check_violation OR numeric_value_out_of_range THEN
        ok := true;
    END;
    IF NOT ok THEN RAISE EXCEPTION 'T3 FALLO: se acepto una confianza mayor a 1'; END IF;
    RAISE NOTICE 'T3 OK: confianza invalida rechazada';

    -- T4. Estado invalido rechazado
    ok := false;
    BEGIN
        INSERT INTO demand_forecasts (item_code, period_start, period_end, forecast_qty, status)
        VALUES ('T-EST', '2026-12-01', '2026-12-31', 10, 'PENDING');
    EXCEPTION WHEN check_violation THEN
        ok := true;
    END;
    IF NOT ok THEN RAISE EXCEPTION 'T4 FALLO: se acepto un estado invalido'; END IF;
    RAISE NOTICE 'T4 OK: estado invalido rechazado';

    -- T5. Duplicado (mismo articulo, periodo y version) rechazado
    ok := false;
    BEGIN
        INSERT INTO demand_forecasts (item_code, period_start, period_end, version, forecast_qty)
        VALUES ('GAMING-PC', '2026-12-01', '2026-12-31', 1, 50);
    EXCEPTION WHEN unique_violation THEN
        ok := true;
    END;
    IF NOT ok THEN RAISE EXCEPTION 'T5 FALLO: se acepto una prevision duplicada'; END IF;
    RAISE NOTICE 'T5 OK: duplicado rechazado';

    -- T6. Una prevision aprobada no puede modificarse
    ok := false;
    BEGIN
        UPDATE demand_forecasts
        SET forecast_qty = 999
        WHERE item_code = 'GAMING-PC' AND period_start = '2026-12-01' AND version = 1;
    EXCEPTION WHEN raise_exception THEN
        ok := true;
    END;
    IF NOT ok THEN RAISE EXCEPTION 'T6 FALLO: se modifico una prevision aprobada'; END IF;
    RAISE NOTICE 'T6 OK: prevision aprobada protegida';

    -- T7. La bitacora registra el alta y el cambio de cantidad
    INSERT INTO demand_forecasts (item_code, period_start, period_end, forecast_qty)
    VALUES ('T-AUDIT', '2026-12-01', '2026-12-31', 10)
    RETURNING forecast_id INTO fid;
    UPDATE demand_forecasts SET forecast_qty = 20 WHERE forecast_id = fid;
    SELECT count(*) INTO n FROM demand_forecasts_audit WHERE forecast_id = fid;
    IF n <> 2 THEN RAISE EXCEPTION 'T7 FALLO: la bitacora tiene % registros y se esperaban 2', n; END IF;
    RAISE NOTICE 'T7 OK: bitacora registra alta y cambio';

    -- T8. La vista vigente toma la ultima version aprobada
    SELECT forecast_qty INTO q
    FROM v_demand_forecasts_current
    WHERE item_code = 'GAMING-PC-PRO' AND period_start = '2026-12-01';
    IF q IS DISTINCT FROM 55 THEN RAISE EXCEPTION 'T8 FALLO: se esperaba 55 y se obtuvo %', q; END IF;
    RAISE NOTICE 'T8 OK: la vista usa la version mas reciente';

    -- T9. La vista vigente excluye previsiones rechazadas y en borrador
    SELECT count(*) INTO n
    FROM v_demand_forecasts_current
    WHERE item_code = 'GAMING-PC-LITE' OR (item_code = 'GAMING-PC' AND period_start = '2027-02-01');
    IF n <> 0 THEN RAISE EXCEPTION 'T9 FALLO: la vista incluye % previsiones no aprobadas', n; END IF;
    RAISE NOTICE 'T9 OK: la vista solo incluye previsiones aprobadas';

    -- T10. Demanda total para el agente (diciembre y enero de GAMING-PC = 220)
    SELECT SUM(forecast_qty) INTO q
    FROM v_demand_forecasts_current
    WHERE item_code = 'GAMING-PC'
      AND period_start >= DATE '2026-12-01' AND period_end <= DATE '2027-01-31';
    IF q IS DISTINCT FROM 220 THEN RAISE EXCEPTION 'T10 FALLO: se esperaba 220 y se obtuvo %', q; END IF;
    RAISE NOTICE 'T10 OK: demanda total prevista = %', q;

    RAISE NOTICE 'Todas las pruebas de demand_forecasts pasaron';
END;
$$;

ROLLBACK;
