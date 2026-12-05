// Knowledge Graph - Recibos y Entregas (Matrícula: 179019)
// Restricciones de unicidad
CREATE CONSTRAINT socio_codigo_unique IF NOT EXISTS
FOR (s:Socio) REQUIRE s.codigo IS UNIQUE;

CREATE CONSTRAINT producto_sku_unique IF NOT EXISTS
FOR (p:Producto) REQUIRE p.sku IS UNIQUE;

CREATE CONSTRAINT recibo_folio_unique IF NOT EXISTS
FOR (r:Recibo) REQUIRE r.folio IS UNIQUE;

CREATE CONSTRAINT entrega_folio_unique IF NOT EXISTS
FOR (e:Entrega) REQUIRE e.folio IS UNIQUE;

// Carga inicial de catálogo y almacén
MERGE (a:Almacen {codigo: "ALM-PRINCIPAL"})
  SET a.nombre = "Almacén Principal SLP";

MERGE (prov:Socio {codigo: "P-0001"})
  SET prov.nombre = "Proveedora Industrial del Centro",
      prov.tipo = "PROVEEDOR",
      prov.activo = true;

MERGE (cli:Socio {codigo: "C-0001"})
  SET cli.nombre = "Comercializadora Potosina",
      cli.tipo = "CLIENTE",
      cli.activo = true;

MERGE (prod1:Producto {sku: "SKU-1001"})
  SET prod1.nombre = "Sensor Óptico Industrial",
      prod1.unidad = "PZA";

MERGE (prod2:Producto {sku: "SKU-1002"})
  SET prod2.nombre = "Válvula Neumática 1/2",
      prod2.unidad = "PZA";

// Registro de Recibo de Mercancía (Entrada)
MERGE (r1:Recibo {folio: "REC-179019-001"})
  SET r1.fecha = datetime("2026-11-28T10:00:00Z"),
      r1.estado = "REGISTRADO";

MERGE (prov)-[:EMITE_RECIBO]->(r1)
MERGE (r1)-[:INGRESA_A]->(a)
MERGE (r1)-[dr1:CONTIENE_ITEM]->(prod1)
  SET dr1.cantidad = 50,
      dr1.costo_unitario = 320.00;

// Registro de Entrega de Mercancía (Salida)
MERGE (e1:Entrega {folio: "ENT-179019-001"})
  SET e1.fecha = datetime("2026-11-28T12:30:00Z"),
      e1.estado = "REGISTRADA";

MERGE (cli)-[:RECIBE_ENTREGA]->(e1)
MERGE (e1)-[:SALE_DE]->(a)
MERGE (e1)-[de1:INCLUYE_ITEM]->(prod1)
  SET de1.cantidad = 12,
      de1.precio_unitario = 480.00;

// Consulta 1: Trazabilidad completa de entradas y salidas por producto
MATCH (p:Producto)
OPTIONAL MATCH (prov:Socio)-[:EMITE_RECIBO]->(r:Recibo)-[dr:CONTIENE_ITEM]->(p)
OPTIONAL MATCH (cli:Socio)-[:RECIBE_ENTREGA]->(e:Entrega)-[de:INCLUYE_ITEM]->(p)
RETURN p.sku AS sku,
       p.nombre AS producto,
       collect(DISTINCT {recibo: r.folio, proveedor: prov.nombre, cantidad: dr.cantidad}) AS entradas,
       collect(DISTINCT {entrega: e.folio, cliente: cli.nombre, cantidad: de.cantidad}) AS salidas
ORDER BY p.sku;

// Consulta 2: Flujo logístico por almacén
MATCH (a:Almacen)
OPTIONAL MATCH (r:Recibo)-[:INGRESA_A]->(a)
OPTIONAL MATCH (e:Entrega)-[:SALE_DE]->(a)
RETURN a.codigo AS almacen,
       count(DISTINCT r) AS total_recibos,
       count(DISTINCT e) AS total_entregas;
