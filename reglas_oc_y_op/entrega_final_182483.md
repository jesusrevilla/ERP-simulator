# Entrega final — Reglas de órdenes de compra y producción

**Yazmin Guerrero Guevara · 182483 · Proyecto Integrador ERP Inteligente**

[Plan de trabajo #231](https://github.com/jesusrevilla/ERP-simulator/issues/231) · [Catálogo ISA-95](eventos_isa95/eventos_182483.json) · [Integridad de órdenes](../Integridad_de_las_transacciones/documentacion/04_integridad_ordenes.md)

## Documentos de la entrega

- [Diagramas](entrega_182483/diagramas.md)
- [Casos de uso](entrega_182483/casos_de_uso.md)
- [Reglas de negocio](entrega_182483/reglas_de_negocio.md)
- [KPIs](entrega_182483/kpis.md)

## Alcance y resultado esperado

TechAssembly necesita atender la demanda sin liberar producción con faltantes o saturar máquinas, y necesita evitar compras fuera de presupuesto y pagos con discrepancias. En el flujo actual, Ventas registra la demanda, Almacén revisa existencias, Compras emite la orden, Finanzas coteja documentos manualmente y Producción asigna recursos y estima costos. Esta propuesta define las decisiones verificables desde la demanda o el punto de reorden hasta el pago de la OC o el cierre de la OP.

## Requisitos para Bases de Datos e IA

| Información para Bases de Datos | Consulta o control requerido |
|---|---|
| Material, almacén, stock físico, reservas, suministro confirmado y política min/reorden/óptimo/máximo | Posición por material y almacén, faltante MRP y cantidad de reposición. |
| Proveedor, validación fiscal y vigencia, OC y partidas, centro de costos, saldo, compromisos, umbrales y firmas | Proveedor elegible, saldo disponible y trazabilidad de aprobación por OC. |
| Recepciones y facturas por partida de OC, unidades aceptadas y cantidad ya facturada | Discrepancias de cantidad, precio, importe, moneda o proveedor y detección de duplicados. |
| Producto, lote, BOM y versión, orden, reservas y registros de consumo | Requerimiento por OP y cobertura por material. |
| Línea, máquina, calendario, asignaciones, horas, tarifas y costos de OP | Disponibilidad por intervalo y comparación del costo real frente al estándar. |

Campos obligatorios y referencias a catálogos deben validarse con restricciones equivalentes a `NOT NULL` y `FK`. Usar cantidades enteras positivas para piezas, importes decimales de precisión definida y estados controlados. Registrar transiciones de OC desde pendiente de aprobación hasta emitida, recibida parcial o totalmente y pagada, y de OP desde planeada hasta liberada, en proceso y cerrada. Controlar rechazos y cancelaciones según el estado y liberar reservas al cancelar. Las reservas y actualizaciones de inventario se confirman de forma atómica, con revalidación de disponibilidad bajo concurrencia y rechazo de saldos negativos. Usar identificadores únicos de movimiento para evitar duplicados al reintentar.

| Decisión que apoya IA | Datos de entrada | Resultado y control humano |
|---|---|---|
| Recomendar reposición y nivel de firma | Posición, punto de reorden, óptimo, máximo, faltante, saldo y matriz de autorización | Propuesta y motivo o excepción. Compras y Finanzas conservan la aprobación. |
| Detectar discrepancias de pago | OC, recepción aceptada y factura por partida | Dictamen con diferencias por campo. El ERP bloquea por regla y Finanzas resuelve la excepción. |
| Recomendar reprogramación | Horario, duración, carga y recursos habilitados | Intervalo o recurso alterno con motivo. El planeador confirma y el ERP vuelve a validar al reservar. |

Las bases de datos y el ERP aplican las restricciones transaccionales. Las recomendaciones se registran con entradas, regla, decisión y fecha para auditoría. [Esquema MongoDB](esquemas_bd/esquema_mongodb.js) · [Esquema Neo4j](esquemas_bd/esquema_neo4j.cypher)

## Pruebas y evidencias

Escenarios de aceptación propuestos para el ERP. Los resultados de esta tabla son esperados. La evidencia de diseño está en el [modelo MRP y los tres flujos de control](entrega_182483/diagramas.md), los [casos de uso](entrega_182483/casos_de_uso.md) y el [catálogo de reglas ISA-95](eventos_isa95/eventos_182483.json).

| ID y nivel | Entrada o acción | Resultado esperado |
|---|---|---|
| U-01 · Unidad | Posición 29, 30 y 31, con punto de reorden 30 y mínimo 20 | Evaluar compra en 29 y 30. En 31 no generar compra automática. |
| U-02 · Unidad | Posición 25, reorden 30, óptimo 50, máximo 60, faltante neto 30 | Proponer 30 unidades. Si el faltante neto sube a 36, derivar la excepción porque supera el máximo. |
| U-03 · Unidad | Demanda 11, lote 5, BOM de 2 RAM por unidad, 29 RAM disponibles | Planear 15 unidades y requerir 30 RAM. La OP queda bloqueada por 1 RAM faltante. |
| U-04 · Unidad | OC por 1 001 MXN y saldo presupuestal de 1 000 MXN | Bloquear emisión por presupuesto insuficiente. |
| U-05 · Unidad | OC 10 piezas a 20 MXN, recepción aceptada de 6 y factura por 6 a 20 MXN, sin impuestos en el ejemplo | Conciliar 120 MXN si las demás claves coinciden. Una factura de 7 piezas o de 6 a 21 MXN queda bloqueada. |
| U-06 · Unidad | Máquina con 3 horas disponibles en el intervalo y operación de 4 horas | No reservar el intervalo y solicitar alternativa. |
| U-07 · Unidad | Cantidad nula, estado fuera del catálogo, referencia inexistente o retiro que dejaría stock negativo | Rechazar cada operación con un motivo rastreable. |
| F-01 · Funcional | Posición 25, reorden 30, óptimo 50 y máximo 60. Proveedor activo y fiscalmente vigente. Saldo suficiente y firma válida | Generar propuesta de 25 sin faltantes adicionales, emitir OC, registrar recepción aceptada y actualizar inventario. Si se quita la firma o se inactiva al proveedor, bloquear la emisión. |
| F-02 · Funcional | Factura válida para una recepción de 6 piezas, seguida de un segundo envío con el mismo proveedor y folio | Autorizar solo la primera. Bloquear el duplicado y registrar el motivo. |
| F-03 · Funcional | Demanda 11, lote 5, 30 RAM utilizables y capacidad suficiente. Materiales 600 MXN, mano de obra 2 h × 100 MXN y máquina 3 h × 100 MXN | Liberar OP de 15 con reservas, registrar consumo y entrada, cerrar con costo real de 1 100 MXN. Si el estándar es 1 080 MXN, registrar desviación absoluta de aproximadamente 1.85 %. |
| F-04 · Funcional | Repetir la OP con 29 RAM disponibles o con máquina saturada | Sin material, bloquear y evaluar reposición. Con saturación, mantener la OP pendiente hasta aprobar y reservar una alternativa. |
| F-05 · Funcional | Dos OP intentan reservar simultáneamente 30 RAM cada una con 30 RAM disponibles | Confirmar una sola reserva. Devolver un faltante para la otra y conservar el saldo disponible en cero. |
