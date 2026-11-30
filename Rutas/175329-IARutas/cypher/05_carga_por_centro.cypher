// 05. Carga vs capacidad por centro de trabajo en el periodo (utilización)
MATCH (p:Periodo {codigo: $periodo})
MATCH (ct:CentroTrabajo)
OPTIONAL MATCH (od:OrdenProduccion)-[:USA_RUTA]->(:HojaRuta)-[:TIENE_OPERACION]->(op:Operacion)-[:SE_REALIZA_EN]->(ct)
WHERE od.estatus IN ['LIBERADA', 'PLANIFICADA']
  AND od.fecha_inicio <= p.fecha_fin
  AND od.fecha_fin >= p.fecha_inicio
WITH p, ct,
     sum(CASE WHEN od IS NULL THEN 0 ELSE op.preparacion_min + op.ejecucion_min * od.cantidad END) AS carga_min,
     count(od) AS operaciones
WITH ct, carga_min, operaciones,
     CASE WHEN ct.activo
          THEN ct.capacidad_horas_dia * 60 * p.dias_habiles - ct.mantenimiento_min
          ELSE 0 END AS capacidad_min
RETURN ct.codigo  AS centro,
       ct.nombre  AS nombre,
       ct.activo  AS activo,
       ct.costo_hora AS costo_hora,
       capacidad_min,
       carga_min,
       operaciones,
       CASE WHEN capacidad_min > 0 THEN round(toFloat(carga_min) / capacidad_min, 4) ELSE null END AS utilizacion
ORDER BY utilizacion IS NULL ASC, utilizacion DESC;
