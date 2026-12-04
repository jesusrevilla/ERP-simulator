-- =====================================================================
--  ECO de Hojas de Ruta - datos de prueba (Gaming PC) - 184219
--  Requiere: Scheme.sql, 01, 02 y 03
--
--  Escenario (mismo de "178218-172122-Rutas Prueba funcional.md"):
--    RUTA-GAMING-PC v1 con 3 etapas, 90 + 60 + 60 = 210 min.
--    ECO-2026-003 (rechazado): quitar Etapa_3_Graficos.
--    ECO-2026-001 (implementado): el agente de tiempos (174578) detecta que
--      Etapa_2_Energia tarda 45 min y Calidad pide una prueba de estres.
--      Genera v2 = 225 min, efectiva el 2026-12-15.
--    ECO-2026-002 (en revision): el agente de cuellos de botella (175329)
--      pide mover Etapa_3_Graficos a la celda de ensamble 2.
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- Catalogos
-- ---------------------------------------------------------------------
INSERT INTO usuario (rol_id, nombre, correo)
SELECT r.rol_id, u.nombre, u.correo
FROM (VALUES
    ('INGENIERO_PROCESOS', 'Ana Ingeniera de Procesos', 'ana.procesos@techassembly.mx'),
    ('JEFE_PRODUCCION',    'Luis Jefe de Produccion',   'luis.produccion@techassembly.mx'),
    ('PLANEADOR',          'Pedro Planeador',           'pedro.planeacion@techassembly.mx'),
    ('INGENIERO_PROCESOS', 'Agente de Tiempos (174578)', 'agente.tiempos@techassembly.mx'),
    ('INGENIERO_PROCESOS', 'Agente de Cuellos (175329)', 'agente.cuellos@techassembly.mx'),
    ('INGENIERO_PROCESOS', 'Carla Calidad',             'carla.calidad@techassembly.mx')
) AS u (rol, nombre, correo)
JOIN rol r ON r.clave = u.rol;

INSERT INTO almacen (codigo, nombre) VALUES
    ('ALM-01', 'Almacen de componentes'),
    ('ALM-02', 'Almacen de energia');

INSERT INTO material (codigo, descripcion, unidad_medida, tipo, costo_unitario) VALUES
    ('Gaming_PC',        'Gaming PC ensamblada',   'PZA', 'FABRICADO', 0),
    ('Motherboard_B650', 'Tarjeta madre B650',     'PZA', 'COMPRADO', 180),
    ('CPU_Ryzen7',       'Procesador Ryzen 7',     'PZA', 'COMPRADO', 300),
    ('RAM_16GB_DDR5',    'Memoria RAM 16GB DDR5',  'PZA', 'COMPRADO',  80),
    ('SSD_1TB_NVMe',     'SSD 1TB NVMe',           'PZA', 'COMPRADO',  90),
    ('PowerSupply_750W', 'Fuente de poder 750W',   'PZA', 'COMPRADO', 110),
    ('GraphicsCard_RTX', 'Tarjeta grafica RTX',    'PZA', 'COMPRADO', 405);

INSERT INTO centro_trabajo (codigo, nombre, capacidad_horas_dia, costo_hora) VALUES
    ('CT-ENS',  'Ensamble celda 1',         8, 250),
    ('CT-ENS2', 'Ensamble celda 2',         8, 230),
    ('CT-ELE',  'Ensamble electrico',       8, 220),
    ('CT-PRU',  'Pruebas y burn-in',        8, 180);

INSERT INTO recurso (centro_trabajo_id, codigo, nombre, tipo, costo_hora)
SELECT c.centro_trabajo_id, r.codigo, r.nombre, r.tipo, r.costo_hora
FROM (VALUES
    ('CT-ENS', 'R-ATORN-01', 'Atornilladora electrica', 'MAQUINA',   35),
    ('CT-ENS', 'R-TEC-01',   'Tecnico ensamblador',     'MANO_OBRA', 120),
    ('CT-ELE', 'R-TEC-02',   'Tecnico electrico',       'MANO_OBRA', 130),
    ('CT-PRU', 'R-BANCO-01', 'Banco de pruebas',        'MAQUINA',   60)
) AS r (centro, codigo, nombre, tipo, costo_hora)
JOIN centro_trabajo c ON c.codigo = r.centro;

