# Diagramas BPMN y de Flujo — Módulo OC y OP (182712)

**Matrícula:** `182712` (Rafael Sánchez Saucedo) · **Issue:** [#229](https://github.com/jesusrevilla/ERP-simulator/issues/229)  
**Contexto:** `TechAssembly S.A.` — Ensamble de `Gaming PC (PC001)` (`CPU001`, `MB001`, `RAM001`, `SSD001`, `PSU001`, `GPU001`).

---

## 1. Proceso Actual (*As-Is*) — Brechas Operativas

```mermaid
flowchart LR
  subgraph PLAN["Planeación / MRP"]
    A1(["Demanda PC001"]) --> A2["Explosión BOM neta (sin merma nominal)"]
    A2 --> A3["Generar OC / OP sin control de lotes"]
  end

  subgraph ALM["Almacén"]
    A3 --> A4["Recibir OC directo a stock disponible (sin cuarentena ni ±5%)"]
    A4 --> A5["Surtir componentes a OP sin orden FEFO ni validar caducidad"]
  end

  subgraph PROD["Producción"]
    A5 --> A6["Ensamblar PC001"]
    A6 --> A7{"¿Componente dañado en línea?"}
    A7 -- "Sí" --> A8["Paro informal sin protocolo de sustitución ni registro de scrap"]
    A7 -- "No" --> A9["Cerrar OP sin balance de masa ni genealogía de lotes"]
    A8 --> A9
  end
```

---

## 2. Proceso Propuesto (*To-Be*) — BPMN Integral por Carriles (ISA-95)

```mermaid
flowchart TD
  subgraph MRP["Planeación / MRP (Nivel 4 - MD01/MD04)"]
    S(["Inicio: Demanda / Forecast PC001"]) --> M1["Explotar BOM con merma técnica: Bruta = Neta / (1 - %Merma)"]
    M1 --> M2["Consultar stock disponible (excluye Inspección/Calidad y vencidos)"]
    M2 --> G1{"¿Stock disponible <= Punto de reorden?"}
  end

  subgraph COMP["Compras / Proveedor (Nivel 4 - ME21N)"]
    G1 -- "Sí" --> C1["Emitir OC con Incoterm y lote esperado"]
    C1 --> C2["Proveedor despacha componentes con lote y fechas"]
  end

  subgraph WMS_QMS["Almacén (WMS) y Calidad (QMS) (Nivel 3 - MIGO/QA32)"]
    C2 --> W1["Validar tolerancia de entrega (±5%) y fechas (caducidad > fabricación)"]
    W1 --> G2{"¿Dentro de ±5% y fechas válidas?"}
    G2 -- "No" --> W2["Retener en cuarentena y alertar (EVT-INT-004 / EVT-INT-005)"]
    W2 --> G3{"¿Gerencia autoriza excepción?"}
    G3 -- "No" --> W3(["Generar devolución / Nota de crédito (OC Devuelta)"])
    G3 -- "Sí" --> W4["Ingresar a almacén lógico Inspección/Calidad"]
    G2 -- "Sí" --> W4
    W4 --> Q1["Inspección de Calidad (QA)"]
    Q1 --> G4{"¿Lote aprobado?"}
    G4 -- "Rechazado" --> W3
    G4 -- "Aprobado" --> W5["Trasladar unidades aprobadas a stock disponible y actualizar OC"]
  end

  subgraph MES["Producción / MES (Nivel 3 - CO01/MB21/CO11N/CO15)"]
    G1 -- "No" --> P1["Ajustar OP a múltiplos de lote y reservar componentes por FEFO"]
    W5 --> P1
    P1 --> G5{"¿Lotes vigentes disponibles?"}
    G5 -- "No (vencido/faltante)" --> P2["Lanzar ExpiredBatchException / alerta faltante (EVT-INT-004/006)"]
    P2 --> C1
    G5 -- "Sí" --> P3["Ejecutar ensamble de PC001 y registrar consumo real de lotes"]
    P3 --> G6{"¿Insumo degradado en línea?"}
    G6 -- "Sí" --> P4["Cambiar OP a Paro de Línea y solicitar sustitución FEFO"]
    P4 --> P1
    G6 -- "No" --> P5["Verificar balance de masa (PT + Scrap = Insumos) y desvío <= ±3%"]
    P5 --> G7{"¿Desvío <= ±3% y genealogía completa?"}
    G7 -- "No" --> P6["Bloquear cierre (EVT-INT-007/008): exigir justificación y lotes"]
    P6 --> P5
    G7 -- "Sí" --> P7["Cerrar OP, vincular genealogía PC001 y bloquear lotes en solo lectura (EVT-INT-009)"]
    P7 --> E(["Fin: PC001 trazable en inventario terminado"])
  end
```

---

## 3. Flujo Detallado: Recepción en Cuarentena, Tolerancia ±5% e Inspección de Calidad

```mermaid
flowchart TD
  R0(["Llegada de OC a muelle"]) --> R1["Validar existencia de OC, proveedor y campos NOT NULL (EVT-INT-001/002)"]
  R1 --> R2["Validar fecha entrega >= emisión y caducidad > fabricación (EVT-INT-004)"]
  R2 --> R3{"¿Fechas consistentes?"}
  R3 -- "No" --> R4(["Rechazar ingreso y retener en cuarentena"])
  R3 -- "Sí" --> R5["Calcular variación = (Recibido - Solicitado) / Solicitado"]
  R5 --> R6{"¿|Variación| <= 5%?"}
  R6 -- "No" --> R7["Bloquear recepción y notificar a Gerencia (EVT-INT-005)"]
  R7 --> R8{"¿Firma gerencial otorgada?"}
  R8 -- "No" --> R9(["Rechazar excedente / Emitir devolución"])
  R8 -- "Sí" --> R10["Ingresar lote a almacén lógico Inspección/Calidad (aislado de MRP)"]
  R6 -- "Sí" --> R10
  R10 --> R11["Inspector QA evalúa lote (Cantidad Aceptada vs. Rechazada)"]
  R11 --> R12{"¿Unidades rechazadas > 0?"}
  R12 -- "Sí" --> R13["Generar folio de devolución / nota de crédito por rechazadas"]
  R13 --> R14["Trasladar solo aceptadas a stock disponible y marcar OC Cerrada con Discrepancia / Devuelta"]
  R12 -- "No" --> R15["Trasladar 100% a stock disponible y marcar OC Cerrada Conforme (solo lectura)"]
  R14 --> R16(["Fin de recepción"])
  R15 --> R16
```

---

## 4. Flujo Detallado: Reserva y Despacho FEFO + Paro de Línea por Lote Degradado

```mermaid
flowchart TD
  F0(["Solicitud de reserva / surtido para OP"]) --> F1["Consultar lotes aprobados en almacén disponible (excluye Inspección/Calidad)"]
  F1 --> F2["Ordenar lotes por fecha_caducidad ASC (FEFO)"]
  F2 --> F3{"¿Lote candidato vigente y vida útil >= tiempo de manufactura?"}
  F3 -- "No" --> F4["Lanzar ExpiredBatchException y bloquear lote (EVT-INT-004)"]
  F4 --> F5{"¿Existe otro lote vigente con stock suficiente?"}
  F5 -- "No" --> F6(["Frenar liberación OP (EVT-INT-006) y detonar OC"])
  F5 -- "Sí" --> F2
  F3 -- "Sí" --> F7["Reservar lote (stock_reservado += cantidad) y liberar OP"]
  F7 --> F8["Consumo en línea de ensamble PC001"]
  F8 --> F9{"¿Se detecta daño o degradación del lote en línea?"}
  F9 -- "No" --> F10(["Continuar hacia cierre y balance de masa"])
  F9 -- "Sí" --> F11["Pasar OP a estado Paro de Línea y bloquear cierre"]
  F11 --> F12["Registrar merma/daño del lote afectado y alertar al Supervisor"]
  F12 --> F13["Agente IA propone requisición de lote sustituto FEFO sin reiniciar OP"]
  F13 --> F1
```

---

## 5. Flujo Detallado: Cierre de OP, Balance de Masa y Trazabilidad Inversa (*Recall*)

```mermaid
flowchart TD
  C0(["Fin de ensamble de OP"]) --> C1["Capturar PT Producido, Scrap Real e Insumos Consumidos por lote"]
  C1 --> C2["Validar balance: PT Producido + Scrap Real = Insumos Consumidos"]
  C2 --> C3{"¿Balance cuadra y |Desvío Scrap| <= 3%?"}
  C3 -- "No" --> C4["Bloquear cierre (EVT-INT-007) y marcar estado Finalizada con Desvío"]
  C4 --> C5{"¿Supervisor registra justificación auditada?"}
  C5 -- "No" --> C4
  C5 -- "Sí" --> C6["Validar genealogía de los 6 componentes (CPU001..GPU001)"]
  C3 -- "Sí" --> C6
  C6 --> C7{"¿Todos los componentes tienen id_lote_mp?"}
  C7 -- "No" --> C8["Impedir alta de PT (EVT-INT-008) hasta completar trazabilidad"]
  C8 --> C6
  C7 -- "Sí" --> C9["Registrar relación matricial en op_lotes_consumidos y generar lote PC001"]
  C9 --> C10["Cambiar OP a Cerrada y activar inmutabilidad de solo lectura (EVT-INT-009)"]
  C10 --> C11(["OP cerrada y auditable"])

  subgraph RECALL["Flujo de Retiro de Mercado (Recall Inverso)"]
    Q0(["Alerta de defecto en lote de proveedor (id_lote_mp)"]) --> Q1["Consultar op_lotes_consumidos por id_lote_mp"]
    Q1 --> Q2["Identificar folios de OP, lotes PC001 resultantes y pedidos/clientes afectados"]
    Q2 --> Q3["Bloquear remanente del lote en almacén y emitir reporte de Recall (< 1 min)"]
  end
```

---

[Volver a la Entrega Final](../entrega_final_182712.md)
