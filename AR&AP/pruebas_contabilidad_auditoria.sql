-- ============================================================================
-- SCRIPT DE VALIDACIÓN Y EVIDENCIAS (ISSUE #248)
-- ============================================================================

-- 1. Datos mínimos maestros para prueba
INSERT INTO condiciones_pago (nombre, dias)
VALUES ('Contado', 0), ('Crédito 30 días', 30)
ON CONFLICT DO NOTHING;

INSERT INTO proveedores (codigo, razon_social, rfc, direccion, contacto, id_condicion, estatus)
VALUES ('PROV-TEST', 'Componentes Industriales SLP SA', 'CIS260101AAA', 'Zona Industrial SLP', 'compras@cis.mx', 2, 'A')
ON CONFLICT (codigo) DO NOTHING;

-- 2. Prueba A: Insertar Factura de Proveedor -> Dispara asiento FACT_PROV y registro en bitácora
INSERT INTO facturas_proveedor (
    folio, proveedor_id, fecha, fecha_vencimiento, estatus, subtotal, iva, total, saldo, creado_por
) VALUES (
    'FP-TEST-001',
    (SELECT id_proveedor FROM proveedores WHERE codigo = 'PROV-TEST'),
    CURRENT_DATE,
    CURRENT_DATE + INTERVAL '30 days',
    'A',
    1000.00, 160.00, 1160.00, 1160.00,
    'diego_183657'
);

-- 3. Prueba B: Registrar Pago -> Dispara asiento PAGO_PROV y bitácora
INSERT INTO pagos (folio, proveedor_id, fecha, monto, metodo_pago, creado_por)
VALUES (
    'PG-TEST-001',
    (SELECT id_proveedor FROM proveedores WHERE codigo = 'PROV-TEST'),
    CURRENT_DATE,
    1160.00,
    'Transferencia',
    'diego_183657'
);

-- 4. Prueba C: Cancelar Factura -> Dispara asiento inverso CANC_FACT_PROV y captura OLD/NEW en bitácora
UPDATE facturas_proveedor
SET estatus = 'X', modificado_por = 'auditor_183657'
WHERE folio = 'FP-TEST-001';

SELECT * FROM vw_control_cuadre_asientos;
SELECT * FROM vw_balanza_comprobacion;
SELECT bitacora_id, tabla, tipo_operacion, registro_id, usuario, estatus_anterior, estatus_nuevo, folio_documento
FROM vw_auditoria_operaciones;
