-- =====================================================================
--  ECO de Hojas de Ruta - inventario de objetos creados - 184219
-- =====================================================================

\echo '--- Tablas, vistas e indices'
SELECT c.relname AS objeto,
       CASE c.relkind WHEN 'r' THEN 'tabla' WHEN 'v' THEN 'vista'
                      WHEN 'm' THEN 'vista materializada' WHEN 'i' THEN 'indice' END AS tipo,
       CASE WHEN c.relkind = 'i'
            THEN (SELECT t.relname FROM pg_index x JOIN pg_class t ON t.oid = x.indrelid
                  WHERE x.indexrelid = c.oid) END AS tabla
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind IN ('r', 'v', 'm', 'i')
  AND (c.relname ~ '^(eco_|vw_eco_|mv_eco_|ix_eco_|ux_mv_eco_)' OR c.relname = 'ix_hoja_ruta_numero_vigencia')
ORDER BY array_position(ARRAY['tabla', 'vista', 'vista materializada', 'indice'],
         CASE c.relkind WHEN 'r' THEN 'tabla' WHEN 'v' THEN 'vista'
                        WHEN 'm' THEN 'vista materializada' WHEN 'i' THEN 'indice' END), 1;

\echo '--- Funciones'
SELECT p.proname AS funcion,
       pg_get_function_identity_arguments(p.oid) AS argumentos,
       CASE WHEN p.prorettype = 'trigger'::REGTYPE THEN 'trigger' ELSE 'consulta / proceso' END AS uso
FROM pg_proc p
WHERE p.proname LIKE 'fn_eco_%'
ORDER BY 3, 1;

\echo '--- Triggers'
SELECT t.tgname AS trigger, t.tgrelid::REGCLASS AS tabla, p.proname AS funcion
FROM pg_trigger t
JOIN pg_proc p ON p.oid = t.tgfoid
WHERE t.tgname LIKE 'tr_eco_%'
ORDER BY 2, 1;
