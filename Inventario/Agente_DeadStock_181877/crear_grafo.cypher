// =====================================================================
// Agente de Inventario Inmovilizado y Obsolescencia (Dead Stock)
// Matrícula: 181877 - Tema: Inventario
// Script de creación del Knowledge Graph con datos de prueba.
// Las fechas son relativas a hoy (date()), así los resultados siempre
// salen con la misma clasificación sin importar el día en que se ejecute.
// =====================================================================

// ---------- Limpieza (solo nodos de este agente) ----------
MATCH (n) WHERE n:DS_Articulo OR n:DS_Almacen OR n:DS_Movimiento
             OR n:DS_OrdenCompra OR n:DS_Alerta
DETACH DELETE n;

// ---------- Restricciones (integridad referencial, ID01) ----------
CREATE CONSTRAINT ds_articulo_itemcode IF NOT EXISTS
FOR (a:DS_Articulo) REQUIRE a.itemCode IS UNIQUE;

CREATE CONSTRAINT ds_almacen_codigo IF NOT EXISTS
FOR (w:DS_Almacen) REQUIRE w.codigo IS UNIQUE;

// ---------- Almacenes ----------
CREATE (:DS_Almacen {codigo: 'ALM-CEN', nombre: 'Almacén Central'});
CREATE (:DS_Almacen {codigo: 'ALM-NTE', nombre: 'Almacén Norte'});
CREATE (:DS_Almacen {codigo: 'ALM-SUR', nombre: 'Almacén Sur'});

// ---------- Artículos (Maestro) ----------
CREATE (:DS_Articulo {itemCode: 'A001', nombre: 'Tornillo M6',            costo: 2.50});
CREATE (:DS_Articulo {itemCode: 'A002', nombre: 'Monitor 24 pulgadas',    costo: 2800.00});
CREATE (:DS_Articulo {itemCode: 'A003', nombre: 'Teclado mecánico',       costo: 950.00});
CREATE (:DS_Articulo {itemCode: 'A004', nombre: 'Cable VGA',              costo: 85.00});
CREATE (:DS_Articulo {itemCode: 'A005', nombre: 'Impresora matriz punto', costo: 4200.00});
CREATE (:DS_Articulo {itemCode: 'A006', nombre: 'Mouse inalámbrico',      costo: 320.00});
CREATE (:DS_Articulo {itemCode: 'A007', nombre: 'Disco duro IDE 80GB',    costo: 600.00});

// ---------- Stock por almacén ----------
MATCH (a:DS_Articulo), (w:DS_Almacen)
WITH a, w,
     {A001_CEN: 5000, A002_CEN: 12, A003_CEN: 25, A004_CEN: 300,
      A005_CEN: 8,    A006_CEN: 40, A006_NTE: 60, A007_SUR: 30,
      A003_NTE: 10} AS stock
WITH a, w, stock[a.itemCode + '_' + substring(w.codigo, 4)] AS cantidad
WHERE cantidad IS NOT NULL
CREATE (a)-[:STOCK_EN {cantidad: cantidad}]->(w);

// ---------- Movimientos (entradas y salidas) ----------
// [itemCode, almacén, tipo, cantidad, días atrás]
UNWIND [
  ['A001','ALM-CEN','ENTRADA', 6000, 400], ['A001','ALM-CEN','SALIDA', 1000, 10],
  ['A002','ALM-CEN','ENTRADA',   20, 300], ['A002','ALM-CEN','SALIDA',    8, 120],
  ['A003','ALM-CEN','ENTRADA',   30, 280], ['A003','ALM-CEN','SALIDA',    5, 200],
  ['A003','ALM-NTE','ENTRADA',   20, 100], ['A003','ALM-NTE','SALIDA',   10, 15],
  ['A004','ALM-CEN','ENTRADA',  300, 500],
  ['A005','ALM-CEN','ENTRADA',   10, 700], ['A005','ALM-CEN','SALIDA',    2, 450],
  ['A006','ALM-CEN','ENTRADA',   50, 250], ['A006','ALM-CEN','SALIDA',   10, 230],
  ['A006','ALM-NTE','ENTRADA',   80,  60], ['A006','ALM-NTE','SALIDA',   20,  5],
  ['A007','ALM-SUR','ENTRADA',   30, 900]
] AS m
MATCH (a:DS_Articulo {itemCode: m[0]}), (w:DS_Almacen {codigo: m[1]})
CREATE (mov:DS_Movimiento {
          id: m[0] + '-' + m[1] + '-' + m[2] + '-' + toString(m[4]),
          tipo: m[2], cantidad: m[3],
          fecha: date() - duration({days: m[4]}),
          inmutable: true})
CREATE (mov)-[:AFECTA]->(a)
CREATE (mov)-[:REGISTRADO_EN]->(w);

// ---------- Órdenes de compra abiertas ----------
MATCH (a:DS_Articulo {itemCode: 'A005'})
CREATE (:DS_OrdenCompra {numero: 'OC-1001', estado: 'ABIERTA'})-[:INCLUYE {cantidad: 5}]->(a);

MATCH (a:DS_Articulo {itemCode: 'A001'})
CREATE (:DS_OrdenCompra {numero: 'OC-1002', estado: 'ABIERTA'})-[:INCLUYE {cantidad: 2000}]->(a);

MATCH (a:DS_Articulo {itemCode: 'A004'})
CREATE (:DS_OrdenCompra {numero: 'OC-1003', estado: 'ABIERTA'})-[:INCLUYE {cantidad: 100}]->(a);
