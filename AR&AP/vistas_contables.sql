-- ============================================================================
-- VISTAS DE CONTROL CONTABLE Y AUDITORÍA PARA AGENTES INTELIGENTES
-- AUTOR: Diego Alejandro Osteguin Noyola (183657)
-- ============================================================================

-- 1. Vista de Verificación de Partida Doble por Asiento
CREATE OR REPLACE VIEW vw_control_cuadre_asientos AS
SELECT
    a.asiento_id,
    a.tipo_doc,
    a.folio,
    a.fecha,
    a.estatus,
    a.creado_por,
    COALESCE(SUM(d.cargo), 0) AS total_cargos,
    COALESCE(SUM(d.abono), 0) AS total_abonos,
    (COALESCE(SUM(d.cargo), 0) - COALESCE(SUM(d.abono), 0)) AS diferencia,
    CASE
        WHEN COALESCE(SUM(d.cargo), 0) = COALESCE(SUM(d.abono), 0) THEN 'CUADRADO'
        ELSE 'DESCUADRADO'
    END AS estado_cuadre
FROM asientos_contables a
LEFT JOIN detalle_asiento d ON a.asiento_id = d.asiento_id
GROUP BY a.asiento_id, a.tipo_doc, a.folio, a.fecha, a.estatus, a.creado_por;

-- 2. Vista de Balanza de Comprobación por Cuenta Contable
CREATE OR REPLACE VIEW vw_balanza_comprobacion AS
SELECT
    c.codigo,
    c.nombre AS cuenta,
    c.tipo,
    COALESCE(SUM(d.cargo), 0) AS cargos_acumulados,
    COALESCE(SUM(d.abono), 0) AS abonos_acumulados,
    CASE
        WHEN c.tipo IN ('A', 'G') THEN COALESCE(SUM(d.cargo), 0) - COALESCE(SUM(d.abono), 0)
        ELSE COALESCE(SUM(d.abono), 0) - COALESCE(SUM(d.cargo), 0)
    END AS saldo_naturaleza
FROM cuentas_contables c
LEFT JOIN detalle_asiento d ON c.cuenta_id = d.cuenta_id
LEFT JOIN asientos_contables a ON d.asiento_id = a.asiento_id AND a.estatus <> 'X'
GROUP BY c.cuenta_id, c.codigo, c.nombre, c.tipo
ORDER BY c.codigo;

-- 3. Vista de Auditoría Operativa (Bitácora legible para Agentes)
CREATE OR REPLACE VIEW vw_auditoria_operaciones AS
SELECT
    b.bitacora_id,
    b.fecha,
    b.tabla,
    CASE b.operacion
        WHEN 'I' THEN 'INSERCION'
        WHEN 'U' THEN 'ACTUALIZACION'
        WHEN 'D' THEN 'ELIMINACION'
    END AS tipo_operacion,
    b.registro_id,
    b.usuario,
    b.datos_anteriores->>'estatus' AS estatus_anterior,
    b.datos_nuevos->>'estatus' AS estatus_nuevo,
    b.datos_nuevos->>'folio' AS folio_documento,
    b.datos_anteriores,
    b.datos_nuevos
FROM bitacora b
ORDER BY b.fecha DESC, b.bitacora_id DESC;
