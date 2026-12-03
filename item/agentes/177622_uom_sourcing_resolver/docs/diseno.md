# Diseño técnico: Agente 5, UoM & Sourcing Parameter Resolver

**Alumno:** Francisco Javier Cruz Juárez · **Matrícula:** 177622
**Área:** Item Master Data (Maestro de Artículos), TechAssembly S.A.

---

## 1. Problema

En el maestro de artículos, un mismo componente se compra, se almacena y se vende en unidades distintas (tarimas, cajas, piezas, gramos, onzas, bobinas, metros). Hoy esto provoca varios problemas:

* Las conversiones se capturan a mano o con factores redondeados heredados (ej. `1 g = 0.035274 oz`). Eso acumula error en recepciones y cotizaciones.
* Nada impide convertir entre dimensiones incompatibles (piezas → kilogramos) sin una equivalencia autorizada.
* La elección del proveedor ignora parámetros logísticos (Lead Time, MOQ, múltiplo de compra) y el estatus del socio de negocio. Así se generan órdenes a proveedores bloqueados o con sobrecompras grandes.

## 2. Descripción PEAS del agente

| Elemento | Descripción |
|---|---|
| **P**erformance | Conversiones exactas (0 error de redondeo cuando existe una ruta exacta), 0 conversiones entre dimensiones no autorizadas, 0 órdenes a proveedores bloqueados, mínima sobrecompra y mínimo tiempo de reposición. |
| **E**nvironment | Knowledge Graph en Neo4j: unidades, equivalencias, artículos, proveedores, `Item_Vendor_Params` y solicitudes de conversión. |
| **A**ctuators | Alertas, bloqueos, recomendaciones de compra, aprobaciones automáticas, escalamientos y escritura de nodos `:AgentDecision` y `:PurchaseRecommendation` en el grafo. |
| **S**ensors | Consultas Cypher al grafo (o archivo semilla JSON en modo local). |

Tipo de agente: **basado en objetivos y en conocimiento**. Combina reglas de un sistema experto (R1–R4, C1–C4) con búsqueda (BFS, A*, Greedy+MRV).

## 3. Arquitectura

```mermaid
flowchart LR
    subgraph KG[Knowledge Graph - Neo4j]
        U[(:Unit)] -- CONVERTS_TO --> U
        I[(:Item)] -- INVENTORY_UOM --> U
        I -- SUPPLIED_BY --> V[(:Vendor)]
        R[(:ConversionRequest)] -- FOR_ITEM --> I
    end
    KG -- Cypher --> P[Percepción<br/>Neo4jRepository]
    P --> A1[Sub-agente 1<br/>Conversor UoM<br/>BFS / A*]
    P --> A2[Sub-agente 2<br/>Selector Proveedor y MOQ<br/>MRV + Greedy]
    A1 -- conversiones inventario<->compra --> A2
    A1 --> ACT[Acciones]
    A2 --> ACT
    ACT -- AgentDecision / PurchaseRecommendation --> KG
    ACT --> REP[Reportes JSON / Markdown<br/>GitHub Actions Summary]
```

### Ciclo del agente

```mermaid
sequenceDiagram
    participant GA as GitHub Actions (cron / push)
    participant AG as Agente 5
    participant N as Neo4j
    GA->>N: Levanta servicio y carga seed (MERGE)
    GA->>AG: python -m uom_sourcing run --source neo4j --write-back
    AG->>N: Lee Unit, CONVERTS_TO, Item, Vendor, SUPPLIED_BY
    AG->>AG: Valida equivalencias (R1, R2)
    AG->>AG: Resuelve solicitudes de conversión (A*)
    AG->>AG: Asigna proveedores (MRV + Greedy, C1..C4)
    AG->>N: CREATE (:AgentDecision), (:PurchaseRecommendation)
    AG-->>GA: reporte_neo4j.md / .json (artefacto + summary)
```

## 4. Sub-agente 1: Conversor de grupos UoM

### Modelo

Grafo dirigido `G = (Unidades, Equivalencias)`. Cada equivalencia `1 A = f B` genera dos aristas, `A→B (f)` y `B→A (1/f)`. Cada arista tiene:

* `scope`: `GLOBAL` (kg↔g) o un `ItemCode` (1 caja de RAM = 25 pzas; 1 caja de CPU = 10 pzas).
* `exact`: si el factor es exacto o es un redondeo heredado.
* `authorized`: requerido para equivalencias entre dimensiones.

Al buscar una ruta para un artículo solo se usan aristas `GLOBAL` o con `scope = ItemCode`.

### Algoritmos

| Algoritmo | Costo | Uso |
|---|---|---|
| **BFS** | Número de saltos | Ruta con menos conversiones intermedias. |
| **A\*** | `g(n)` = Σ (1 + 5 si el factor es aproximado); `h(n)` = 0 si es la meta, 1 si no | Ruta de menor error de redondeo. Es la ruta por defecto. |

`h(n)` es **admisible y consistente**: toda arista cuesta ≥ 1 y desde un nodo que no es la meta falta al menos un salto. Por eso A* garantiza la ruta óptima.

**Ejemplo real (REQ-02):** convertir 500 g a onzas.

| Algoritmo | Ruta | Exacta | Resultado |
|---|---|---|---|
| BFS | G → OZ | No (factor 0.035274) | 17.637 oz |
| A* | G → KG → LB → OZ | Sí | 17.636981 oz |

### Reglas del sistema experto

