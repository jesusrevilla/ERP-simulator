// 06. Centros alternos registrados por operación (conocimiento para reasignar)
MATCH (h:HojaRuta)-[:TIENE_OPERACION]->(op:Operacion)-[:SE_REALIZA_EN]->(principal:CentroTrabajo)
MATCH (op)-[a:ALTERNATIVA]->(alterno:CentroTrabajo)
RETURN h.numero           AS ruta,
       op.secuencia       AS secuencia,
       principal.codigo   AS centro_principal,
       alterno.codigo     AS centro_alterno,
       a.factor_tiempo    AS factor_tiempo,
       alterno.activo     AS alterno_activo
ORDER BY ruta, secuencia, centro_alterno;
