// 04. Asignaciones orden x operación del periodo (insumo del sistema experto)
// Solo órdenes LIBERADA o PLANIFICADA que se traslapan con el periodo.
MATCH (p:Periodo {codigo: $periodo})
MATCH (od:OrdenProduccion)-[:USA_RUTA]->(h:HojaRuta)-[:TIENE_OPERACION]->(op:Operacion)-[:SE_REALIZA_EN]->(ct:CentroTrabajo)
WHERE od.estatus IN ['LIBERADA', 'PLANIFICADA']
  AND od.fecha_inicio <= p.fecha_fin
  AND od.fecha_fin >= p.fecha_inicio
RETURN od.folio            AS folio,
       od.prioridad        AS prioridad,
       toString(od.fecha_fin) AS fecha_fin,
       od.cantidad         AS cantidad,
       h.numero            AS ruta,
       op.secuencia        AS secuencia,
       op.etapa            AS etapa,
       ct.codigo           AS centro,
       op.preparacion_min  AS preparacion_min,
       op.ejecucion_min    AS ejecucion_min,
       op.preparacion_min + op.ejecucion_min * od.cantidad AS minutos
ORDER BY folio, secuencia;
