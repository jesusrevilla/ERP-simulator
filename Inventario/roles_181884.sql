-- Roles y permisos de seguridad (RN03 a nivel de rol)
-- Matricula: 181884

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'erp_app') THEN
        CREATE ROLE erp_app LOGIN PASSWORD 'erp_app_pwd';
    END IF;
END $$;

GRANT USAGE ON SCHEMA erp TO erp_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA erp TO erp_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA erp TO erp_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA erp TO erp_app;
GRANT EXECUTE ON ALL PROCEDURES IN SCHEMA erp TO erp_app;

-- RN03: la app no puede editar ni borrar lineas de documentos ni asientos contables
REVOKE UPDATE, DELETE ON
    erp.inventory_doc_line,
    erp.inventory_doc_line_serial,
    erp.journal_entry,
    erp.journal_entry_line
FROM erp_app;

-- en inventory_doc no se puede borrar y solo se permite actualizar la columna status (para cancelar)
REVOKE UPDATE, DELETE ON erp.inventory_doc FROM erp_app;
GRANT UPDATE (status) ON erp.inventory_doc TO erp_app;

-- si ya existe la bitacora de auditoria (182134), tampoco dejamos modificarla ni borrarla
DO $$
BEGIN
    IF to_regclass('erp.inventory_audit_log') IS NOT NULL THEN
        REVOKE UPDATE, DELETE ON erp.inventory_audit_log FROM erp_app;
    END IF;
END $$;