INSERT INTO etapa_ruta (codigo, descripcion) VALUES
    ('Etapa_1_Base',     'Tarjeta madre, CPU, RAM y SSD'),
    ('Etapa_2_Energia',  'Fuente de poder y cableado'),
    ('Etapa_3_Graficos', 'Tarjeta grafica'),
    ('Etapa_4_Pruebas',  'Prueba de estres (burn-in)');

INSERT INTO existencia (material_id, almacen_id, cantidad)
SELECT m.material_id, a.almacen_id, 100
FROM material m CROSS JOIN almacen a
WHERE m.tipo = 'COMPRADO';

-- ---------------------------------------------------------------------
-- RUTA-GAMING-PC version 1 (210 min)
-- ---------------------------------------------------------------------
INSERT INTO hoja_ruta (numero, version, descripcion, vigente_desde, creado_por)
SELECT 'RUTA-GAMING-PC', 1, 'Ensamble de Gaming PC', DATE '2026-11-01', usuario_id
FROM usuario WHERE correo = 'ana.procesos@techassembly.mx';

INSERT INTO hoja_ruta_operacion (hoja_ruta_id, secuencia, etapa_ruta_id, centro_trabajo_id,
                                 descripcion, tiempo_preparacion_min, tiempo_ejecucion_min, dias_espera)
SELECT h.hoja_ruta_id, o.secuencia, e.etapa_ruta_id, c.centro_trabajo_id, o.descripcion,
       o.prep, o.ejec, 0
FROM (VALUES
    (1, 'Etapa_1_Base',     'CT-ENS', 'Montar base del equipo', 10, 80),
    (2, 'Etapa_2_Energia',  'CT-ELE', 'Instalar fuente y cablear', 5, 55),
    (3, 'Etapa_3_Graficos', 'CT-ENS', 'Instalar tarjeta grafica',  5, 55)
) AS o (secuencia, etapa, centro, descripcion, prep, ejec)
JOIN hoja_ruta h      ON h.numero = 'RUTA-GAMING-PC' AND h.version = 1
JOIN etapa_ruta e     ON e.codigo = o.etapa
JOIN centro_trabajo c ON c.codigo = o.centro;

INSERT INTO hoja_ruta_operacion_material (hoja_ruta_operacion_id, material_id, cantidad_base, almacen_id)
SELECT op.hoja_ruta_operacion_id, m.material_id, 1, a.almacen_id
FROM (VALUES
    ('Etapa_1_Base',     'Motherboard_B650', 'ALM-01'),
    ('Etapa_1_Base',     'CPU_Ryzen7',       'ALM-01'),
    ('Etapa_1_Base',     'RAM_16GB_DDR5',    'ALM-01'),
    ('Etapa_1_Base',     'SSD_1TB_NVMe',     'ALM-01'),
    ('Etapa_2_Energia',  'PowerSupply_750W', 'ALM-02'),
    ('Etapa_3_Graficos', 'GraphicsCard_RTX', 'ALM-01')
) AS x (etapa, material, almacen)
JOIN hoja_ruta h           ON h.numero = 'RUTA-GAMING-PC' AND h.version = 1
JOIN etapa_ruta e          ON e.codigo = x.etapa
JOIN hoja_ruta_operacion op ON op.hoja_ruta_id = h.hoja_ruta_id AND op.etapa_ruta_id = e.etapa_ruta_id
JOIN material m            ON m.codigo = x.material
JOIN almacen a             ON a.codigo = x.almacen;

INSERT INTO hoja_ruta_operacion_recurso (hoja_ruta_operacion_id, recurso_id, horas_base)
SELECT op.hoja_ruta_operacion_id, r.recurso_id, x.horas
FROM (VALUES
    ('Etapa_1_Base',     'R-ATORN-01', 1.5),
    ('Etapa_1_Base',     'R-TEC-01',   1.5),
    ('Etapa_2_Energia',  'R-TEC-02',   1.0),
    ('Etapa_3_Graficos', 'R-TEC-01',   1.0)
) AS x (etapa, recurso, horas)
JOIN hoja_ruta h            ON h.numero = 'RUTA-GAMING-PC' AND h.version = 1
JOIN etapa_ruta e           ON e.codigo = x.etapa
JOIN hoja_ruta_operacion op ON op.hoja_ruta_id = h.hoja_ruta_id AND op.etapa_ruta_id = e.etapa_ruta_id
JOIN recurso r              ON r.codigo = x.recurso;

