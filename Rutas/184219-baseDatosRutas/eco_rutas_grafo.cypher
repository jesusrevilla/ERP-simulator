// =====================================================================
//  ECO de Hojas de Ruta - Knowledge Graph (Neo4j 5) - 184219
//
//  Modelo:
//    (:ECO)-[:MODIFICA]->(:RutaVersion)        version base del cambio
//    (:ECO)-[:GENERA]->(:RutaVersion)          version que produjo
//    (:ECO)-[:CAMBIA {accion, delta_min}]->(:EtapaRuta)
//    (:RutaVersion)-[:DERIVA_DE]->(:RutaVersion)
//    (:RutaVersion)-[:INCLUYE {secuencia, centro, tiempo_min, costo}]->(:EtapaRuta)
//    (:OrdenProduccion)-[:USA_VERSION]->(:RutaVersion)
//
//  sync_eco_neo4j.py lee PostgreSQL, pasa los parametros $versiones,
//  $operaciones, $ecos, $detalles y $ordenes, y ejecuta este archivo
//  sentencia por sentencia. Las consultas usan $numero, $folio y $fecha.
// =====================================================================

// ---------------------------------------------------------------------
// RESTRICCIONES
// ---------------------------------------------------------------------
CREATE CONSTRAINT ruta_version_id IF NOT EXISTS
FOR (v:RutaVersion) REQUIRE v.hoja_ruta_id IS UNIQUE;

CREATE CONSTRAINT etapa_ruta_codigo IF NOT EXISTS
FOR (e:EtapaRuta) REQUIRE e.codigo IS UNIQUE;

CREATE CONSTRAINT eco_folio IF NOT EXISTS
FOR (c:ECO) REQUIRE c.folio IS UNIQUE;

CREATE CONSTRAINT orden_produccion_folio IF NOT EXISTS
FOR (o:OrdenProduccion) REQUIRE o.folio IS UNIQUE;

// ---------------------------------------------------------------------
// CARGA (idempotente con MERGE)
// ---------------------------------------------------------------------
UNWIND $versiones AS r
MERGE (v:RutaVersion {hoja_ruta_id: r.hoja_ruta_id})
SET v.numero           = r.numero,
    v.version          = r.version,
    v.estatus          = r.estatus,
    v.vigente_desde    = date(r.vigente_desde),
    v.vigente_hasta    = date(r.vigente_hasta),
    v.tiempo_total_min = r.tiempo_total_min;

UNWIND $versiones AS r
WITH r WHERE r.hoja_origen_id IS NOT NULL
MATCH (n:RutaVersion {hoja_ruta_id: r.hoja_ruta_id})
MATCH (b:RutaVersion {hoja_ruta_id: r.hoja_origen_id})
MERGE (n)-[:DERIVA_DE]->(b);

UNWIND $operaciones AS r
MERGE (e:EtapaRuta {codigo: r.etapa})
SET e.descripcion = r.etapa_descripcion
WITH r, e
MATCH (v:RutaVersion {hoja_ruta_id: r.hoja_ruta_id})
MERGE (v)-[i:INCLUYE]->(e)
SET i.secuencia  = r.secuencia,
    i.centro     = r.centro,
    i.tiempo_min = r.tiempo_min,
    i.costo      = r.costo;

UNWIND $ecos AS r
MERGE (c:ECO {folio: r.folio})
SET c.tipo_cambio       = r.tipo_cambio,
    c.origen            = r.origen,
    c.prioridad         = r.prioridad,
    c.estatus           = r.estatus,
    c.fecha_efectividad = date(r.fecha_efectividad),
    c.motivo            = r.motivo,
    c.delta_min         = r.delta_min
WITH c, r
MATCH (b:RutaVersion {hoja_ruta_id: r.hoja_ruta_id})
MERGE (c)-[:MODIFICA]->(b)
WITH c, r
MATCH (n:RutaVersion) WHERE n.hoja_ruta_id = r.hoja_ruta_nueva_id
MERGE (c)-[:GENERA]->(n);

UNWIND $detalles AS r
MATCH (c:ECO {folio: r.folio})
MERGE (e:EtapaRuta {codigo: r.etapa})
MERGE (c)-[x:CAMBIA {accion: r.accion}]->(e)
SET x.delta_min     = r.delta_min,
    x.justificacion = r.justificacion;

UNWIND $ordenes AS r
MERGE (o:OrdenProduccion {folio: r.folio})
SET o.estatus      = r.estatus,
    o.fecha_inicio = date(r.fecha_inicio),
    o.cantidad     = r.cantidad
WITH o, r
MATCH (v:RutaVersion {hoja_ruta_id: r.hoja_ruta_id})
MERGE (o)-[:USA_VERSION]->(v);

// ---------------------------------------------------------------------
// CONSULTAS PARA LOS AGENTES
// ---------------------------------------------------------------------

// Q1 Linaje de versiones de una hoja de ruta
// Decision: explicar de donde viene cada version y que ECO la produjo.
MATCH (v:RutaVersion {numero: $numero})
OPTIONAL MATCH (v)-[:DERIVA_DE]->(b:RutaVersion)
OPTIONAL MATCH (c:ECO)-[:GENERA]->(v)
RETURN v.version AS version, v.estatus AS estatus,
       toString(v.vigente_desde) AS vigente_desde, toString(v.vigente_hasta) AS vigente_hasta,
       v.tiempo_total_min AS tiempo_total_min, b.version AS deriva_de,
       c.folio AS eco, c.origen AS origen
