-- =====================================================================
-- Orquestador: levanta el esquema completo `erp` del módulo de Inventario
-- Uso (desde la raíz del repositorio):
--     psql -v ON_ERROR_STOP=1 -d erp -f Inventario/00_run_all.sql
-- Matrícula: 181884 (integración). Nombres de archivo definitivos de cada integrante.
-- =====================================================================

\set ON_ERROR_STOP on
SET client_min_messages = warning;

\echo '==> 1/11 Tipos ENUM, unidades de medida y maestro de artículos (182679)'
\ir tablas_item_182679.sql
\ir funciones_uom_182679.sql

\echo '==> 2/11 Almacenes, ubicaciones, lotes y series (178823)'
\ir warehouse_locations_178823.sql

\echo '==> 3/11 Stock, socios, órdenes de compra/venta y ATP (182843)'
\ir stock_atp_182843.sql

\echo '==> 4/11 Contabilidad, documentos inmutables RN03 e ID03 (182134)'
\ir Documentos_Contabilidad_182134.sql
SELECT erp.fn_attach_uom_guard('erp.inventory_doc_line');   -- validación de UoM por línea (182679)

\echo '==> 5/11 Trazabilidad RN02, series, Drop Ship y caducidad (178823)'
\ir traceability_triggers_178823.sql

\echo '==> 6/11 Listas de precios en cascada y descuentos (181884)'
\ir pricing_181884.sql

\echo '==> 6b/11 Precio final con descuento y cascada automática (182843)'
\ir precio_final_182843.sql

\echo '==> 7/11 Valuación de costos FIFO, promedio móvil y estándar (181884)'
\ir costing_181884.sql

\echo '==> 8/11 Contabilización atómica ID02, reversiones y auditoría (182134)'
\ir posting_procedures_182134.sql

\echo '==> 9/11 Consultas de trazabilidad para agentes (178823)'
\ir traceability_queries_178823.sql

\echo '==> Fijar search_path de funciones y procedimientos del esquema erp'
-- Las funciones usan tablas sin prefijo erp.; así funcionan aunque la sesión
-- que las llame (backend, pruebas) no tenga erp en su search_path.
DO $$
DECLARE r RECORD;
BEGIN
    FOR r IN SELECT p.oid::regprocedure AS sig, p.prokind
               FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
              WHERE n.nspname = 'erp' AND p.prokind IN ('f', 'p')
    LOOP
        EXECUTE format('ALTER %s %s SET search_path = erp, public',
                       CASE r.prokind WHEN 'p' THEN 'PROCEDURE' ELSE 'FUNCTION' END, r.sig);
    END LOOP;
END $$;

\echo '==> 10/11 Roles y permisos RN03 (181884)'
\ir roles_181884.sql

\echo '==> 11/11 Datos semilla (181884)'
\ir 99_seeds.sql

\echo '==> Esquema erp creado y poblado correctamente.'
