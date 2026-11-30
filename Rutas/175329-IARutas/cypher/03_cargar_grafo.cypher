// 03. Carga del grafo de conocimiento de rutas
// Parámetros: $periodo (map), $centros (list), $rutas (list), $ordenes (list)

// Periodo de planeación
MERGE (p:Periodo {codigo: $periodo.codigo})
SET p.fecha_inicio = date($periodo.fecha_inicio),
    p.fecha_fin    = date($periodo.fecha_fin),
    p.dias_habiles = $periodo.dias_habiles,
    p.origen       = 'agente_rutas_175329';

// Centros de trabajo (capacidad del periodo en minutos)
UNWIND $centros AS c
MERGE (ct:CentroTrabajo {codigo: c.codigo})
SET ct.nombre              = c.nombre,
    ct.capacidad_horas_dia = c.capacidad_horas_dia,
    ct.costo_hora          = c.costo_hora,
    ct.activo              = c.activo,
    ct.mantenimiento_min   = c.mantenimiento_min,
    ct.origen              = 'agente_rutas_175329';

// Hojas de ruta, material producido y operaciones con su centro principal
UNWIND $rutas AS r
MERGE (h:HojaRuta {numero: r.numero, version: r.version})
SET h.estatus = r.estatus, h.origen = 'agente_rutas_175329'
MERGE (m:Material {codigo: r.material})
SET m.origen = 'agente_rutas_175329'
MERGE (h)-[:PRODUCE]->(m)
WITH h, r
UNWIND r.operaciones AS op
MERGE (o:Operacion {ruta: r.numero, version: r.version, secuencia: op.secuencia})
SET o.etapa           = op.etapa,
    o.preparacion_min = op.preparacion_min,
    o.ejecucion_min   = op.ejecucion_min,
    o.origen          = 'agente_rutas_175329'
MERGE (h)-[:TIENE_OPERACION]->(o)
WITH o, op
MATCH (ct:CentroTrabajo {codigo: op.centro})
MERGE (o)-[:SE_REALIZA_EN]->(ct)
WITH o, op
UNWIND op.alternativas AS alt
MATCH (ca:CentroTrabajo {codigo: alt.centro})
MERGE (o)-[a:ALTERNATIVA]->(ca)
SET a.factor_tiempo = alt.factor_tiempo;

// Secuencia de la ruta: Operacion -[:SIGUIENTE]-> Operacion
MATCH (h:HojaRuta)-[:TIENE_OPERACION]->(o1:Operacion)
MATCH (h)-[:TIENE_OPERACION]->(o2:Operacion)
WHERE o2.secuencia = o1.secuencia + 1
MERGE (o1)-[:SIGUIENTE]->(o2);

// Órdenes de producción
UNWIND $ordenes AS od
MATCH (h:HojaRuta {numero: od.ruta})
MERGE (o:OrdenProduccion {folio: od.folio})
SET o.cantidad     = od.cantidad,
    o.prioridad    = od.prioridad,
    o.estatus      = od.estatus,
    o.fecha_inicio = date(od.fecha_inicio),
    o.fecha_fin    = date(od.fecha_fin),
    o.origen       = 'agente_rutas_175329'
MERGE (o)-[:USA_RUTA]->(h);