* **R1.** Una equivalencia `GLOBAL` solo puede unir unidades de la misma dimensión.
* **R2.** Una equivalencia entre dimensiones (ej. jeringa → gramos) debe ser propia del artículo y estar autorizada. Si no, se rechaza al construir el grafo.
* **R3.** Sin ruta + dimensiones distintas → `BLOQUEO: DIMENSION_INCOMPATIBLE`. Sin ruta + misma dimensión → `BLOQUEO: SIN_EQUIVALENCIA`.
* **R4.** La aritmética es exacta (`fractions.Fraction`) y solo se redondea al mostrar. Si el destino es una unidad de conteo y el resultado no es entero, se emite la alerta `CANTIDAD_NO_ENTERA`.

## 5. Sub-agente 2: Selector de proveedor preferente y MOQ

### Formulación como CSP

* **Variables:** artículos con `onHand ≤ reorderPoint`. Cantidad requerida = `maxStock − onHand`.
* **Dominio:** proveedores vinculados al artículo (`Item_Vendor_Params`).
* **Restricciones (poda):**
  * **C1:** proveedor `Activo`.
  * **C2:** `leadTimeDays ≤ maxLeadTimeDays` del artículo.
  * **C3:** existe conversión válida entre la unidad de inventario y la de compra.
  * **C4:** el proveedor tiene capacidad de órdenes en la corrida (`capacityOrders`).

### Búsqueda

1. **MRV dinámico.** En cada paso se recalculan los dominios (*forward checking* sobre la capacidad) y se atiende el artículo con **menos valores restantes**. Un dominio de 0 genera `ESCALAMIENTO` inmediato.
2. **Greedy Best-First.** Para ese artículo se elige el proveedor con menor:

```
h(v) = LeadTimeDays
     + 10 · (exceso_recibido / requerido)      # sobrecompra por MOQ/múltiplo
     + 3  · [no es preferente]
     + 2  · [conversión aproximada]
```

3. **Ajuste de cantidad.** `q = ceil(requerido_en_unidad_compra)`. Si es menor al MOQ se sube al MOQ y luego se redondea al múltiplo de compra.

### Política de decisión

| Condición | Acción |
|---|---|
| Dominio vacío | `ESCALAMIENTO` (severidad ALTA) con motivos de poda |
| Preferente + conversión exacta + sobrecompra ≤ 20 % | `APROBACION_AUTOMATICA` |
| Otro caso | `RECOMENDACION` (requiere revisión, con razones) |
| Preferente bloqueado | `ALERTA` para actualizar el maestro de compras |
| Sobrecompra > 50 % | `ALERTA` de MOQ/múltiplo |

**Por qué importa el MRV (ejecución real).** V002 solo acepta 2 órdenes. MRV atiende primero al SSD, que solo tiene a V002, y después a la motherboard, que también la toma. En el paso 5, la pasta térmica se queda con dominio 1, así que MRV la adelanta y se asigna a V005. Sin MRV, un orden alfabético habría dado V002 a la pasta y el SSD se habría quedado sin proveedor.

## 6. Propuesta de mejora al esquema de datos

| Objeto | Campos | Implementado como |
|---|---|---|
| Catálogo de unidades | `Dimension` (Masa, Longitud, UnidadConteo) | `(:Unit {dimension})` |
| Equivalencias | `ConversionFactor`, `Exact`, `Scope`, `Authorized` | `[:CONVERTS_TO {...}]` |
| `Item_Vendor_Params` | `PreferredVendor`, `LeadTimeDays`, `MOQ`, `OrderMultiple`, `PurchaseUoM`, `UnitCost` | `[:SUPPLIED_BY {...}]` |
| `Item_Master` | `MaxLeadTimeDays` | `(:Item {maxLeadTimeDays})` |
| `Vendor` | `CapacityOrders` | `(:Vendor {capacityOrders})` |

DDL equivalente para PostgreSQL:

```sql
ALTER TABLE uom ADD COLUMN dimension VARCHAR(20) NOT NULL
  CHECK (dimension IN ('Masa','Longitud','UnidadConteo'));

CREATE TABLE uom_conversion (
  from_uom      VARCHAR(10) REFERENCES uom(code),
  to_uom        VARCHAR(10) REFERENCES uom(code),
  scope         VARCHAR(30) NOT NULL DEFAULT 'GLOBAL',   -- 'GLOBAL' o ItemCode
  factor        NUMERIC(20,10) NOT NULL CHECK (factor > 0),
  exact         BOOLEAN NOT NULL DEFAULT TRUE,
  authorized    BOOLEAN NOT NULL DEFAULT TRUE,
  PRIMARY KEY (from_uom, to_uom, scope)
);

CREATE TABLE item_vendor_params (
  item_code       VARCHAR(30) REFERENCES item_master(item_code),
  vendor_code     VARCHAR(15) REFERENCES vendor(vendor_code),
  preferred       BOOLEAN NOT NULL DEFAULT FALSE,
  lead_time_days  INT NOT NULL CHECK (lead_time_days >= 0),
  purchase_uom    VARCHAR(10) REFERENCES uom(code),
  moq             INT NOT NULL DEFAULT 1 CHECK (moq >= 1),
  order_multiple  INT NOT NULL DEFAULT 1 CHECK (order_multiple >= 1),
  unit_cost       NUMERIC(14,2),
  PRIMARY KEY (item_code, vendor_code)
);
```

## 7. Integración con BPMN

```mermaid
flowchart TD
    A[Evento: recepción / venta / cotización] --> B{¿Unidad origen ≠ destino?}
    B -- No --> Z[Continuar flujo]
    B -- Sí --> C[Agente 5: Conversor UoM]
    C -- BLOQUEO --> X[Rechazar transacción y notificar]
    C -- OK --> Z
    T[Timer diario / GitHub Actions cron] --> D[Agente 5: Selector de proveedor]
    D -- APROBACION_AUTOMATICA --> E[Generar requisición]
    D -- RECOMENDACION --> F[Tarea de revisión para Compras]
    D -- ESCALAMIENTO --> G[Escalar a Gerencia de Compras]
```
