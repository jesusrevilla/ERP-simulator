-- Permisos del componente pricing/costing 182843.
-- Ejecutar por un administrador despues de crear tablas y funciones.
DO $$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='erp_app') THEN
  EXECUTE 'CREATE ROLE erp_app NOLOGIN';
 END IF;
END $$;

GRANT USAGE ON SCHEMA erp TO erp_app;
GRANT SELECT,INSERT,UPDATE ON erp.price_list,erp.item_price,
 erp.discount_group,erp.discount_group_item,erp.discount_group_partner TO erp_app;
GRANT SELECT ON erp.cost_layer,erp.item,erp.warehouse,erp.business_partner TO erp_app;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA erp TO erp_app;
GRANT EXECUTE ON PROCEDURE erp.sp_recalc_price_list(BIGINT) TO erp_app;
GRANT EXECUTE ON FUNCTION erp.fn_receipt_cost(VARCHAR,BIGINT,NUMERIC,NUMERIC) TO erp_app;
GRANT EXECUTE ON FUNCTION erp.fn_issue_cost(VARCHAR,BIGINT,NUMERIC) TO erp_app;
GRANT EXECUTE ON FUNCTION erp.fn_final_item_price_182843(VARCHAR,VARCHAR,VARCHAR,DATE) TO erp_app;

REVOKE UPDATE,DELETE ON erp.cost_layer FROM erp_app;

-- Bloqueo de modificaciones directas si estos documentos ya existen en el schema consolidado.
DO $$
BEGIN
 IF to_regclass('erp.inventory_movement') IS NOT NULL THEN
  EXECUTE 'REVOKE UPDATE, DELETE ON erp.inventory_movement FROM erp_app';
 END IF;
 IF to_regclass('erp.journal_entry') IS NOT NULL THEN
  EXECUTE 'REVOKE UPDATE, DELETE ON erp.journal_entry FROM erp_app';
 END IF;
 IF to_regclass('erp.journal_entries') IS NOT NULL THEN
  EXECUTE 'REVOKE UPDATE, DELETE ON erp.journal_entries FROM erp_app';
 END IF;
END $$;
