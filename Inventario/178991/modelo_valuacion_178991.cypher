// Modelo de grafo para valuacion FIFO, promedio movil y conciliacion inmutable
// Matricula: 178991 - Modulo de Inventario

// limpiamos nodos previos de este modulo para poder correr las pruebas varias veces
MATCH (n)
WHERE n:ArticuloInv OR n:AlmacenInv OR n:ProveedorInv OR n:CapaCosto
   OR n:MovimientoInventario OR n:DocumentoReversion OR n:AsientoContable OR n:ConteoFisico
DETACH DELETE n;

// creacion de almacenes, proveedores y catalogo de articulos
CREATE (alm1:AlmacenInv {codigo: 'ALM-CENTRAL', nombre: 'Almacen Central Componentes', activo: true}),
       (alm2:AlmacenInv {codigo: 'ALM-ENSAMBLE', nombre: 'Almacen Linea Ensamble', activo: true}),
       (prov1:ProveedorInv {codigo: 'PROV-01', nombre: 'Mayorista Hardware MX', confiable: true}),
       (prov2:ProveedorInv {codigo: 'PROV-02', nombre: 'Importadora Silicon Norte', confiable: true}),
       (gpu:ArticuloInv {
           sku: 'GPU-RTX-4070',
           nombre: 'Tarjeta Grafica RTX 4070 12GB',
           metodoValuacion: 'FIFO',
           costoEstandar: 10500.00,
           costoPromedio: 10820.00,
           toleranciaConteoPct: 5.0,
           estado: 'Activo'
       }),
       (ssd:ArticuloInv {
           sku: 'SSD-NVME-1TB',
           nombre: 'Unidad SSD NVMe 1TB Gen4',
           metodoValuacion: 'PROMEDIO_MOVIL',
           costoEstandar: 1350.00,
           costoPromedio: 1410.00,
           toleranciaConteoPct: 5.0,
           estado: 'Activo'
       }),
       (ram:ArticuloInv {
           sku: 'RAM-DDR5-16G',
           nombre: 'Memoria RAM 16GB DDR5',
           metodoValuacion: 'ESTANDAR',
           costoEstandar: 1180.00,
           costoPromedio: 1180.00,
           toleranciaConteoPct: 5.0,
           estado: 'Activo'
       }),
       (psu:ArticuloInv {
           sku: 'PSU-600W-OLD',
           nombre: 'Fuente 600W Modelo Anterior',
           metodoValuacion: 'FIFO',
           costoEstandar: 950.00,
           costoPromedio: 950.00,
           toleranciaConteoPct: 5.0,
           estado: 'Inactivo'
       }),

       // capas de entrada para GPU (distintas fechas y precios de compra)
       (c1:CapaCosto {
           idCapa: 'CAPA-GPU-01',
           fechaEntrada: '2026-11-02',
           cantidadInicial: 6,
           cantidadDisponible: 4,
           costoUnitario: 10400.00
       }),
       (c2:CapaCosto {
           idCapa: 'CAPA-GPU-02',
           fechaEntrada: '2026-11-15',
           cantidadInicial: 8,
           cantidadDisponible: 8,
           costoUnitario: 11050.00
       }),
       (c3:CapaCosto {
           idCapa: 'CAPA-GPU-03',
           fechaEntrada: '2026-11-26',
           cantidadInicial: 5,
           cantidadDisponible: 5,
           costoUnitario: 11400.00
       }),

       // capas para SSD y RAM
       (c4:CapaCosto {
           idCapa: 'CAPA-SSD-01',
           fechaEntrada: '2026-11-08',
           cantidadInicial: 20,
           cantidadDisponible: 15,
           costoUnitario: 1380.00
       }),
       (c5:CapaCosto {
           idCapa: 'CAPA-SSD-02',
           fechaEntrada: '2026-11-21',
           cantidadInicial: 15,
           cantidadDisponible: 15,
           costoUnitario: 1440.00
       }),
       (c6:CapaCosto {
           idCapa: 'CAPA-RAM-01',
           fechaEntrada: '2026-11-10',
           cantidadInicial: 30,
           cantidadDisponible: 24,
           costoUnitario: 1180.00
       }),

       // movimientos registrados como documentos inmutables (RN03)
       (mov1:MovimientoInventario {
           folio: 'MOV-1001',
           tipo: 'SALIDA',
           fecha: '2026-11-18',
           cantidad: 2,
           costoTotal: 20800.00,
           estado: 'APLICADO',
           inmutable: true
       }),
       (pol1:AsientoContable {
           idPoliza: 'POL-5001',
           cuentaCargo: '5100-CostoVentas',
           cuentaAbono: '1150-Inventario',
           totalCargo: 20800.00,
           totalAbono: 20800.00
       }),

       // movimiento cancelado mediante documento de reversion sin borrar el original
       (mov2:MovimientoInventario {
           folio: 'MOV-1002',
           tipo: 'SALIDA',
           fecha: '2026-11-20',
           cantidad: 5,
           costoTotal: 6900.00,
           estado: 'REVERTIDO',
           inmutable: true
       }),
       (rev1:DocumentoReversion {
           folioReversion: 'REV-2001',
           fecha: '2026-11-21',
           motivo: 'Captura con cantidad equivocada en orden de salida',
           cantidadRestituida: 5,
           montoRevertido: 6900.00
       }),
       (pol2:AsientoContable {
           idPoliza: 'POL-5002',
           cuentaCargo: '5100-CostoVentas',
           cuentaAbono: '1150-Inventario',
           totalCargo: 6900.00,
           totalAbono: 6500.00
       }),

       // conteos fisicos levantados en almacen para conciliacion
       (cf1:ConteoFisico {
           idConteo: 'CNT-01',
           fecha: '2026-11-30',
           cantidadContada: 16,
           responsable: 'Turno Matutino'
       }),
       (cf2:ConteoFisico {
           idConteo: 'CNT-02',
           fecha: '2026-11-30',
           cantidadContada: 25,
           responsable: 'Turno Vespertino'
       }),

       // relaciones entre articulos, capas, almacenes y proveedores
       (gpu)-[:TIENE_CAPA]->(c1),
       (gpu)-[:TIENE_CAPA]->(c2),
       (gpu)-[:TIENE_CAPA]->(c3),
       (ssd)-[:TIENE_CAPA]->(c4),
       (ssd)-[:TIENE_CAPA]->(c5),
       (ram)-[:TIENE_CAPA]->(c6),

       (c1)-[:UBICADA_EN]->(alm1),
       (c2)-[:UBICADA_EN]->(alm1),
       (c3)-[:UBICADA_EN]->(alm2),
       (c4)-[:UBICADA_EN]->(alm1),
       (c5)-[:UBICADA_EN]->(alm1),
       (c6)-[:UBICADA_EN]->(alm1),

       (c1)-[:COMPRADA_A]->(prov1),
       (c2)-[:COMPRADA_A]->(prov1),
       (c3)-[:COMPRADA_A]->(prov2),
       (c4)-[:COMPRADA_A]->(prov1),
       (c5)-[:COMPRADA_A]->(prov2),
       (c6)-[:COMPRADA_A]->(prov1),

       // trazabilidad de movimientos, reversion y asientos
       (mov1)-[:AFECTA_ARTICULO]->(gpu),
       (mov1)-[:CONSUME_CAPA {cantidad: 2, costoUnitario: 10400.00}]->(c1),
       (mov1)-[:GENERA_POLIZA]->(pol1),

       (mov2)-[:AFECTA_ARTICULO]->(ssd),
       (mov2)-[:CONSUME_CAPA {cantidad: 5, costoUnitario: 1380.00}]->(c4),
       (mov2)-[:GENERA_POLIZA]->(pol2),
       (rev1)-[:CANCELA_A]->(mov2),

       (cf1)-[:CONTEO_DE]->(gpu),
       (cf1)-[:EN_ALMACEN]->(alm1),
       (cf2)-[:CONTEO_DE]->(ssd),
       (cf2)-[:EN_ALMACEN]->(alm1);

