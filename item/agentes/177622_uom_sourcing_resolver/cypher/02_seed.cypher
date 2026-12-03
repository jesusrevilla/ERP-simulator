// =====================================================================
// Agente 5 - UoM & Sourcing Parameter Resolver | 177622
// 02. Datos semilla (GENERADO por scripts/generar_seed_cypher.py)
// =====================================================================

// --- Unidades de medida --------------------------------------------
MERGE (u:Unit {code: 'PZA'}) SET u.name = 'Pieza', u.dimension = 'UnidadConteo';
MERGE (u:Unit {code: 'CAJA'}) SET u.name = 'Caja', u.dimension = 'UnidadConteo';
MERGE (u:Unit {code: 'TARIMA'}) SET u.name = 'Tarima', u.dimension = 'UnidadConteo';
MERGE (u:Unit {code: 'JERINGA'}) SET u.name = 'Jeringa', u.dimension = 'UnidadConteo';
MERGE (u:Unit {code: 'BOBINA'}) SET u.name = 'Bobina', u.dimension = 'UnidadConteo';
MERGE (u:Unit {code: 'G'}) SET u.name = 'Gramo', u.dimension = 'Masa';
MERGE (u:Unit {code: 'KG'}) SET u.name = 'Kilogramo', u.dimension = 'Masa';
MERGE (u:Unit {code: 'LB'}) SET u.name = 'Libra', u.dimension = 'Masa';
MERGE (u:Unit {code: 'OZ'}) SET u.name = 'Onza', u.dimension = 'Masa';
MERGE (u:Unit {code: 'M'}) SET u.name = 'Metro', u.dimension = 'Longitud';
MERGE (u:Unit {code: 'CM'}) SET u.name = 'Centimetro', u.dimension = 'Longitud';
MERGE (u:Unit {code: 'FT'}) SET u.name = 'Pie', u.dimension = 'Longitud';

