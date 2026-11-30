// 07. Recorrido de la ruta (camino SIGUIENTE), tiempo de flujo unitario y
// operación limitante (Teoría de Restricciones): la que permite menos unidades
// por periodo con la capacidad de su centro.
MATCH (p:Periodo {codigo: $periodo})
MATCH (h:HojaRuta)-[:TIENE_OPERACION]->(inicio:Operacion {secuencia: 1})
MATCH camino = (inicio)-[:SIGUIENTE*0..]->(fin:Operacion)
WHERE NOT (fin)-[:SIGUIENTE]->()
WITH p, h, nodes(camino) AS ops
UNWIND ops AS op
MATCH (op)-[:SE_REALIZA_EN]->(ct:CentroTrabajo)
WITH h, ops, op, ct,
     CASE WHEN ct.activo
          THEN ct.capacidad_horas_dia * 60 * p.dias_habiles - ct.mantenimiento_min
          ELSE 0 END AS capacidad_min
WITH h, ops, op, ct,
     CASE WHEN capacidad_min <= op.preparacion_min THEN 0
          ELSE toInteger(floor(toFloat(capacidad_min - op.preparacion_min) / op.ejecucion_min))
     END AS unidades_max
ORDER BY unidades_max ASC, op.secuencia ASC
WITH h, ops, collect({etapa: op.etapa, centro: ct.codigo, unidades_max: unidades_max}) AS limites
RETURN h.numero AS ruta,
       [o IN ops | o.etapa] AS secuencia_etapas,
       reduce(t = 0, o IN ops | t + o.ejecucion_min) AS flujo_unitario_min,
       limites[0].etapa  AS etapa_limitante,
       limites[0].centro AS centro_limitante,
       limites[0].unidades_max AS unidades_max_periodo
ORDER BY ruta;
