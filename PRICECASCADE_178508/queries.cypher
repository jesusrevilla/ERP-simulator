
// =====================================================
// PRICECASCADE & VALUATION OPTIMIZER
// Matricula: 178508
// Consultas para Neo4j
// =====================================================

// 1. Crear articulo, categoria y lista de precios

MERGE (i:Item {sku: $sku})
SET i.description = $description,
    i.standardCost = $standardCost,
    i.listPrice = $listPrice,
    i.minMarginPercentage = $minMargin

MERGE (c:ItemCategory {name: $category})
MERGE (p:PriceList {code: $priceListCode})

MERGE (i)-[:BELONGS_TO]->(c)
MERGE (i)-[:HAS_PRICE_IN]->(p);


// 2. Consultar listas de precios de un articulo

MATCH (i:Item {sku: $sku})
      -[:HAS_PRICE_IN]->(p:PriceList)

RETURN
    i.sku AS SKU,
    i.description AS Articulo,
    p.code AS Lista;


// 3. Consultar articulos por categoria

MATCH (i:Item)-[:BELONGS_TO]->
      (c:ItemCategory {name: $category})

RETURN
    i.sku AS SKU,
    i.description AS Articulo,
    i.standardCost AS Costo,
    i.listPrice AS Precio;


// 4. Identificar articulos con margen inferior al minimo

MATCH (i:Item)

WITH i,
     ((i.listPrice - i.standardCost)
     / i.listPrice) * 100 AS margen

WHERE i.listPrice > 0
AND margen < i.minMarginPercentage

RETURN
    i.sku AS SKU,
    margen AS MargenActual,
    i.minMarginPercentage AS MargenMinimo;


// 5. Consultar relaciones comerciales

MATCH (i:Item)-[:HAS_PRICE_IN]->(p:PriceList)

RETURN
    i.sku AS Articulo,
    collect(p.code) AS ListasDePrecios;
