// Modelo de Grafo de Conocimiento: Clasificacion ABC-XYZ, Rotacion (DIO) y Lotes Economicos (EOQ)
// Matricula: 176453 - TechAssembly S.A.

// 1. Nodos base de producto terminado y almacen
MERGE (p:ProductoEnsamble {codigo: 'PC001'})
SET p.nombre = 'Gaming PC';

MERGE (al:Almacen {id: 'ALM-CENT-01'})
SET al.nombre = 'Almacen Central Componentes',
    al.presupuesto_maximo = 1050000.0,
    al.capacidad_maxima_unidades = 620;

// 2. Catalogo de categorias ABC y patrones de demanda XYZ
MERGE (:CategoriaABC {codigo: 'A', descripcion: 'Alto impacto economico (~80% del valor de consumo)'});
MERGE (:CategoriaABC {codigo: 'B', descripcion: 'Impacto economico medio (~15% del valor de consumo)'});
MERGE (:CategoriaABC {codigo: 'C', descripcion: 'Bajo impacto economico (~5% del valor de consumo)'});

MERGE (:PatronXYZ {codigo: 'X', descripcion: 'Demanda estable (CV <= 0.25)'});
MERGE (:PatronXYZ {codigo: 'Y', descripcion: 'Demanda con variabilidad moderada (0.25 < CV <= 0.50)'});
MERGE (:PatronXYZ {codigo: 'Z', descripcion: 'Demanda erratica o intermitente (CV > 0.50)'});

// 3. Politicas diferenciadas de inventario
MERGE (:PoliticaInventario {nombre: 'Revision Continua EOQ', revision: 'Continua', enfoque: 'Control estricto y alta rotacion'});
MERGE (:PoliticaInventario {nombre: 'EOQ con Margen de Variabilidad', revision: 'Continua', enfoque: 'Lote economico con ajuste por oscilacion'});
MERGE (:PoliticaInventario {nombre: 'Compra Bajo Demanda / Contrato Marco', revision: 'Por evento', enfoque: 'Evitar capital inmovilizado por demanda erratica'});
MERGE (:PoliticaInventario {nombre: 'Revision Periodica EOQ', revision: 'Periodica', enfoque: 'Balance costo de orden vs mantenimiento'});
MERGE (:PoliticaInventario {nombre: 'Min-Max Dinamico', revision: 'Periodica', enfoque: 'Ajuste trimestral de maximos'});
MERGE (:PoliticaInventario {nombre: 'Compra Consolidada Bajo Pedido', revision: 'Bajo pedido', enfoque: 'Reducir sobreinventario en B erratico'});
MERGE (:PoliticaInventario {nombre: 'Suministro Programado Estandar', revision: 'Periodica', enfoque: 'Lotes amplios de bajo costo de mantenimiento'});
MERGE (:PoliticaInventario {nombre: 'Min-Max Estatico', revision: 'Periodica', enfoque: 'Control simplificado de baja prioridad'});
MERGE (:PoliticaInventario {nombre: 'Compra Ocasional / Sin Stock Excedente', revision: 'Bajo demanda', enfoque: 'Minimizar almacenamiento innecesario'});

// 4. Articulos base del ensamble Gaming PC
MERGE (gpu:Articulo {codigo: 'GPU001'})
SET gpu.nombre = 'Graphics Card RTX',
    gpu.stock_actual = 20,
    gpu.costo_unitario = 11500.0,
    gpu.cuadrante_abc_xyz = 'AX',
    gpu.rotacion_anual = 17.7,
    gpu.dio = 20.62,
    gpu.eoq = 16;

MERGE (cpu:Articulo {codigo: 'CPU001'})
SET cpu.nombre = 'CPU Ryzen 7',
    cpu.stock_actual = 50,
    cpu.costo_unitario = 5800.0,
    cpu.cuadrante_abc_xyz = 'AX',
    cpu.rotacion_anual = 7.2,
    cpu.dio = 50.69,
    cpu.eoq = 20;

MERGE (mb:Articulo {codigo: 'MB001'})
SET mb.nombre = 'Motherboard B650',
    mb.stock_actual = 45,
    mb.costo_unitario = 3400.0,
    mb.cuadrante_abc_xyz = 'AY',
    mb.rotacion_anual = 7.73,
    mb.dio = 47.2,
    mb.eoq = 24;