ORDER BY version;

// Q2 Version vigente a una fecha (RN-14)
// Decision: con que version se crea una orden que inicia en $fecha.
MATCH (v:RutaVersion {numero: $numero})
WHERE v.estatus <> 'BORRADOR'
  AND v.vigente_desde <= date($fecha)
  AND (v.vigente_hasta IS NULL OR v.vigente_hasta >= date($fecha))
RETURN $fecha AS fecha, v.version AS version, v.tiempo_total_min AS tiempo_total_min
ORDER BY version DESC
LIMIT 1;

// Q3 Cadena completa de cambios desde la version original
// Decision: tiempo acumulado que han agregado o quitado todos los ECO.
MATCH p = (ultima:RutaVersion {numero: $numero})-[:DERIVA_DE*0..]->(origen:RutaVersion)
WHERE NOT (origen)-[:DERIVA_DE]->() AND NOT ()-[:DERIVA_DE]->(ultima)
RETURN [n IN reverse(nodes(p)) | n.version] AS cadena_versiones,
       [n IN reverse(nodes(p)) | [(c:ECO)-[:GENERA]->(n) | c.folio][0]] AS ecos,
       origen.tiempo_total_min AS tiempo_original,
       ultima.tiempo_total_min AS tiempo_actual,
       ultima.tiempo_total_min - origen.tiempo_total_min AS delta_acumulado_min;

// Q4 Diferencias entre versiones consecutivas
// Decision: revisar solo las etapas que cambiaron antes de liberar.
MATCH (n:RutaVersion {numero: $numero})-[:DERIVA_DE]->(b:RutaVersion)
MATCH (e:EtapaRuta) WHERE (b)-[:INCLUYE]->(e) OR (n)-[:INCLUYE]->(e)
OPTIONAL MATCH (b)-[ib:INCLUYE]->(e)
OPTIONAL MATCH (n)-[inu:INCLUYE]->(e)
WITH b, n, e, ib, inu,
     CASE
         WHEN ib IS NULL THEN 'AGREGADA'
         WHEN inu IS NULL THEN 'ELIMINADA'
         WHEN ib.tiempo_min <> inu.tiempo_min OR ib.centro <> inu.centro THEN 'MODIFICADA'
         WHEN ib.secuencia <> inu.secuencia THEN 'REORDENADA'
         ELSE 'SIN_CAMBIO'
     END AS cambio
WHERE cambio <> 'SIN_CAMBIO'
RETURN b.version AS de_version, n.version AS a_version, e.codigo AS etapa, cambio,
       coalesce(inu.tiempo_min, 0) - coalesce(ib.tiempo_min, 0) AS delta_min
ORDER BY de_version, etapa;

// Q5 Ordenes abiertas impactadas por un ECO (F3)
// Decision: recrear las ordenes planificadas que inician despues de la efectividad.
MATCH (c:ECO {folio: $folio})-[:MODIFICA]->(v:RutaVersion)<-[:USA_VERSION]-(o:OrdenProduccion)
WHERE o.estatus IN ['PLANIFICADA', 'LIBERADA']
RETURN o.folio AS orden, o.estatus AS estatus, toString(o.fecha_inicio) AS fecha_inicio,
       CASE
           WHEN o.estatus = 'LIBERADA' THEN 'CONSERVAR (F3)'
           WHEN o.fecha_inicio >= c.fecha_efectividad THEN 'RECREAR'
           ELSE 'CONSERVAR'
       END AS accion,
       c.delta_min AS delta_min_ruta
ORDER BY fecha_inicio;

// Q6 Etapas con mas solicitudes de cambio
// Decision: priorizar estudios de tiempos en las etapas inestables.
MATCH (c:ECO)-[x:CAMBIA]->(e:EtapaRuta)
RETURN e.codigo AS etapa, count(x) AS solicitudes,
       sum(CASE WHEN c.estatus = 'IMPLEMENTADA' THEN 1 ELSE 0 END) AS implementadas,
       collect(DISTINCT c.origen) AS origenes
ORDER BY solicitudes DESC, etapa;

// Q7 ECO en proceso con su alcance
// Decision: que ECO revisar primero y cuantas ordenes tocaria.
MATCH (c:ECO)-[:MODIFICA]->(v:RutaVersion)
WHERE c.estatus IN ['ABIERTA', 'EN_REVISION', 'APROBADA']
OPTIONAL MATCH (v)<-[:USA_VERSION]-(o:OrdenProduccion)
WHERE o.estatus IN ['PLANIFICADA', 'LIBERADA']
RETURN c.folio AS eco, c.origen AS origen, c.prioridad AS prioridad,
       v.version AS version_base, toString(c.fecha_efectividad) AS efectividad,
       count(o) AS ordenes_abiertas,
       [(c)-[x:CAMBIA]->(e:EtapaRuta) | e.codigo + ':' + x.accion] AS cambios
ORDER BY efectividad;
