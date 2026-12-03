# Casos de Uso — Módulo OC y OP (182712)

**Matrícula:** `182712` (Rafael Sánchez Saucedo) · **Issue:** [#229](https://github.com/jesusrevilla/ERP-simulator/issues/229)

---

## 1. Actores del Proceso

| Actor | Rol y Responsabilidad Principal |
| :--- | :--- |
| **Planeador de Producción / MRP** | Ejecuta la explosión BOM ajustada por merma nominal, revisa disponibilidad neta y libera propuestas de OC/OP. |
| **Comprador** | Emite Órdenes de Compra con Incoterm, gestiona devoluciones y notas de crédito por rechazos de calidad. |
| **Proveedor** | Entrega componentes (`CPU001`..`GPU001`) con número de lote de origen, fecha de fabricación y fecha de caducidad. |
| **Almacenista / WMS** | Registra recepciones en `Inspección/Calidad`, controla ubicaciones y despacha materiales a línea por criterio **FEFO**. |
| **Inspector de Calidad / QMS** | Ejecuta pruebas QA sobre lotes en cuarentena y dicta aprobación, aceptación parcial o rechazo. |
| **Supervisor de Producción / MES** | Controla el ensamble en línea, gestiona eventos de `Paro de Línea`, aprueba sustituciones de lote y justifica desvíos de scrap $> \pm 3\%$. |
| **Gerencia / Finanzas** | Autoriza recepciones fuera de tolerancia ($\pm 5\%$) y aprueba ajustes contables auditados sobre órdenes/lotes cerrados. |
| **Agente de IA (ISA-95)** | Monitorea eventos `EVT-INT-001`..`009`, emite alertas preventivas, propone lotes sustitutos FEFO y ejecuta consultas de *Recall* inverso bajo control humano. |

---

## 2. Diagrama de Casos de Uso

```mermaid
flowchart LR
  MRP["Planeador MRP"] --> UC1(("CU-01 Explosión BOM con Merma"))
  MRP --> UC4(("CU-04 Reserva FEFO y Liberación OP"))
  COMP["Comprador"] --> UC2(("CU-02 Emisión OC y Devoluciones"))
  PROV["Proveedor"] --> UC3(("CU-03 Recepción en Cuarentena ±5%"))
  ALM["Almacenista WMS"] --> UC3
  ALM --> UC4
  QA["Inspector Calidad QMS"] --> UC3
  QA --> UC7(("CU-07 Recall Inverso por Lote"))
  SUP["Supervisor MES"] --> UC5(("CU-05 Paro de Línea y Sustitución"))
  SUP --> UC6(("CU-06 Cierre OP y Balance de Masa"))
  FIN["Gerencia / Finanzas"] --> UC3
  FIN --> UC6
  IA["Agente IA (EVT-INT-001..009)"] -. "alerta / recomienda" .-> UC3
  IA -. "propone lote FEFO" .-> UC5
  IA -. "valida cierre" .-> UC6
  IA -. "ejecuta genealogía inversa" .-> UC7
```

---

## 3. Especificación de Casos de Uso

### `CU-01` — Explosión BOM con Ajuste por Merma Técnica
- **Actor principal:** Planeador de Producción / MRP.
- **Precondiciones:** Demanda de `PC001` registrada, BOM vigente con porcentaje de merma nominal configurado y catálogo de materiales activo (`EVT-INT-002`).
- **Flujo principal:**
  1. El Planeador inicia la corrida MRP para `PC001`.
  2. El ERP calcula la cantidad bruta por componente aplicando $\text{Cantidad Bruta} = \frac{\text{Cantidad Neta}}{1 - \%\text{Merma Nominal}}$.
  3. El sistema consulta el stock disponible excluyendo explícitamente los lotes ubicados en `Inspección/Calidad` y los lotes vencidos (`EVT-INT-005`).
  4. Si el disponible es menor o igual al punto de reorden, genera propuesta de OC; si hay cobertura completa, genera propuesta de OP ajustada a múltiplos de lote.
- **Flujo alterno / excepción:** Referencia inexistente o cantidad nula/negativa $\rightarrow$ bloqueo inmediato (`EVT-INT-001`, `EVT-INT-002`).
- **Postcondición:** Propuestas de OC/OP registradas sin incluir stock en cuarentena.

### `CU-02` — Emisión de Orden de Compra y Gestión de Devoluciones
- **Actor principal:** Comprador. **Secundarios:** Proveedor, Inspector de Calidad.
- **Precondiciones:** Propuesta MRP aprobada y proveedor activo en catálogo.
- **Flujo principal:**
  1. El Comprador crea la OC (`Emitida`) con proveedor, Incoterm, líneas de detalle, precio unitario ($\ge 0$) y fecha de entrega prometida ($\ge$ fecha de emisión).
  2. Al enviarse al proveedor, la OC avanza a `En Aduana/Tránsito`.
  3. Si Calidad rechaza unidades en recepción, el Comprador emite folio de devolución o nota de crédito por la cantidad rechazada.
- **Flujo alterno / excepción:** Fecha prometida anterior a emisión (`EVT-INT-004`) o transición fuera del `Enum` oficial (`EVT-INT-003`) $\rightarrow$ rechazo de la operación.
- **Postcondición:** OC emitida y trazable, o devolución/nota de crédito documentada.

### `CU-03` — Recepción en Cuarentena, Tolerancia ±5% e Inspección de Calidad
- **Actor principal:** Almacenista / WMS e Inspector de Calidad / QMS. **Secundarios:** Gerencia/Finanzas, Agente IA.
- **Precondiciones:** OC en estado `Emitida` o `En Aduana/Tránsito` y entrega física con lote de proveedor, fecha de fabricación y fecha de caducidad.
- **Flujo principal:**
  1. El Almacenista captura cantidad recibida y metadatos del lote; el ERP valida `fecha_caducidad > fecha_fabricacion` (`EVT-INT-004`) y tolerancia $\pm 5\%$ contra cantidad solicitada (`EVT-INT-005`).
  2. Los artículos ingresan al almacén lógico `Inspección/Calidad` (estado OC: `Inspección de Calidad`), quedando aislados del MRP.
  3. El Inspector de Calidad registra `cantidad_aceptada` y `cantidad_rechazada`.
  4. Solo las unidades aprobadas se trasladan a stock disponible; si el 100% se aprueba, la OC cierra como `Cerrada Conforme` (solo lectura, `EVT-INT-009`).
- **Flujo alterno / excepción:**
  - Variación $> \pm 5\%$ $\rightarrow$ el Agente IA retiene la recepción y solicita firma de Gerencia/Finanzas (`EVT-INT-005`).
  - Lote vencido o fecha inconsistente $\rightarrow$ `ExpiredBatchException`, retención en cuarentena (`EVT-INT-004`).
  - Rechazo parcial/total $\rightarrow$ generación de devolución/nota de crédito y estado `Devuelta` o `Cerrada con Discrepancia`.
- **Postcondición:** Inventario disponible incrementado únicamente con lotes aprobados.

### `CU-04` — Reserva de Componentes por FEFO y Liberación de OP
- **Actor principal:** Planeador MRP / Almacenista WMS.
- **Precondiciones:** OP creada en estado `Liberada` o `En Preparación` con BOM vigente.
- **Flujo principal:**
  1. El sistema ordena los lotes aprobados de cada componente (`CPU001`..`GPU001`) por `fecha_caducidad ASC` (**FEFO**).
  2. Verifica que el lote candidato esté vigente y cubra el horizonte de manufactura y distribución.
  3. Reserva atómicamente el stock (`stock_reservado += cantidad`) validando que el saldo disponible nunca sea negativo (`EVT-INT-006`).
- **Flujo alterno / excepción:**
  - Lote vencido $\rightarrow$ `ExpiredBatchException` (`EVT-INT-004`), el lote se bloquea y se evalúa el siguiente lote vigente.
  - Stock insuficiente $\rightarrow$ se frena la liberación de la OP y se dispara alerta de faltante/OC (`EVT-INT-006`).
- **Postcondición:** Lotes FEFO reservados y vinculados a la OP.

### `CU-05` — Manejo de Paro de Línea por Insumo Degradado y Sustitución de Lote
- **Actor principal:** Supervisor de Producción / MES. **Secundarios:** Almacenista WMS, Agente IA.
- **Precondiciones:** OP en ejecución (`En Preparación` / en línea) con lotes asignados.
- **Flujo principal:**
  1. Se detecta daño físico o degradación de un lote asignado durante el ensamble.
  2. El ERP cambia la OP a `Paro de Línea` y bloquea su avance a `Cerrada`.
  3. El Agente IA notifica al Supervisor y propone una requisición automática del siguiente lote vigente por criterio **FEFO** sin reiniciar la OP desde cero.
  4. El Supervisor aprueba la sustitución, se registra la merma del lote dañado y Almacén despacha el lote sustituto.
- **Flujo alterno / excepción:** No existe lote sustituto en almacén $\rightarrow$ la OP permanece en `Paro de Línea` y se genera solicitud urgente de OC.
- **Postcondición:** Ensamble reanudado con trazabilidad del lote dañado y del lote sustituto.

### `CU-06` — Cierre de OP con Balance de Masa, Genealogía e Inmutabilidad
- **Actor principal:** Supervisor de Producción / MES. **Secundarios:** Gerencia/Finanzas, Agente IA.
- **Precondiciones:** Ensamble terminado con reporte de `cantidad_real_producida`, `scrap_real` y lotes consumidos.
- **Flujo principal:**
  1. El ERP valida el balance de masa: $\text{PT Producido} + \text{Scrap Real} = \text{Insumos Consumidos}$ (`EVT-INT-007`).
  2. Calcula el porcentaje de desvío respecto a la merma nominal.
  3. Verifica que cada lote de `PC001` tenga registrados los `id_lote_mp` de los 6 componentes base en `op_lotes_consumidos` (`EVT-INT-008`).
  4. Confirma entrada de producto terminado, marca la OP como `Cerrada` y bloquea los lotes asociados en modo solo lectura (`EVT-INT-009`).
- **Flujo alterno / excepción:**
  - Desvío $> \pm 3\%$ $\rightarrow$ la OP pasa a `Finalizada con Desvío` y el cierre se bloquea hasta registrar justificación del Supervisor (`EVT-INT-007`).
  - Falta un `id_lote_mp` $\rightarrow$ bloqueo de alta de producto terminado (`EVT-INT-008`).
  - Intento de editar una OP ya `Cerrada` $\rightarrow$ denegado (`EVT-INT-009`), redirigiendo a ajuste contable autorizado por Finanzas.
- **Postcondición:** OP cerrada, balance cuadrado y genealogía inmutable.

### `CU-07` — Ejecución de Retiro de Mercado (*Recall* Inverso)
- **Actor principal:** Inspector de Calidad / QMS. **Secundarios:** Supervisor MES, Gerencia, Agente IA.
- **Precondiciones:** Alerta de defecto de calidad reportada sobre un lote de proveedor (`id_lote_mp`).
- **Flujo principal:**
  1. Calidad o el Agente IA ingresa el `id_lote_mp` afectado.
  2. El ERP ejecuta la consulta de genealogía inversa sobre `op_lotes_consumidos`, `ordenes_produccion` y `sales_orders`.
  3. El sistema devuelve en menos de 1 minuto todos los folios de OP, lotes/series de `PC001` terminados, inventario remanente del lote y pedidos/clientes impactados.
  4. Almacén bloquea el stock remanente del lote defectuoso para impedir nuevos despachos.
- **Postcondición:** Alcance total del *Recall* identificado y stock remanente aislado.

---

[Volver a la Entrega Final](../entrega_final_182712.md)
