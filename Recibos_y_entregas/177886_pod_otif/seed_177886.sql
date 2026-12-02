-- ============================================================================
-- Datos Semilla de Prueba - Matrícula: 177886
-- ============================================================================

-- 1. Transportistas (alta, media y baja confiabilidad OTIF)
INSERT INTO transportistas_177886 (codigo, nombre, tipo_servicio, activo) VALUES
('TR-01', 'Express Bajío Logística', 'DEDICADO',  TRUE),
('TR-02', 'Rutas Rápidas MX',        'ESTANDAR',  TRUE),
('TR-03', 'Fletes Económicos SA',    'ECONOMICO', TRUE);

-- 2. Zonas de entrega con SLA máximo en horas
INSERT INTO zonas_entrega_177886 (codigo_zona, nombre, sla_horas_max) VALUES
('ZONA-CTR', 'Zona Centro - SLP / QRO', 24),
('ZONA-NTE', 'Zona Norte - Monterrey',  48),
('ZONA-OCC', 'Zona Occidente - GDL',    36);

-- 3. Guías de embarque (5 para evaluar POD + 3 activas EN_TRANSITO + 1 CANCELADA)
INSERT INTO guias_embarque_177886
    (folio_guia, folio_entrega_ref, cliente, transportista_id, zona_id,
     bultos_enviados, fecha_despacho, fecha_compromiso, estatus)
VALUES
('GUIA-177886-001', 'ENT-2026-501', 'Ensambles Potosinos SA',  1, 1, 10,
 CURRENT_TIMESTAMP - INTERVAL '48 hours', CURRENT_TIMESTAMP - INTERVAL '24 hours', 'EN_TRANSITO'),
('GUIA-177886-002', 'ENT-2026-502', 'Industrias Regias',       1, 2, 20,
 CURRENT_TIMESTAMP - INTERVAL '60 hours', CURRENT_TIMESTAMP - INTERVAL '12 hours', 'EN_TRANSITO'),
('GUIA-177886-003', 'ENT-2026-503', 'TechAssembly Querétaro',  2, 1, 15,
 CURRENT_TIMESTAMP - INTERVAL '40 hours', CURRENT_TIMESTAMP - INTERVAL '16 hours', 'EN_TRANSITO'),
('GUIA-177886-004', 'ENT-2026-504', 'Comercializadora Centro', 2, 1, 12,
 CURRENT_TIMESTAMP - INTERVAL '35 hours', CURRENT_TIMESTAMP - INTERVAL '11 hours', 'EN_TRANSITO'),
('GUIA-177886-005', 'ENT-2026-505', 'Logística del Norte',     3, 2,  8,
 CURRENT_TIMESTAMP - INTERVAL '72 hours', CURRENT_TIMESTAMP - INTERVAL '24 hours', 'EN_TRANSITO'),

-- Guías activas EN_TRANSITO para monitoreo SLA del Agente IA:
-- 006: SLA vencido hace 6h | 007: vence en 6h (alerta preventiva) | 008: en tiempo (+30h)
('GUIA-177886-006', 'ENT-2026-506', 'Manufactura Bajío',       3, 1, 10,
 CURRENT_TIMESTAMP - INTERVAL '30 hours', CURRENT_TIMESTAMP - INTERVAL '6 hours',  'EN_TRANSITO'),
('GUIA-177886-007', 'ENT-2026-507', 'Aceros Monterrey',        2, 2, 14,
 CURRENT_TIMESTAMP - INTERVAL '42 hours', CURRENT_TIMESTAMP + INTERVAL '6 hours',  'EN_TRANSITO'),
('GUIA-177886-008', 'ENT-2026-508', 'Electrónica Occidente',   1, 3, 25,
 CURRENT_TIMESTAMP - INTERVAL '6 hours',  CURRENT_TIMESTAMP + INTERVAL '30 hours', 'EN_TRANSITO'),

-- Guía cancelada para pruebas de integridad de triggers
('GUIA-177886-009', 'ENT-2026-509', 'Cliente Cancelado SA',    3, 3,  5,
 CURRENT_TIMESTAMP - INTERVAL '10 hours', CURRENT_TIMESTAMP + INTERVAL '26 hours', 'CANCELADA');

-- 4. Eventos de tránsito registrados mientras las guías están EN_TRANSITO
INSERT INTO eventos_transito_177886 (guia_id, ubicacion, tipo_evento, fecha_evento, observaciones) VALUES
(1, 'Planta SLP',          'SALIDA_PLANTA',   CURRENT_TIMESTAMP - INTERVAL '48 hours', 'Despacho confirmado'),
(1, 'Cedis Querétaro',     'EN_DESTINO',      CURRENT_TIMESTAMP - INTERVAL '26 hours', 'Arribo puntual'),
(2, 'Planta SLP',          'SALIDA_PLANTA',   CURRENT_TIMESTAMP - INTERVAL '60 hours', 'Despacho confirmado'),
(4, 'Carretera 57',        'EN_RUTA',         CURRENT_TIMESTAMP - INTERVAL '20 hours', 'En tránsito hacia cliente'),
(5, 'Caseta Matehuala',    'DEMORA_TRANSITO', CURRENT_TIMESTAMP - INTERVAL '28 hours', 'Retraso mecánico de unidad'),
(6, 'Libramiento Oriente', 'DEMORA_TRANSITO', CURRENT_TIMESTAMP - INTERVAL '8 hours',  'Tráfico detenido por accidente'),
(7, 'Saltillo Km 40',      'EN_RUTA',         CURRENT_TIMESTAMP - INTERVAL '3 hours',  'Aproximación a zona metropolitana'),
(8, 'Planta SLP',          'SALIDA_PLANTA',   CURRENT_TIMESTAMP - INTERVAL '5 hours',  'Salida en horario programado');

-- 5. Registro de POD mediante procedimiento almacenado (calcula OTIF e incidencias)
CALL sp_registrar_pod(1, 'Carlos Mendoza', 10, CURRENT_TIMESTAMP - INTERVAL '26 hours');
CALL sp_registrar_pod(2, 'Laura Garza',    20, CURRENT_TIMESTAMP - INTERVAL '15 hours');
CALL sp_registrar_pod(3, 'Jorge Ramírez',  15, CURRENT_TIMESTAMP - INTERVAL '18 hours');
-- Guía 4: a tiempo pero faltan 3 bultos -> genera INC-GUIA-177886-004 (FALTANTE_BULTOS)
CALL sp_registrar_pod(4, 'Ana Torres',      9, CURRENT_TIMESTAMP - INTERVAL '12 hours');
-- Guía 5: tarde (+14h) y faltan 2 bultos -> genera INC-GUIA-177886-005 (RETRASO_Y_FALTANTE)
CALL sp_registrar_pod(5, 'Roberto Silva',   6, CURRENT_TIMESTAMP - INTERVAL '10 hours');