// --- Equivalencias (grafo de conversion) ---------------------------
MATCH (a:Unit {code: 'KG'}), (b:Unit {code: 'G'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GLOBAL'}]->(b) SET r.factor = '1000', r.factorNum = toFloat('1000'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'LB'}), (b:Unit {code: 'KG'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GLOBAL'}]->(b) SET r.factor = '0.45359237', r.factorNum = toFloat('0.45359237'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'LB'}), (b:Unit {code: 'OZ'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GLOBAL'}]->(b) SET r.factor = '16', r.factorNum = toFloat('16'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'G'}), (b:Unit {code: 'OZ'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GLOBAL'}]->(b) SET r.factor = '0.035274', r.factorNum = toFloat('0.035274'), r.exact = false, r.authorized = true, r.nota = 'Factor heredado del ERP anterior, redondeado a 6 decimales';
MATCH (a:Unit {code: 'M'}), (b:Unit {code: 'CM'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GLOBAL'}]->(b) SET r.factor = '100', r.factorNum = toFloat('100'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'FT'}), (b:Unit {code: 'M'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GLOBAL'}]->(b) SET r.factor = '0.3048', r.factorNum = toFloat('0.3048'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'M'}), (b:Unit {code: 'FT'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GLOBAL'}]->(b) SET r.factor = '3.2808', r.factorNum = toFloat('3.2808'), r.exact = false, r.authorized = true, r.nota = 'Factor heredado, redondeado a 4 decimales';
MATCH (a:Unit {code: 'CAJA'}), (b:Unit {code: 'PZA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'CPU-R7-7700'}]->(b) SET r.factor = '10', r.factorNum = toFloat('10'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'CAJA'}), (b:Unit {code: 'PZA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'MB-B650'}]->(b) SET r.factor = '5', r.factorNum = toFloat('5'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'TARIMA'}), (b:Unit {code: 'CAJA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'MB-B650'}]->(b) SET r.factor = '40', r.factorNum = toFloat('40'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'CAJA'}), (b:Unit {code: 'PZA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'RAM-DDR5-16'}]->(b) SET r.factor = '25', r.factorNum = toFloat('25'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'TARIMA'}), (b:Unit {code: 'CAJA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'RAM-DDR5-16'}]->(b) SET r.factor = '20', r.factorNum = toFloat('20'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'CAJA'}), (b:Unit {code: 'PZA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'SSD-NVME-1TB'}]->(b) SET r.factor = '50', r.factorNum = toFloat('50'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'TARIMA'}), (b:Unit {code: 'PZA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'PSU-750W'}]->(b) SET r.factor = '30', r.factorNum = toFloat('30'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'CAJA'}), (b:Unit {code: 'PZA'}) MERGE (a)-[r:CONVERTS_TO {scope: 'GPU-RTX4060'}]->(b) SET r.factor = '4', r.factorNum = toFloat('4'), r.exact = true, r.authorized = true, r.nota = '';
MATCH (a:Unit {code: 'JERINGA'}), (b:Unit {code: 'G'}) MERGE (a)-[r:CONVERTS_TO {scope: 'PASTA-TERM'}]->(b) SET r.factor = '4', r.factorNum = toFloat('4'), r.exact = true, r.authorized = true, r.nota = 'Equivalencia autorizada conteo->masa (1 jeringa = 4 g)';
MATCH (a:Unit {code: 'BOBINA'}), (b:Unit {code: 'FT'}) MERGE (a)-[r:CONVERTS_TO {scope: 'CABLE-CU-14'}]->(b) SET r.factor = '1000', r.factorNum = toFloat('1000'), r.exact = true, r.authorized = true, r.nota = 'Equivalencia autorizada conteo->longitud (1 bobina = 1000 ft)';
MATCH (a:Unit {code: 'CAJA'}), (b:Unit {code: 'KG'}) MERGE (a)-[r:CONVERTS_TO {scope: 'SSD-NVME-1TB'}]->(b) SET r.factor = '2', r.factorNum = toFloat('2'), r.exact = true, r.authorized = false, r.nota = 'Equivalencia NO autorizada: debe ser rechazada por el agente';

// --- Articulos (Item_Master) ---------------------------------------
MATCH (u:Unit {code: 'PZA'}) MERGE (i:Item {code: 'CPU-R7-7700'}) SET i.name = 'CPU AMD Ryzen 7 7700', i.itemType = 'Componente', i.category = 'Procesadores', i.critical = true, i.onHand = 12, i.reorderPoint = 20, i.maxStock = 60, i.maxLeadTimeDays = 10 MERGE (i)-[:INVENTORY_UOM]->(u);
MATCH (u:Unit {code: 'PZA'}) MERGE (i:Item {code: 'MB-B650'}) SET i.name = 'Motherboard B650 ATX', i.itemType = 'Componente', i.category = 'Tarjetas madre', i.critical = true, i.onHand = 8, i.reorderPoint = 15, i.maxStock = 45, i.maxLeadTimeDays = 10 MERGE (i)-[:INVENTORY_UOM]->(u);
MATCH (u:Unit {code: 'PZA'}) MERGE (i:Item {code: 'RAM-DDR5-16'}) SET i.name = 'Memoria Kingston Fury 16GB DDR5', i.itemType = 'Componente', i.category = 'Memorias', i.critical = true, i.onHand = 40, i.reorderPoint = 50, i.maxStock = 150, i.maxLeadTimeDays = 7 MERGE (i)-[:INVENTORY_UOM]->(u);
MATCH (u:Unit {code: 'PZA'}) MERGE (i:Item {code: 'SSD-NVME-1TB'}) SET i.name = 'SSD 1TB NVMe Gen4', i.itemType = 'Componente', i.category = 'Almacenamiento', i.critical = true, i.onHand = 15, i.reorderPoint = 30, i.maxStock = 90, i.maxLeadTimeDays = 8 MERGE (i)-[:INVENTORY_UOM]->(u);
MATCH (u:Unit {code: 'PZA'}) MERGE (i:Item {code: 'PSU-750W'}) SET i.name = 'Fuente de poder 750W 80+ Gold', i.itemType = 'Componente', i.category = 'Energia', i.critical = false, i.onHand = 50, i.reorderPoint = 20, i.maxStock = 80, i.maxLeadTimeDays = 15 MERGE (i)-[:INVENTORY_UOM]->(u);
MATCH (u:Unit {code: 'PZA'}) MERGE (i:Item {code: 'GPU-RTX4060'}) SET i.name = 'Tarjeta grafica RTX 4060 8GB', i.itemType = 'Componente', i.category = 'Graficos', i.critical = true, i.onHand = 3, i.reorderPoint = 10, i.maxStock = 30, i.maxLeadTimeDays = 12 MERGE (i)-[:INVENTORY_UOM]->(u);
MATCH (u:Unit {code: 'G'}) MERGE (i:Item {code: 'PASTA-TERM'}) SET i.name = 'Pasta termica de plata', i.itemType = 'Consumible', i.category = 'Consumibles', i.critical = false, i.onHand = 120, i.reorderPoint = 200, i.maxStock = 1000, i.maxLeadTimeDays = 20 MERGE (i)-[:INVENTORY_UOM]->(u);
MATCH (u:Unit {code: 'M'}) MERGE (i:Item {code: 'CABLE-CU-14'}) SET i.name = 'Cable de cobre calibre 14 AWG', i.itemType = 'Consumible', i.category = 'Consumibles', i.critical = false, i.onHand = 150, i.reorderPoint = 300, i.maxStock = 900, i.maxLeadTimeDays = 10 MERGE (i)-[:INVENTORY_UOM]->(u);

// --- Proveedores (socios de negocio) --------------------------------
MERGE (v:Vendor {code: 'V001'}) SET v.name = 'Ingram Micro Mexico', v.status = 'Activo', v.capacityOrders = 3;
MERGE (v:Vendor {code: 'V002'}) SET v.name = 'CT Internacional', v.status = 'Activo', v.capacityOrders = 2;
MERGE (v:Vendor {code: 'V003'}) SET v.name = 'Exel del Norte', v.status = 'Bloqueado', v.capacityOrders = 5;
MERGE (v:Vendor {code: 'V004'}) SET v.name = 'PCH Mayoreo', v.status = 'Activo', v.capacityOrders = 3;
MERGE (v:Vendor {code: 'V005'}) SET v.name = 'ThermalTech USA', v.status = 'Activo', v.capacityOrders = 2;
MERGE (v:Vendor {code: 'V006'}) SET v.name = 'Cables y Conductores del Bajio', v.status = 'Activo', v.capacityOrders = 2;
MERGE (v:Vendor {code: 'V007'}) SET v.name = 'Grupo Dice', v.status = 'Bloqueado', v.capacityOrders = 4;

// --- Item_Vendor_Params ---------------------------------------------
MATCH (i:Item {code: 'CPU-R7-7700'}), (v:Vendor {code: 'V001'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 5, s.purchaseUom = 'CAJA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 52000;
MATCH (i:Item {code: 'CPU-R7-7700'}), (v:Vendor {code: 'V002'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 3, s.purchaseUom = 'CAJA', s.moq = 2, s.orderMultiple = 1, s.unitCost = 51500;
MATCH (i:Item {code: 'MB-B650'}), (v:Vendor {code: 'V003'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 4, s.purchaseUom = 'CAJA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 17500;
MATCH (i:Item {code: 'MB-B650'}), (v:Vendor {code: 'V004'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 7, s.purchaseUom = 'TARIMA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 680000;
MATCH (i:Item {code: 'MB-B650'}), (v:Vendor {code: 'V002'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 9, s.purchaseUom = 'CAJA', s.moq = 2, s.orderMultiple = 2, s.unitCost = 17800;
MATCH (i:Item {code: 'RAM-DDR5-16'}), (v:Vendor {code: 'V001'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 4, s.purchaseUom = 'CAJA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 23750;
MATCH (i:Item {code: 'RAM-DDR5-16'}), (v:Vendor {code: 'V004'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 2, s.purchaseUom = 'TARIMA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 460000;
MATCH (i:Item {code: 'SSD-NVME-1TB'}), (v:Vendor {code: 'V002'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 6, s.purchaseUom = 'CAJA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 72500;
MATCH (i:Item {code: 'SSD-NVME-1TB'}), (v:Vendor {code: 'V007'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 1, s.purchaseUom = 'PZA', s.moq = 10, s.orderMultiple = 10, s.unitCost = 1400;
MATCH (i:Item {code: 'PSU-750W'}), (v:Vendor {code: 'V004'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 10, s.purchaseUom = 'TARIMA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 54000;
MATCH (i:Item {code: 'GPU-RTX4060'}), (v:Vendor {code: 'V007'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 6, s.purchaseUom = 'CAJA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 25600;
MATCH (i:Item {code: 'GPU-RTX4060'}), (v:Vendor {code: 'V001'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 21, s.purchaseUom = 'CAJA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 25200;
MATCH (i:Item {code: 'PASTA-TERM'}), (v:Vendor {code: 'V005'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 15, s.purchaseUom = 'OZ', s.moq = 10, s.orderMultiple = 5, s.unitCost = 180;
MATCH (i:Item {code: 'PASTA-TERM'}), (v:Vendor {code: 'V002'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 4, s.purchaseUom = 'JERINGA', s.moq = 25, s.orderMultiple = 25, s.unitCost = 45;
MATCH (i:Item {code: 'CABLE-CU-14'}), (v:Vendor {code: 'V006'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = true, s.leadTimeDays = 3, s.purchaseUom = 'BOBINA', s.moq = 1, s.orderMultiple = 1, s.unitCost = 5200;
MATCH (i:Item {code: 'CABLE-CU-14'}), (v:Vendor {code: 'V001'}) MERGE (i)-[s:SUPPLIED_BY]->(v) SET s.preferred = false, s.leadTimeDays = 5, s.purchaseUom = 'M', s.moq = 100, s.orderMultiple = 50, s.unitCost = 19;

// --- Solicitudes de conversion -------------------------------------
MATCH (i:Item {code: 'RAM-DDR5-16'}) MERGE (r:ConversionRequest {id: 'REQ-01'}) SET r.qty = '3', r.fromUom = 'TARIMA', r.toUom = 'PZA', r.contexto = 'Recepcion de compra: 3 tarimas a piezas de inventario' MERGE (r)-[:FOR_ITEM]->(i);
MATCH (i:Item {code: 'PASTA-TERM'}) MERGE (r:ConversionRequest {id: 'REQ-02'}) SET r.qty = '500', r.fromUom = 'G', r.toUom = 'OZ', r.contexto = 'Cotizacion a proveedor que vende en onzas' MERGE (r)-[:FOR_ITEM]->(i);
MATCH (i:Item {code: 'CABLE-CU-14'}) MERGE (r:ConversionRequest {id: 'REQ-03'}) SET r.qty = '2', r.fromUom = 'BOBINA', r.toUom = 'M', r.contexto = 'Recepcion de 2 bobinas a metros de inventario' MERGE (r)-[:FOR_ITEM]->(i);
MATCH (i:Item {code: 'RAM-DDR5-16'}) MERGE (r:ConversionRequest {id: 'REQ-04'}) SET r.qty = '2', r.fromUom = 'PZA', r.toUom = 'KG', r.contexto = 'Intento de conversion entre dimensiones incompatibles' MERGE (r)-[:FOR_ITEM]->(i);
MATCH (i:Item {code: 'CPU-R7-7700'}) MERGE (r:ConversionRequest {id: 'REQ-05'}) SET r.qty = '7', r.fromUom = 'PZA', r.toUom = 'CAJA', r.contexto = 'Venta de 7 piezas expresada en cajas' MERGE (r)-[:FOR_ITEM]->(i);
MATCH (i:Item {code: 'SSD-NVME-1TB'}) MERGE (r:ConversionRequest {id: 'REQ-06'}) SET r.qty = '1', r.fromUom = 'CAJA', r.toUom = 'KG', r.contexto = 'Uso de equivalencia no autorizada' MERGE (r)-[:FOR_ITEM]->(i);
MATCH (i:Item {code: 'PASTA-TERM'}) MERGE (r:ConversionRequest {id: 'REQ-07'}) SET r.qty = '10', r.fromUom = 'JERINGA', r.toUom = 'KG', r.contexto = 'Consumo en jeringas a kilogramos (conversion entre dimensiones autorizada)' MERGE (r)-[:FOR_ITEM]->(i);