INSERT INTO hoja_ruta_asignacion (hoja_ruta_id, material_id, lote_minimo, lote_maximo)
SELECT h.hoja_ruta_id, m.material_id, 1, 100
FROM hoja_ruta h JOIN material m ON m.codigo = 'Gaming_PC'
WHERE h.numero = 'RUTA-GAMING-PC' AND h.version = 1;

-- Revision y liberacion (RN-11 y RN-12 de Scheme.sql)
UPDATE hoja_ruta SET estatus = 'EN_REVISION'
WHERE numero = 'RUTA-GAMING-PC' AND version = 1;

UPDATE hoja_ruta
   SET estatus = 'LIBERADA',
       aprobado_por = (SELECT usuario_id FROM usuario WHERE correo = 'luis.produccion@techassembly.mx'),
       liberado_en = TIMESTAMP '2026-11-01 09:00'
WHERE numero = 'RUTA-GAMING-PC' AND version = 1;

-- ---------------------------------------------------------------------
-- Ordenes de produccion con la version 1
-- ---------------------------------------------------------------------
INSERT INTO orden_produccion (folio, material_id, cantidad, almacen_id, hoja_ruta_id, estatus,
                              fecha_inicio, fecha_fin, creado_por)
SELECT o.folio, m.material_id, o.cantidad, a.almacen_id, h.hoja_ruta_id, o.estatus,
       o.inicio, o.fin, u.usuario_id
FROM (VALUES
    ('OP-001',  2, 'LIBERADA',    DATE '2026-12-02', DATE '2026-12-05'),
    ('OP-002', 30, 'PLANIFICADA', DATE '2026-12-20', DATE '2026-12-28'),
    ('OP-003',  5, 'PLANIFICADA', DATE '2026-12-08', DATE '2026-12-10')
) AS o (folio, cantidad, estatus, inicio, fin)
JOIN material m  ON m.codigo = 'Gaming_PC'
JOIN almacen a   ON a.codigo = 'ALM-01'
JOIN hoja_ruta h ON h.numero = 'RUTA-GAMING-PC' AND h.version = 1
JOIN usuario u   ON u.correo = 'pedro.planeacion@techassembly.mx';

-- ---------------------------------------------------------------------
-- ECO-2026-003: rechazado
-- ---------------------------------------------------------------------
INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, origen, prioridad, motivo,
                           fecha_efectividad, solicitado_por, solicitado_en)
SELECT 'ECO-2026-003', h.hoja_ruta_id, 'OPERACION', 'MANUAL', 'BAJA',
       'Quitar Etapa_3_Graficos e instalar la GPU dentro de Etapa_1_Base',
       DATE '2026-12-10', u.usuario_id, TIMESTAMP '2026-11-20 08:30'
FROM hoja_ruta h, usuario u
WHERE h.numero = 'RUTA-GAMING-PC' AND h.version = 1
  AND u.correo = 'carla.calidad@techassembly.mx';

INSERT INTO eco_detalle (eco_id, accion, etapa_ruta_id, justificacion)
SELECT s.eco_id, 'ELIMINAR', e.etapa_ruta_id, 'Reducir una etapa'
FROM eco_solicitud s, etapa_ruta e
WHERE s.folio = 'ECO-2026-003' AND e.codigo = 'Etapa_3_Graficos';

UPDATE eco_solicitud SET estatus = 'EN_REVISION' WHERE folio = 'ECO-2026-003';
UPDATE eco_solicitud
   SET estatus = 'RECHAZADA',
       comentario_revision = 'La GPU se dana si se instala antes de cablear la fuente; se conserva la secuencia'
WHERE folio = 'ECO-2026-003';

-- ---------------------------------------------------------------------
-- ECO-2026-001: aprobado e implementado -> version 2
-- ---------------------------------------------------------------------
INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, origen, prioridad, motivo,
                           fecha_efectividad, solicitado_por, solicitado_en)
SELECT 'ECO-2026-001', h.hoja_ruta_id, 'MIXTO', 'AGENTE_TIEMPOS', 'ALTA',
       'Desviacion sistematica: Etapa_2_Energia tarda 45 min reales contra 60 estandar (12 reportes ISA-95). '
       || 'Calidad pide prueba de estres antes de liberar el equipo.',
       DATE '2026-12-15', u.usuario_id, TIMESTAMP '2026-11-25 10:00'
