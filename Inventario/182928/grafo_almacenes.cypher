// ============================================================================
// Proyecto de Agentes Inteligentes para ERP - Módulo de Inventario
// Alumno: 182928
// Issue: #410
// Agente: Enrutamiento de Almacenes, Ubicaciones (Bin Locations) y Drop Ship
// ============================================================================

// 1. Limpieza opcional para entorno de pruebas
// MATCH (n) DETACH DELETE n;

// 2. Creación de Almacenes (Físico, Recepción Temporal, Tránsito y Virtual Drop Ship)
CREATE (aFisico:Almacen {codigo: 'ALM-01', nombre: 'Almacén Central', tipo: 'FISICO'}),
       (aRecep:Almacen  {codigo: 'ALM-REC', nombre: 'Área de Recepción Temporal', tipo: 'RECEPCION_TEMPORAL'}),
       (aTrans:Almacen  {codigo: 'ALM-TRN', nombre: 'Zona de Tránsito', tipo: 'TRANSITO'}),
       (aDrop:Almacen   {codigo: 'ALM-DS',  nombre: 'Almacén Virtual Drop Ship', tipo: 'DROPSHIP'});

// 3. Creación de Ubicaciones (Bin Locations) con capacidad máxima
MATCH (aFisico:Almacen {codigo: 'ALM-01'}),
      (aRecep:Almacen  {codigo: 'ALM-REC'}),
      (aTrans:Almacen  {codigo: 'ALM-TRN'}),
      (aDrop:Almacen   {codigo: 'ALM-DS'})
CREATE (bA1:Ubicacion  {bin_code: 'BIN-A1',     zona: 'General',     capacidad_max: 50}),
       (bA2:Ubicacion  {bin_code: 'BIN-A2',     zona: 'Electrónica', capacidad_max: 30}),
       (bRec:Ubicacion {bin_code: 'BIN-REC-01', zona: 'Recepción',   capacidad_max: 100}),
       (bTrn:Ubicacion {bin_code: 'BIN-TRN-01', zona: 'Tránsito',    capacidad_max: 60}),
       (bDs:Ubicacion  {bin_code: 'BIN-DS-01',  zona: 'Virtual',     capacidad_max: 9999}),
       (aFisico)-[:CONTIENE]->(bA1),
       (aFisico)-[:CONTIENE]->(bA2),
       (aRecep)-[:CONTIENE]->(bRec),
       (aTrans)-[:CONTIENE]->(bTrn),
       (aDrop)-[:CONTIENE]->(bDs);

// 4. Creación de Artículos (Maestro de Artículos) y Proveedores
CREATE (art1:Articulo {item_code: 'ART-100', nombre: 'Monitor 24 pulgadas',     tipo: 'VENTA',      permite_dropship: true}),
       (art2:Articulo {item_code: 'ART-200', nombre: 'Laptop Pro 15 pulgadas',  tipo: 'VENTA',      permite_dropship: true}),
       (art3:Articulo {item_code: 'ART-300', nombre: 'Teclado Mecánico',        tipo: 'INVENTARIO', permite_dropship: false}),
       (art4:Articulo {item_code: 'ART-400', nombre: 'Tornillo Industrial M8',  tipo: 'INVENTARIO', permite_dropship: false}),
       (p1:Proveedor  {id: 'PROV-01', nombre: 'TechGlobal S.A.',              soporta_dropship: true}),
       (p2:Proveedor  {id: 'PROV-02', nombre: 'Suministros Industriales MX',  soporta_dropship: false}),
       (p1)-[:SURTE]->(art1),
       (p1)-[:SURTE]->(art2),
       (p2)-[:SURTE]->(art3),
       (p2)-[:SURTE]->(art4);

// 5. Asignación de inventario inicial en Bin Locations
MATCH (art1:Articulo {item_code: 'ART-100'}), (bA2:Ubicacion  {bin_code: 'BIN-A2'})
CREATE (art1)-[:ALMACENADO_EN {cantidad: 20}]->(bA2);

MATCH (art3:Articulo {item_code: 'ART-300'}), (bTrn:Ubicacion {bin_code: 'BIN-TRN-01'})
CREATE (art3)-[:ALMACENADO_EN {cantidad: 15}]->(bTrn);

// ============================================================================
// CONSULTAS CYPHER UTILIZADAS POR EL AGENTE
// ============================================================================

// Q1. Consultar inventario físico disponible de un artículo por Bin Location
// MATCH (art:Articulo {item_code: $item_code})-[r:ALMACENADO_EN]->(u:Ubicacion)<-[:CONTIENE]-(a:Almacen {tipo: 'FISICO'})
// WHERE r.cantidad > 0
// RETURN a.codigo AS almacen, u.bin_code AS bin_code, r.cantidad AS stock
// ORDER BY r.cantidad DESC;

// Q2. Consultar capacidad disponible en Bin Locations por tipo de almacén
// MATCH (a:Almacen {tipo: $tipo_almacen})-[:CONTIENE]->(u:Ubicacion)
// OPTIONAL MATCH (:Articulo)-[r:ALMACENADO_EN]->(u)
// WITH a, u, coalesce(sum(r.cantidad), 0) AS ocupado
// RETURN a.codigo AS almacen, u.bin_code AS bin_code, u.capacidad_max AS capacidad_max,
//        ocupado, (u.capacidad_max - ocupado) AS disponible
// ORDER BY disponible DESC;

// Q3. Verificar proveedor habilitado para envío directo (Drop Ship)
// MATCH (p:Proveedor {soporta_dropship: true})-[:SURTE]->(art:Articulo {item_code: $item_code, permite_dropship: true})
// MATCH (a:Almacen {tipo: 'DROPSHIP'})-[:CONTIENE]->(u:Ubicacion)
// RETURN p.id AS proveedor_id, p.nombre AS proveedor, a.codigo AS almacen_virtual, u.bin_code AS bin_virtual;

// Q4. Verificar stock en zona de tránsito para un artículo
// MATCH (art:Articulo {item_code: $item_code})-[r:ALMACENADO_EN]->(u:Ubicacion)<-[:CONTIENE]-(a:Almacen {tipo: 'TRANSITO'})
// WHERE r.cantidad > 0
// RETURN a.codigo AS almacen, u.bin_code AS bin_code, r.cantidad AS cantidad_en_transito;

// Q5. Visualizar el grafo completo de almacenes, ubicaciones, artículos y proveedores
// MATCH (n) OPTIONAL MATCH (n)-[r]->(m) RETURN n, r, m;
