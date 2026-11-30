// Restricciones de unicidad para integridad de nodos
CREATE CONSTRAINT empleado_matricula_unique IF NOT EXISTS FOR (e:Empleado) REQUIRE e.matricula IS UNIQUE;
CREATE CONSTRAINT producto_sku_unique IF NOT EXISTS FOR (p:Producto) REQUIRE p.sku IS UNIQUE;
CREATE CONSTRAINT orden_folio_unique IF NOT EXISTS FOR (o:OrdenCompra) REQUIRE o.folio IS UNIQUE;

// Creación idempotente de nodos del ERP
MERGE (e1:Empleado {matricula: '184830', nombre: 'Axel Leos', departamento: 'Logística y Compras'})
MERGE (e2:Empleado {matricula: '183394', nombre: 'Operador Almacén', departamento: 'Inventario'})

MERGE (p1:Producto {sku: 'SERVER-01', nombre: 'Servidor Rack', precio: 5000, stock_minimo: 5})
MERGE (p2:Producto {sku: 'SWITCH-24P', nombre: 'Switch Administrable 24P', precio: 1800, stock_minimo: 10})
MERGE (p3:Producto {sku: 'UPS-3000VA', nombre: 'UPS Respaldo 3000VA', precio: 2400, stock_minimo: 4})

MERGE (o1:OrdenCompra {folio: 'ORD-2026-001', estado: 'Procesada', fecha: '2026-11-29'})
MERGE (o2:OrdenCompra {folio: 'ORD-2026-002', estado: 'Pendiente', fecha: '2026-11-29'})

// Creación de relaciones operativas
MERGE (e1)-[:GENERO_ORDEN]->(o1)
MERGE (e2)-[:GENERO_ORDEN]->(o2)

MERGE (o1)-[:CONTIENE_PRODUCTO {cantidad: 3}]->(p1)
MERGE (o1)-[:CONTIENE_PRODUCTO {cantidad: 12}]->(p2)
MERGE (o2)-[:CONTIENE_PRODUCTO {cantidad: 2}]->(p3);