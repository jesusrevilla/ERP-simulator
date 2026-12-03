# Reglas de Negocio — Gestión de Despacho y Picking

Proyecto Integrador ERP Inteligente · Issue #220 · Matrícula 181662
Repositorio: `jesusrevilla/ERP-simulator` (rama de trabajo `feature/181662`, fork `tacodepastor25/ERP-simulator`)

## Reglas ya existentes (módulo de Inventario)

Estas reglas están definidas en `Inventario/inventario_requerimientos.md` y aplican también al proceso de despacho y picking:

- **RN01 (Fórmula ATP):** La disponibilidad se calcula estrictamente como: Stock Físico (En Almacén) + Cantidad Pedida (Órdenes de Compra) − Cantidad Comprometida (Pedidos de Venta).
- **RN02 (Trazabilidad):** Si un artículo está marcado en el maestro como "Gestionado por Lotes", es obligatorio registrar el número de lote y su fecha de caducidad antes de guardar cualquier entrada al almacén.
- **RN03 (Inmutabilidad):** Todo movimiento que afecte el inventario físico genera un documento inmutable; no puede ser editado ni eliminado una vez creado, solo cancelado mediante un documento de reversión.

## Reglas nuevas (despacho y picking)

### RN04 — Reserva de stock por ubicación

Al confirmar un pedido de venta, el ERP reserva el stock por ubicación física (pasillo, rack, nivel y posición). El stock reservado deja de estar disponible para otros pedidos: pasa de disponible a comprometido en el cálculo ATP (RN01). Una reserva solo se libera cuando el pedido se despacha, se cancela o se reasigna.

### RN05 — Agrupación por zonas (wave picking)

El Agente de IA agrupa los pedidos pendientes por zonas cercanas del almacén y genera olas de picking. Cada ola tiene una sola ruta optimizada de recorrido. No se genera una lista de picking sin ola y ruta asignadas: la recolección siempre parte de una ola.

### RN06 — Selección de lotes FIFO / FEFO

Al surtir un artículo gestionado por lotes, la selección sigue FIFO (primeras entradas, primeras salidas). Si el artículo tiene fecha de caducidad, aplica FEFO (primero en caducar, primero en salir). El surtidor no puede tomar un lote distinto al indicado en la lista sin reasignación del Supervisor.

### RN07 — Verificación obligatoria antes del despacho

Ningún pedido sale del almacén sin verificación contra su lista de picking. Si la verificación encuentra un artículo o una cantidad incorrectos, el pedido no se despacha: se corrige el surtido y se vuelve a verificar. La verificación visual contra hoja impresa del proceso actual se sustituye por verificación contra la lista del sistema con lectura RFID o escaneo.

### RN08 — Ruta optimizada obligatoria

La ruta de recolección la define el Agente de IA y el Surtidor la sigue en el orden indicado. No se permite recolección sin ruta asignada. La asignación de ruta queda registrada como evento `EVT-L3-8823 Asignacion_Ruta_Picking` (ver `Inventario/181662`).

### RN09 — Rebaja de existencias en tiempo real

Tras la validación del surtido, el ERP rebaja automáticamente las existencias en tiempo real y genera los documentos de salida (nota de envío o remisión). El movimiento queda sujeto a RN03 (inmutabilidad) y a ID03 (si falla el asiento contable, rollback completo de la operación).

### RN10 — Backorder por ATP insuficiente

Si el ATP de un artículo es insuficiente (RN01), el pedido queda en backorder: el sistema emite la advertencia, bloquea la salida y no genera lista de picking para ese artículo. El pedido solo se surte cuando el ATP vuelve a ser positivo.

## Resumen

| Regla | Tema | Origen |
|---|---|---|
| RN01 | Fórmula ATP | `inventario_requerimientos.md` |
| RN02 | Trazabilidad por lote/serie | `inventario_requerimientos.md` |
| RN03 | Inmutabilidad de movimientos | `inventario_requerimientos.md` |
| RN04 | Reserva de stock por ubicación | Nueva — despacho y picking |
| RN05 | Agrupación por zonas (wave picking) | Nueva — despacho y picking |
| RN06 | Selección de lotes FIFO / FEFO | Nueva — despacho y picking |
| RN07 | Verificación obligatoria antes del despacho | Nueva — despacho y picking |
| RN08 | Ruta optimizada obligatoria | Nueva — despacho y picking |
| RN09 | Rebaja de existencias en tiempo real | Nueva — despacho y picking |
| RN10 | Backorder por ATP insuficiente | Nueva — despacho y picking |
