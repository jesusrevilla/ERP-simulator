\set ON_ERROR_STOP on
-- Punto de entrada del componente 182843.
-- Requiere el schema canónico erp.item / erp.warehouse del proyecto.
BEGIN;
\ir pricing_182843.sql
\ir costing_182843.sql
COMMIT;
-- Carga seeds_pricing_182843.sql despues de contar con artículos de prueba.
-- Ejecuta roles_182843.sql por separado con un usuario administrador.
