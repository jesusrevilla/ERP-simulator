# Casos de Uso: Módulo de Almacenes (Warehouses)

## CU-WH-01: Ejecutar Cálculo MRP Aislado por Almacén de Ensamble
* **Actor Principal:** Planeador de Producción / MRP
* **Actores Secundarios:** Motor ERP (PostgreSQL / Neo4j / MongoDB)
* **Precondiciones:** 
  * Almacenes `WH-PROD`, `WH-CENT` y `WH-QUAR` registrados en PostgreSQL.
  * Estructura BOM de *Gaming PC* cargada en Neo4j.
  * Orden de venta activa por 5 *Gaming PC*.
* **Flujo Principal:**
  1. El Planeador inicia el asistente MRP y selecciona el producto `Gaming PC`.
  2. Selecciona el alcance de ejecución **Por Almacén (`Run by Warehouse`)** eligiendo únicamente `WH-PROD`.
  3. El sistema consulta Neo4j para obtener los 6 componentes necesarios.
  4. El sistema consulta PostgreSQL filtrando `wh_code = 'WH-PROD'` y `include_in_mrp = TRUE`.
  5. El sistema resta el stock comprometido al stock físico de `WH-PROD` e ignora las existencias de `WH-CENT` y `WH-QUAR`.
  6. El sistema genera recomendaciones de abastecimiento exclusivamente para los faltantes de `WH-PROD` y guarda el log en MongoDB.
* **Postcondiciones:** Se generan sugerencias de compra/traslado dirigidas a `WH-PROD` sin comprometer stock en cuarentena.

---

## CU-WH-02: Compromiso y Reserva de Stock por Orden de Venta
* **Actor Principal:** Almacenista / Sistema Ventas
* **Precondiciones:** Existencia física disponible en `WH-PROD` o `WH-CENT`.
* **Flujo Principal:**
  1. Se confirma una Orden de Venta de *Gaming PC*.
  2. El sistema valida que `on_hand_qty - committed_qty >= cantidad_requerida` (Regla `RN-WH-02`).
  3. El sistema incrementa `committed_qty` en PostgreSQL dentro de una transacción atómica (ACID).
  4. El stock disponible para futuras corridas MRP se actualiza automáticamente.
* **Flujo Alternativo (Stock Insuficiente):** Si la cantidad solicitada supera el disponible, el sistema bloquea la reserva, evita saldos negativos y notifica al Agente Inteligente.

---

## CU-WH-03: Reabastecimiento Preventivo mediante Agente Inteligente
* **Actor Principal:** Agente Inteligente de Inventarios (IA)
* **Actores Secundarios:** Jefe de Almacén
* **Flujo Principal:**
  1. El Agente IA detecta que el componente *Graphics Card RTX* en `WH-PROD` cayó por debajo de su `reorder_point`.
  2. El Agente consulta el saldo libre en `WH-CENT` (`on_hand_qty - committed_qty`).
  3. Al confirmar existencias en `WH-CENT`, el Agente crea automáticamente una solicitud de traslado (`status = 'PENDING_APPROVAL'`) hacia `WH-PROD`.
  4. El Jefe de Almacén aprueba el traslado y PostgreSQL actualiza ambos almacenes simultáneamente.
