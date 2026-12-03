# Reglas de Negocio, Estados Oficiales y Eventos ISA-95 (182712)

**Matrícula:** `182712` (Rafael Sánchez Saucedo) · **Issue:** [#229](https://github.com/jesusrevilla/ERP-simulator/issues/229)  
**Catálogo JSON base:** [`../eventos_isa95/eventos_182712_rafael_sanchez_saucedo.json`](../eventos_isa95/eventos_182712_rafael_sanchez_saucedo.json)

---

## 1. Reglas Operativas y de Negocio

| ID | Regla | Especificación Determinista | Evento ISA-95 |
| :--- | :--- | :--- | :---: |
| **RN-01** | Explosión BOM con merma técnica | Calcular materia prima bruta incorporando el porcentaje de scrap nominal: $\text{Cantidad Bruta} = \frac{\text{Cantidad Neta}}{1 - \%\text{Merma Nominal}}$ (aplicando redondeo superior al múltiplo operativo configurado). | `EVT-INT-001` |
| **RN-02** | Aislamiento de cuarentena en recepción | Toda recepción de OC ingresa obligatoriamente al almacén lógico `Inspección/Calidad`. Las existencias en cuarentena se excluyen del cálculo de stock disponible del MRP hasta ser aprobadas por QA. | `EVT-INT-005` |
| **RN-03** | Tolerancia de entrega ($\pm 5\%$) | Las recepciones físicas pueden variar como máximo $\pm 5\%$ contra la cantidad solicitada en la OC. Variaciones superiores bloquean la recepción y requieren firma gerencial o devolución. | `EVT-INT-005` |
| **RN-04** | Rechazo de calidad y devolución | Solo las unidades marcadas como aceptadas por QA incrementan el inventario disponible; las unidades rechazadas generan folio de devolución o nota de crédito y marcan la OC como `Devuelta` o `Cerrada con Discrepancia`. | `EVT-INT-003`, `EVT-INT-005` |
| **RN-05** | Priorización por caducidad (**FEFO**) | Al reservar insumos para una OP, el sistema selecciona automáticamente los lotes aprobados cuya `fecha_caducidad` sea más próxima, descartando lotes cuya vida útil restante sea menor al tiempo de manufactura y distribución. | `EVT-INT-004` |
| **RN-06** | Bloqueo de lotes vencidos y fechas consistentes | La fecha de entrega prometida en OC debe ser $\ge$ fecha de emisión, y la `fecha_caducidad` de todo lote debe ser estrictamente posterior a su `fecha_fabricacion` / recepción. Intentar reservar un lote vencido lanza `ExpiredBatchException`. | `EVT-INT-004` |
| **RN-07** | Prevención estricta de stock negativo | Ninguna reserva o consumo de OP puede dejar `stock_fisico < 0` ni `stock_reservado > stock_fisico`. Ante insuficiencia se bloquea la OP y se dispara solicitud de OC. | `EVT-INT-006` |
| **RN-08** | Paro de línea y sustitución controlada | Si un lote asignado a una OP activa se daña o degrada en planta, la OP pasa a `Paro de Línea`, se impide su cierre y se autoriza requisición de un lote sustituto FEFO sin reiniciar la orden. | `EVT-INT-003`, `EVT-INT-004` |
| **RN-09** | Balance de masa y desvío de scrap ($\pm 3\%$) | Al cierre de OP debe cumplirse $\text{PT Producido} + \text{Scrap Real} = \text{Insumos Consumidos}$. Si el desvío frente a la merma nominal supera $\pm 3\%$, la OP pasa a `Finalizada con Desvío` y no puede cerrarse sin justificación del supervisor. | `EVT-INT-007` |
| **RN-10** | Trazabilidad bidireccional (*Recall*) | Todo lote de producto terminado `PC001` debe registrar en `op_lotes_consumidos` los IDs de lote exactos de sus 6 componentes base (`CPU001`, `MB001`, `RAM001`, `SSD001`, `PSU001`, `GPU001`). Si falta un `id_lote_mp`, se bloquea el alta de PT. | `EVT-INT-008` |
| **RN-11** | Inmutabilidad de documentos y lotes cerrados | Los registros de lotes y líneas asociados a una OC `Cerrada Conforme` o una OP `Cerrada` pasan a modo solo lectura; cualquier corrección posterior exige un movimiento de ajuste contable auditado. | `EVT-INT-009` |

---

## 2. Catálogo Oficial de Estados (`Enum`)

- **Órdenes de Compra (OC):** `Emitida` $\rightarrow$ `En Aduana/Tránsito` $\rightarrow$ `Inspección de Calidad` $\rightarrow$ `Cerrada Conforme` | `Cerrada con Discrepancia` | `Devuelta`.
- **Órdenes de Producción (OP):** `Liberada` $\rightarrow$ `En Preparación` $\rightarrow$ (`Paro de Línea` $\leftrightarrow$ `En Preparación`) $\rightarrow$ `Finalizada con Desvío` $\rightarrow$ `Cerrada`.
- **Lotes de Inventario:** `En Cuarentena` | `Disponible` | `Reservado` | `Agotado` | `Bloqueado/Vencido` | `Cerrado`.

---

## 3. Secuencia ISA-95 y Mapa de Eventos de Integridad (`EVT-INT-001`..`009`)

| Paso | Nivel ISA-95 | Equivalencia SAP | Actividad Operativa | Eventos Asociados |
| :---: | :--- | :---: | :--- | :--- |
| 1 | Nivel 4 — ERP / MRP | `MD01 / MD04` | Explosión de Materiales (BOM) y Cálculo de Merma | `EVT-INT-001`, `EVT-INT-002` |
| 2 | Nivel 4 — Compras (MM) | `ME21N` | Verificación de Punto de Reorden y Emisión de OC | `EVT-INT-002`, `EVT-INT-003` |
| 3 | Nivel 3 — WMS / QMS | `MIGO / QA32` | Recepción en Cuarentena ($\pm 5\%$) e Inspección QA | `EVT-INT-004`, `EVT-INT-005` |
| 4 | Nivel 3/4 — PP / WMS | `CO01 / MB21` | Ajuste de Lote y Reserva de Componentes por FEFO | `EVT-INT-004`, `EVT-INT-006` |
| 5 | Nivel 3 — MES | `CO11N / CO15` | Ensamble `PC001`, Balance de Masa, Genealogía y Cierre | `EVT-INT-007`, `EVT-INT-008`, `EVT-INT-009` |

### Resumen del Catálogo de Eventos (`eventos_182712_rafael_sanchez_saucedo.json`)

| ID Evento | Tópico ISA-95 (`empresa/linea/maquina`) | Severidad | Acción del Agente IA |
| :--- | :--- | :---: | :--- |
| `EVT-INT-001` | `TechAssembly/Linea_Logistica_MRP/Servidor_ERP_Validador` | CRÍTICA | Bloquear inserción con campos nulos o cantidades no positivas. |
| `EVT-INT-002` | `TechAssembly/Linea_Logistica_MRP/Servidor_ERP_Catalogos` | CRÍTICA | Abortar orden huérfana y reportar ID inexistente en catálogos. |
| `EVT-INT-003` | `TechAssembly/Linea_Logistica_MRP/Controlador_Estados_Orden` | ALTA | Rechazar transición fuera del `Enum` oficial o secuencia inválida. |
| `EVT-INT-004` | `TechAssembly/Linea_Recepcion_Almacen/Bascula_Inspeccion_QA` | ALTA | Lanzar `ExpiredBatchException` / error de fecha y retener en cuarentena. |
| `EVT-INT-005` | `TechAssembly/Linea_Recepcion_Almacen/Terminal_Recepcion_MIGO` | MEDIA | Excluir cuarentena del MRP y exigir firma gerencial si variación $> \pm 5\%$. |
| `EVT-INT-006` | `TechAssembly/Linea_Ensamble_PC_Gamer/Dispensador_Componentes_SMD` | CRÍTICA | Frenar OP ante riesgo de stock negativo y disparar alerta/OC. |
| `EVT-INT-007` | `TechAssembly/Linea_Ensamble_PC_Gamer/Estacion_Control_Masa` | ALTA | Bloquear cierre de OP si balance no cuadra o desvío $> \pm 3\%$ sin justificación. |
| `EVT-INT-008` | `TechAssembly/Linea_Ensamble_PC_Gamer/Escaner_Trazabilidad_Final` | CRÍTICA | Impedir alta de `PC001` sin los 6 `id_lote_mp` y habilitar *Recall* inverso. |
| `EVT-INT-009` | `TechAssembly/Linea_Logistica_MRP/Motor_Cierre_Contable` | CRÍTICA | Denegar `UPDATE/DELETE` en órdenes/lotes cerrados y redirigir a ajuste auditado. |

---

[Volver a la Entrega Final](../entrega_final_182712.md)