// Consulta 1: obtener capas con stock disponible ordenadas por fecha para aplicar FIFO
MATCH (a:ArticuloInv {sku: 'GPU-RTX-4070'})-[:TIENE_CAPA]->(c:CapaCosto)-[:UBICADA_EN]->(alm:AlmacenInv)
WHERE c.cantidadDisponible > 0
RETURN a.sku AS sku, alm.codigo AS almacen, c.idCapa AS capa, c.fechaEntrada AS fecha,
       c.cantidadDisponible AS disponible, c.costoUnitario AS costoUnitario
ORDER BY c.fechaEntrada ASC;

// Consulta 2: resumen de existencias y valor total en capas por articulo
MATCH (a:ArticuloInv)-[:TIENE_CAPA]->(c:CapaCosto)
RETURN a.sku AS sku, a.metodoValuacion AS metodo,
       sum(c.cantidadDisponible) AS stockTotal,
       round(sum(c.cantidadDisponible * c.costoUnitario), 2) AS valorTotalCapas,
       round(sum(c.cantidadDisponible * c.costoUnitario) / sum(c.cantidadDisponible), 2) AS promedioPonderado
ORDER BY a.sku;

// Consulta 3: historial de documentos revertidos verificando regla de inmutabilidad RN03
MATCH (r:DocumentoReversion)-[:CANCELA_A]->(m:MovimientoInventario)-[:AFECTA_ARTICULO]->(a:ArticuloInv)
RETURN r.folioReversion AS folioReversion, m.folio AS movimientoOriginal,
       a.sku AS sku, m.estado AS estadoMovimiento, m.inmutable AS esInmutable, r.motivo AS motivo;

// Consulta 4: detectar descuadres contables entre movimiento y asiento (regla ID03)
MATCH (m:MovimientoInventario)-[:GENERA_POLIZA]->(p:AsientoContable)
WHERE m.costoTotal <> p.totalCargo OR p.totalCargo <> p.totalAbono
RETURN m.folio AS folioMovimiento, m.costoTotal AS montoInventario,
       p.idPoliza AS poliza, p.totalCargo AS cargo, p.totalAbono AS abono;

// Consulta 5: comparar existencia en capas por almacen contra conteo fisico registrado
MATCH (cf:ConteoFisico)-[:CONTEO_DE]->(a:ArticuloInv),
      (cf)-[:EN_ALMACEN]->(alm:AlmacenInv)
OPTIONAL MATCH (a)-[:TIENE_CAPA]->(c:CapaCosto)-[:UBICADA_EN]->(alm)
WITH a, alm, cf, coalesce(sum(c.cantidadDisponible), 0) AS stockSistema
RETURN cf.idConteo AS conteo, a.sku AS sku, alm.codigo AS almacen,
       stockSistema, cf.cantidadContada AS stockFisico,
       (cf.cantidadContada - stockSistema) AS diferencia;
