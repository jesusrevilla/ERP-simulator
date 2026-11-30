// 08. El agente escribe sus decisiones en el grafo (enriquece el grafo de conocimiento)
// Parámetro: $decisiones (list de maps)
UNWIND $decisiones AS d
MATCH (ct:CentroTrabajo {codigo: d.centro})
CREATE (dec:Decision {
    id:         d.id,
    regla:      d.regla,
    tipo:       d.tipo,
    severidad:  d.severidad,
    estado:     d.estado,
    detalle:    d.detalle,
    periodo:    $periodo,
    creada_en:  datetime(),
    origen:     'agente_rutas_175329'
})
CREATE (dec)-[:SOBRE]->(ct)
WITH dec, d
OPTIONAL MATCH (od:OrdenProduccion {folio: d.folio})
FOREACH (_ IN CASE WHEN od IS NULL THEN [] ELSE [1] END |
    CREATE (dec)-[:AFECTA]->(od))
WITH dec, d
OPTIONAL MATCH (destino:CentroTrabajo {codigo: d.centro_destino})
FOREACH (_ IN CASE WHEN destino IS NULL THEN [] ELSE [1] END |
    CREATE (dec)-[:MUEVE_A]->(destino));