FROM hoja_ruta h, usuario u
WHERE h.numero = 'RUTA-GAMING-PC' AND h.version = 1
  AND u.correo = 'agente.tiempos@techassembly.mx';

INSERT INTO eco_detalle (eco_id, accion, etapa_ruta_id, secuencia_destino, centro_trabajo_id,
                         descripcion, tiempo_preparacion_min, tiempo_ejecucion_min, dias_espera,
                         justificacion)
SELECT s.eco_id, d.accion, e.etapa_ruta_id, d.destino, c.centro_trabajo_id,
       d.descripcion, d.prep, d.ejec, d.espera, d.justificacion
FROM (VALUES
    ('MODIFICAR', 'Etapa_2_Energia', NULL::INTEGER, NULL::VARCHAR, NULL::VARCHAR,
     NULL::NUMERIC, 40::NUMERIC, NULL::INTEGER, 'Estandar real: 5 + 40 = 45 min'),
    ('AGREGAR',   'Etapa_4_Pruebas', 4, 'CT-PRU', 'Prueba de estres (burn-in)',
     5, 25, 0, 'Requisito de Calidad por devoluciones de campo')
) AS d (accion, etapa, destino, centro, descripcion, prep, ejec, espera, justificacion)
JOIN eco_solicitud s     ON s.folio = 'ECO-2026-001'
JOIN etapa_ruta e        ON e.codigo = d.etapa
LEFT JOIN centro_trabajo c ON c.codigo = d.centro;

UPDATE eco_solicitud SET estatus = 'EN_REVISION' WHERE folio = 'ECO-2026-001';
UPDATE eco_solicitud
   SET estatus = 'APROBADA',
       aprobado_por = (SELECT usuario_id FROM usuario WHERE correo = 'luis.produccion@techassembly.mx'),
       aprobado_en = TIMESTAMP '2026-11-27 10:00'
WHERE folio = 'ECO-2026-001';

SELECT fn_eco_implementar(s.eco_id, u.usuario_id) AS version_nueva_id
FROM eco_solicitud s, usuario u
WHERE s.folio = 'ECO-2026-001' AND u.correo = 'ana.procesos@techassembly.mx';

-- La version 2 sigue el flujo normal de liberacion
UPDATE hoja_ruta SET estatus = 'EN_REVISION'
WHERE numero = 'RUTA-GAMING-PC' AND version = 2;

UPDATE hoja_ruta
   SET estatus = 'LIBERADA',
       aprobado_por = (SELECT usuario_id FROM usuario WHERE correo = 'luis.produccion@techassembly.mx'),
       liberado_en = TIMESTAMP '2026-11-28 12:00'
WHERE numero = 'RUTA-GAMING-PC' AND version = 2;

-- ---------------------------------------------------------------------
-- ECO-2026-002: en revision sobre la version 2
-- ---------------------------------------------------------------------
INSERT INTO eco_solicitud (folio, hoja_ruta_id, tipo_cambio, origen, prioridad, motivo,
                           fecha_efectividad, solicitado_por, solicitado_en)
SELECT 'ECO-2026-002', h.hoja_ruta_id, 'CENTRO_TRABAJO', 'AGENTE_CUELLOS', 'MEDIA',
       'CT-ENS al 112 % de carga en la semana 51: mover Etapa_3_Graficos a CT-ENS2',
       DATE '2027-01-10', u.usuario_id, TIMESTAMP '2026-12-01 09:15'
FROM hoja_ruta h, usuario u
WHERE h.numero = 'RUTA-GAMING-PC' AND h.version = 2
  AND u.correo = 'agente.cuellos@techassembly.mx';

INSERT INTO eco_detalle (eco_id, accion, etapa_ruta_id, centro_trabajo_id, justificacion)
SELECT s.eco_id, 'MODIFICAR', e.etapa_ruta_id, c.centro_trabajo_id, 'Balancear carga de ensamble'
FROM eco_solicitud s, etapa_ruta e, centro_trabajo c
WHERE s.folio = 'ECO-2026-002' AND e.codigo = 'Etapa_3_Graficos' AND c.codigo = 'CT-ENS2';

UPDATE eco_solicitud SET estatus = 'EN_REVISION' WHERE folio = 'ECO-2026-002';

REFRESH MATERIALIZED VIEW mv_eco_indicadores;

COMMIT;
