// @carga_limpiar
MATCH (n:RutaGuard) DETACH DELETE n

// @carga_ordenes
UNWIND $ordenes AS o
MERGE (n:Orden:RutaGuard {folio: o.folio})
SET n.estatus = o.estatus,
    n.cantidad = o.cantidad,
    n.fecha_inicio = o.fecha_inicio,
    n.fecha_fin = o.fecha_fin

// @carga_etapas
UNWIND $etapas AS e
MATCH (o:Orden:RutaGuard {folio: e.folio})
MERGE (x:Etapa:RutaGuard {id: e.folio + '-' + toString(e.secuencia)})
SET x.folio = e.folio,
    x.secuencia = e.secuencia,
    x.codigo = e.codigo,
    x.run_time_min = e.run_time_min,
    x.dias_espera = e.dias_espera,
    x.fecha_inicio = e.fecha_inicio,
    x.fecha_fin = e.fecha_fin
MERGE (o)-[:TIENE_ETAPA]->(x)
MERGE (a:Almacen:RutaGuard {codigo: e.almacen})
MERGE (x)-[:USA_ALMACEN]->(a)

// @carga_precedencias
UNWIND $precedencias AS p
MATCH (a:Etapa:RutaGuard {id: p.desde})
MATCH (b:Etapa:RutaGuard {id: p.hasta})
MERGE (a)-[:PRECEDE_A]->(b)

// @carga_lineas
UNWIND $lineas AS l
MATCH (o:Orden:RutaGuard {folio: l.folio})
MERGE (m:Material:RutaGuard {codigo: l.material})
SET m.costo = l.costo
CREATE (ln:Linea:RutaGuard {id: l.id, planificada: l.planificada, despachada: l.despachada})
CREATE (o)-[:INCLUYE]->(ln)
CREATE (ln)-[:DE_MATERIAL]->(m)
WITH ln, l
OPTIONAL MATCH (e:Etapa:RutaGuard {id: l.folio + '-' + toString(l.secuencia)})
FOREACH (uno IN CASE WHEN e IS NULL THEN [] ELSE [1] END | CREATE (e)-[:CONTIENE]->(ln))

// @carga_existencias
UNWIND $existencias AS x
MERGE (a:Almacen:RutaGuard {codigo: x.almacen})
MERGE (m:Material:RutaGuard {codigo: x.material})
MERGE (a)-[r:ALMACENA]->(m)
SET r.cantidad = x.cantidad

// @consulta_ordenes
MATCH (o:Orden:RutaGuard)
RETURN o.folio AS folio, o.estatus AS estatus, o.cantidad AS cantidad,
       o.fecha_inicio AS fecha_inicio, o.fecha_fin AS fecha_fin
ORDER BY folio

// @consulta_etapas
MATCH (o:Orden:RutaGuard)-[:TIENE_ETAPA]->(e:Etapa:RutaGuard)-[:USA_ALMACEN]->(a:Almacen:RutaGuard)
RETURN o.folio AS folio, e.secuencia AS secuencia, e.codigo AS codigo,
       e.run_time_min AS run_time_min, e.dias_espera AS dias_espera,
       e.fecha_inicio AS fecha_inicio, e.fecha_fin AS fecha_fin, a.codigo AS almacen
ORDER BY folio, secuencia

// @consulta_precedencias
MATCH (a:Etapa:RutaGuard)-[:PRECEDE_A]->(b:Etapa:RutaGuard)
RETURN a.folio AS folio, a.secuencia AS desde, b.secuencia AS hasta
ORDER BY folio, desde

// @consulta_lineas
MATCH (o:Orden:RutaGuard)-[:INCLUYE]->(ln:Linea:RutaGuard)-[:DE_MATERIAL]->(m:Material:RutaGuard)
OPTIONAL MATCH (e:Etapa:RutaGuard)-[:CONTIENE]->(ln)
RETURN ln.id AS id, o.folio AS folio, e.secuencia AS secuencia, m.codigo AS material,
       ln.planificada AS planificada, ln.despachada AS despachada, m.costo AS costo
ORDER BY folio, id

// @consulta_existencias
MATCH (a:Almacen:RutaGuard)-[r:ALMACENA]->(m:Material:RutaGuard)
RETURN a.codigo AS almacen, m.codigo AS material, r.cantidad AS cantidad
ORDER BY almacen, material
