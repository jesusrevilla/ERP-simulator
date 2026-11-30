// 01. Restricciones de unicidad del grafo de conocimiento de Rutas (175329)
CREATE CONSTRAINT ct_codigo_175329 IF NOT EXISTS
FOR (c:CentroTrabajo) REQUIRE c.codigo IS UNIQUE;

CREATE CONSTRAINT orden_folio_175329 IF NOT EXISTS
FOR (o:OrdenProduccion) REQUIRE o.folio IS UNIQUE;

CREATE CONSTRAINT material_codigo_175329 IF NOT EXISTS
FOR (m:Material) REQUIRE m.codigo IS UNIQUE;