MERGE (ram:Articulo {codigo: 'RAM001'})
SET ram.nombre = 'RAM 16GB DDR5',
    ram.stock_actual = 200,
    ram.costo_unitario = 1100.0,
    ram.cuadrante_abc_xyz = 'BX',
    ram.rotacion_anual = 3.56,
    ram.dio = 102.53,
    ram.eoq = 50;

MERGE (ssd:Articulo {codigo: 'SSD001'})
SET ssd.nombre = 'SSD 1TB NVMe',
    ssd.stock_actual = 75,
    ssd.costo_unitario = 1450.0,
    ssd.cuadrante_abc_xyz = 'BY',
    ssd.rotacion_anual = 4.53,
    ssd.dio = 80.51,
    ssd.eoq = 29;

MERGE (psu:Articulo {codigo: 'PSU001'})
SET psu.nombre = 'Power Supply 750W',
    psu.stock_actual = 40,
    psu.costo_unitario = 1650.0,
    psu.cuadrante_abc_xyz = 'BZ',
    psu.rotacion_anual = 8.0,
    psu.dio = 45.62,
    psu.eoq = 30;

// 5. Relaciones estructurales BOM, almacen y clasificacion
MATCH (p:ProductoEnsamble {codigo: 'PC001'}), (al:Almacen {id: 'ALM-CENT-01'})
MATCH (gpu:Articulo {codigo: 'GPU001'}), (cpu:Articulo {codigo: 'CPU001'}), (mb:Articulo {codigo: 'MB001'})
MATCH (ram:Articulo {codigo: 'RAM001'}), (ssd:Articulo {codigo: 'SSD001'}), (psu:Articulo {codigo: 'PSU001'})
MERGE (p)-[:REQUIERE {cantidad: 1}]->(gpu)
MERGE (p)-[:REQUIERE {cantidad: 1}]->(cpu)
MERGE (p)-[:REQUIERE {cantidad: 1}]->(mb)
MERGE (p)-[:REQUIERE {cantidad: 2}]->(ram)
MERGE (p)-[:REQUIERE {cantidad: 1}]->(ssd)
MERGE (p)-[:REQUIERE {cantidad: 1}]->(psu)
MERGE (al)-[:ALMACENA {stock: gpu.stock_actual}]->(gpu)
MERGE (al)-[:ALMACENA {stock: cpu.stock_actual}]->(cpu)
MERGE (al)-[:ALMACENA {stock: mb.stock_actual}]->(mb)
MERGE (al)-[:ALMACENA {stock: ram.stock_actual}]->(ram)
MERGE (al)-[:ALMACENA {stock: ssd.stock_actual}]->(ssd)
MERGE (al)-[:ALMACENA {stock: psu.stock_actual}]->(psu);

MATCH (a:Articulo)
WHERE a.cuadrante_abc_xyz IS NOT NULL
WITH a, substring(a.cuadrante_abc_xyz, 0, 1) AS abc, substring(a.cuadrante_abc_xyz, 1, 1) AS xyz
MATCH (c:CategoriaABC {codigo: abc}), (px:PatronXYZ {codigo: xyz})
MERGE (a)-[:CLASIFICADO_ABC]->(c)
MERGE (a)-[:TIENE_VARIABILIDAD]->(px);

// 6. Consultas analiticas Cypher de validacion
MATCH (al:Almacen)-[:ALMACENA]->(a:Articulo)-[:CLASIFICADO_ABC]->(c:CategoriaABC)
RETURN al.nombre AS almacen, a.codigo AS codigo, a.nombre AS articulo,
       c.codigo AS clase_abc, a.cuadrante_abc_xyz AS cuadrante,
       a.dio AS dio_dias, a.rotacion_anual AS rotacion, a.eoq AS lote_eoq,
       round(a.stock_actual * a.costo_unitario, 2) AS capital_invertido
ORDER BY capital_invertido DESC;

MATCH (p:ProductoEnsamble)-[:REQUIERE]->(a:Articulo)-[:CLASIFICADO_ABC]->(c:CategoriaABC {codigo: 'A'})
RETURN p.nombre AS producto_final, a.codigo AS componente_critico,
       a.nombre AS nombre, a.dio AS cobertura_dias, a.eoq AS eoq_recomendado;
