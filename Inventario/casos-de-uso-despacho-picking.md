# Casos de Uso — Gestión de Despacho y Picking

Proyecto Integrador ERP Inteligente · Issue #220 · Matrícula 181662
Repositorio: `jesusrevilla/ERP-simulator` (rama de trabajo `feature/181662`, fork `tacodepastor25/ERP-simulator`)

## Actores

| Actor | Rol en el proceso |
|---|---|
| Ventas / Atención a Clientes | Genera o confirma el pedido de venta |
| Encargado de Almacén / Supervisor | Asigna las olas de picking y supervisa el despacho |
| Operador de Almacén / Surtidor | Ejecuta la recolección física de los artículos |
| Despachador / Verificador | Revisa, empaca y libera la mercancía |
| Transporte / Logística | Recibe la mercancía consolidada para su entrega |
| Agente de IA / ERP | Agrupa pedidos, optimiza rutas y rebaja existencias |

## UC-01 — Generar lista de picking

- **Actor principal:** Encargado de Almacén / Supervisor
- **Actores secundarios:** Agente de IA / ERP, Ventas / Atención a Clientes
- **Descripción:** A partir de un pedido de venta confirmado, el sistema genera la lista de surtido (picking list) con los artículos, cantidades y ubicaciones físicas (pasillo, rack, nivel, posición) desde donde deben recolectarse.
- **Precondiciones:**
  1. Existe un pedido de venta confirmado en el sistema.
  2. El ATP del pedido es positivo (RN01); si no lo es, el pedido queda en backorder y no se genera lista (RN10).
- **Flujo principal:**
  1. El Supervisor consulta los pedidos de venta confirmados y pendientes de surtido.
  2. El ERP calcula la disponibilidad ATP de cada artículo del pedido (RN01).
  3. El ERP reserva el stock por ubicación física: pasillo, rack, nivel y posición (RN04). El stock reservado deja de estar disponible para otros pedidos.
  4. El Agente de IA agrupa los pedidos pendientes por zonas cercanas (wave picking) y traza la secuencia óptima de recorrido (RN05).
  5. El ERP genera la lista de picking de la ola, con artículos, cantidades, lotes (RN02) y la ruta optimizada.
  6. El Supervisor asigna la ola a un Surtidor.
- **Flujos alternos / excepciones:**
  - 2a. ATP insuficiente: el sistema emite advertencia de backorder, bloquea la salida y no genera lista de picking (RN10, PF01).
  - 4a. Artículo gestionado por lotes: la lista exige registrar número de lote y fecha de caducidad (RN02, RN06).
- **Postcondiciones:** Lista de picking generada y asignada; stock reservado por ubicación; evento `EVT-L3-8823 Asignacion_Ruta_Picking` registrado (ver `Inventario/181662`).
- **Reglas asociadas:** RN01, RN02, RN04, RN05, RN06, RN10.
- **KPIs asociados:** KPI-01 (tiempo de ciclo de picking).

## UC-02 — Ejecutar surtido (recolección)

- **Actor principal:** Operador de Almacén / Surtidor
- **Actores secundarios:** Agente de IA / ERP
- **Descripción:** El Surtidor recorre el almacén siguiendo la ruta optimizada de la lista de picking y recolecta los artículos indicados, registrando cada toma con lectura RFID o escaneo.
- **Precondiciones:**
  1. Existe una lista de picking asignada al Surtidor (UC-01).
  2. La ruta de recolección fue asignada por el Agente de IA (RN08).
- **Flujo principal:**
  1. El Surtidor consulta su lista de picking y la ruta optimizada.
  2. El Surtidor se desplaza a la primera ubicación indicada (pasillo, rack, nivel).
  3. El Surtidor toma el artículo y registra la toma con lectura RFID o escaneo (evento `EVT-L1-6650 Lectura_Identificacion_Fisica`).
  4. Si el artículo es gestionado por lotes, registra el número de lote y verifica la caducidad (RN02, RN06).
  5. El Surtidor repite los pasos 2–4 hasta completar la ruta.
  6. El Surtidor entrega el material recolectado en la mesa de embalaje.
- **Flujos alternos / excepciones:**
  - 3a. El producto no está en la ubicación indicada: el Surtidor lo reporta y el Supervisor reasigna la toma a otra ubicación con stock reservado; no se toma un artículo distinto sin reasignación.
  - 4a. Lote inexistente o caducado: el sistema rechaza la toma y exige otro lote válido (RN02).
- **Postcondiciones:** Material surtido entregado en mesa de embalaje; tomas registradas con trazabilidad por lote/serie.
- **Reglas asociadas:** RN02, RN06, RN08.
- **KPIs asociados:** KPI-01 (tiempo de ciclo de picking), KPI-03 (pedidos preparados por hora por operador).

## UC-03 — Verificar y despachar pedido

- **Actor principal:** Despachador / Verificador
- **Actores secundarios:** Transporte / Logística, Agente de IA / ERP
- **Descripción:** El Despachador verifica el surtido contra la lista de picking, empaca la mercancía, el ERP rebaja las existencias en tiempo real y genera los documentos de salida; Transporte recibe la mercancía consolidada.
- **Precondiciones:**
  1. El material surtido está en la mesa de embalaje (UC-02).
  2. La lista de picking correspondiente está disponible para verificación.
- **Flujo principal:**
  1. El Despachador verifica el material surtido contra la lista de picking, artículo por artículo.
  2. El Despachador empaca la mercancía verificada.
  3. El ERP rebaja automáticamente las existencias en tiempo real y genera los documentos de salida: nota de envío o remisión (RN09).
  4. El movimiento genera un documento inmutable; no puede editarse ni eliminarse, solo cancelarse con un documento de reversión (RN03).
  5. El Despachador libera la mercancía y Transporte / Logística la recibe para su entrega.
- **Flujos alternos / excepciones:**
  - 1a. Discrepancia en la verificación (artículo o cantidad incorrectos): el pedido no se despacha; se corrige el surtido (UC-02) y se vuelve a verificar (RN07).
  - 3a. Falla en el asiento contable al rebajar existencias: se hace rollback completo de la operación (ID03).
- **Postcondiciones:** Pedido despachado con documentos de salida generados; existencias actualizadas en tiempo real; mercancía en manos de Transporte.
- **Reglas asociadas:** RN03, RN07, RN09.
- **KPIs asociados:** KPI-02 (tasa de precisión del surtido), KPI-04 (tiempo de permanencia en rampa).

## Trazabilidad con los diagramas BPMN

- El flujo AS-IS (`diagrama-bpmn-as-is.bpmn`) corresponde al proceso manual actual descrito en el Plan de Trabajo: lista impresa, recorrido sin ruta optimizada y verificación visual.
- El flujo TO-BE (`diagrama-bpmn-to-be.bpmn`) corresponde a estos tres casos de uso: UC-01 genera la lista y la ruta, UC-02 ejecuta la recolección y UC-03 verifica y despacha con rebaja en tiempo real.
