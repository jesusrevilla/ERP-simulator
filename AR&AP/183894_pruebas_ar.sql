-- datos base de prueba (ejecutar en una base con clientes y condiciones_pago creados)
INSERT INTO clientes (codigo, razon_social, rfc, direccion, contacto, id_condicion, limite_credito, estatus)
VALUES
    ('CLI-183894-1', 'Comercial del Centro SA', 'CCC010101AA1', 'Av. Carranza 100', 'Ana López', 1, 10000.00, 'A'),
    ('CLI-183894-2', 'Distribuidora Inactiva SA', 'DII020202BB2', 'Calle 5 de Mayo 20', 'Luis Pérez', 1, 5000.00, 'I')
ON CONFLICT (codigo) DO NOTHING;

-- prueba 1: pedido y factura válidos dentro del limite de credito
INSERT INTO pedidos_venta (folio, cliente_id, fecha, estatus, subtotal, iva, total, creado_por)
VALUES ('PED-183894-001', (SELECT id_cliente FROM clientes WHERE codigo = 'CLI-183894-1'), CURRENT_DATE, 'A', 2000.00, 320.00, 2320.00, 'azul');

INSERT INTO facturas_cliente (folio, cliente_id, pedido_id, fecha, fecha_vencimiento, estatus, subtotal, iva, total, saldo, creado_por)
VALUES (
    'FAC-183894-001',
    (SELECT id_cliente FROM clientes WHERE codigo = 'CLI-183894-1'),
    (SELECT pedido_id FROM pedidos_venta WHERE folio = 'PED-183894-001'),
    CURRENT_DATE,
    CURRENT_DATE + INTERVAL '30 days',
    'A',
    2000.00,
    320.00,
    2320.00,
    2320.00,
    'azul'
);

-- Prueba 2 (debe fallar por límite de crédito): factura que supera los 10,000.00
-- INSERT INTO facturas_cliente (folio, cliente_id, fecha, fecha_vencimiento, estatus, subtotal, iva, total, saldo, creado_por)
-- VALUES ('FAC-183894-ERR1', (SELECT id_cliente FROM clientes WHERE codigo = 'CLI-183894-1'), CURRENT_DATE, CURRENT_DATE + INTERVAL '15 days', 'A', 8000.00, 1280.00, 9280.00, 9280.00, 'azul');

-- Prueba 3 (debe fallar por cliente inactivo 'I'):
-- INSERT INTO pedidos_venta (folio, cliente_id, fecha, estatus, subtotal, iva, total, creado_por)
-- VALUES ('PED-183894-ERR2', (SELECT id_cliente FROM clientes WHERE codigo = 'CLI-183894-2'), CURRENT_DATE, 'A', 500.00, 80.00, 580.00, 'azul');

-- consultas de las vistas
SELECT * FROM vw_183894_antiguedad_saldos_cliente;
SELECT * FROM vw_183894_clientes_riesgo_credito;
SELECT * FROM vw_183894_cobranza_proyectada_semanal;
