// 1. Obtener facturas abiertas de A/R ordenadas por impacto (saldo * dias_de_atraso)
MATCH (bp:BusinessPartner)-[:TIENE_FACTURA]->(f:Factura)
WHERE f.estado IN ['ABIERTA', 'PENDIENTE', 'VENCIDA']
  AND coalesce(f.tipo_cartera, 'AR') = 'AR'
  AND coalesce(f.saldo_pendiente, 0) > 0
  AND coalesce(f.dias_de_atraso, 0) >= 0
WITH bp, f,
     toFloat(f.saldo_pendiente) AS saldo,
     toInteger(f.dias_de_atraso) AS dias_atraso,
     (toFloat(f.saldo_pendiente) * toInteger(f.dias_de_atraso)) AS puntaje_impacto
RETURN f.id AS factura_id,
       bp.id AS socio_id,
       bp.nombre AS socio_nombre,
       coalesce(f.tipo_cartera, 'AR') AS tipo_cartera,
       saldo,
       dias_atraso,
       puntaje_impacto,
       f.fecha_emision AS fecha_emision,
       f.fecha_vencimiento AS fecha_vencimiento,
       f.estado AS estado
ORDER BY puntaje_impacto DESC, saldo DESC, dias_atraso DESC;

// 2. Detectar facturas con posibles inconsistencias (escalamiento)
MATCH (bp:BusinessPartner)-[:TIENE_FACTURA]->(f:Factura)
WHERE f.saldo_pendiente IS NULL
   OR f.saldo_pendiente < 0
   OR f.dias_de_atraso IS NULL
   OR f.dias_de_atraso < 0
   OR (f.fecha_vencimiento IS NOT NULL AND f.fecha_emision IS NOT NULL AND f.fecha_vencimiento < f.fecha_emision)
RETURN f.id AS factura_id,
       bp.nombre AS socio_nombre,
       f.saldo_pendiente AS saldo_pendiente,
       f.dias_de_atraso AS dias_de_atraso,
       f.fecha_emision AS fecha_emision,
       f.fecha_vencimiento AS fecha_vencimiento;