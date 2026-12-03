# Entregable 2: Diagramas de Flujo Lógicos

- **Matrícula:** 182934
- **Issue:** #237
- **Alcance:** Algoritmo de validación preventiva en grafos (DFS) y flujo lógico del Agente Inteligente.

---

## 1. Diagrama de Flujo — Algoritmo de Validación Preventiva de Ciclos (DFS en DAG)

La estructura de BOM se modela como un grafo dirigido `G = (V, E)`, donde cada vértice `v ∈ V` representa un artículo y cada arista dirigida `(u → v) ∈ E` indica que el artículo padre `u` requiere al componente hijo `v`.

Para garantizar la ausencia de referencias circulares **directas** (`A → A`, `A → B → A`) e **indirectas/multinivel** (`A → B → C → A`), el ERP valida en memoria que agregar o actualizar la arista `(P → H)` conserve la propiedad de **Grafo Acíclico Dirigido (DAG)** mediante búsqueda en profundidad (**DFS** con rastreo de ruta activa).

```mermaid
flowchart TD
    START(["Inicio: Solicitud de insertar/modificar relación (Padre P → Hijo H)"])
    VAL_EXIST{"¿Existen P y H activos en el Maestro de Artículos?"}
    ERR_ITEM["Rechazar: Artículo inexistente o inactivo"]
    CHK_SELF{"¿P == H? (Referencia circular directa)"}
    TRACE_SELF["Construir ruta de ciclo: [P, P]"]
    LOAD["Cargar grafo de BOM actual y simular arista temporal (P → H)"]
    INIT["Inicializar estructuras: VISITADOS = ∅, EN_RUTA = []"]
    PUSH["Invocar DFS(nodo_actual = P): marcar visitado y agregar a EN_RUTA"]
    NEXT_V{"¿Tiene nodo_actual componentes hijos sin evaluar?"}
    GET_V["Tomar siguiente componente hijo v"]
    IN_PATH{"¿v pertenece a EN_RUTA?"}
    BUILD_CYCLE["Extraer sublista desde índice de v en EN_RUTA + [v] (ej. A → B → C → A)"]
    ROLLBACK["Ejecutar ROLLBACK de transacción en ERP"]
    ALERT["Emitir error ERR_BOM_CIRCULAR_REF con ruta exacta y log de auditoría"]
    DISPATCH_AI["Disparar evento hacia el Agente Inteligente"]
    IS_VIS{"¿v ya fue marcado en VISITADOS?"}
    REC_DFS["Descender recursivamente: DFS(v)"]
    POP_NODE["Retirar nodo_actual de EN_RUTA (backtracking)"]
    MORE_STACK{"¿Quedan nodos pendientes en la pila DFS?"}
    COMMIT["Grafo confirmado como DAG: Permitir COMMIT / nueva versión BOM"]
    END_OK(["Fin: BOM validado y guardado"])
    END_BLK(["Fin: Guardado bloqueado preventivamente"])

    START --> VAL_EXIST
    VAL_EXIST -->|"No"| ERR_ITEM --> END_BLK
    VAL_EXIST -->|"Sí"| CHK_SELF
    CHK_SELF -->|"Sí"| TRACE_SELF --> ROLLBACK
    CHK_SELF -->|"No"| LOAD --> INIT --> PUSH --> NEXT_V
    NEXT_V -->|"Sí"| GET_V --> IN_PATH
    IN_PATH -->|"Sí (Back-edge detectado)"| BUILD_CYCLE --> ROLLBACK --> ALERT --> DISPATCH_AI --> END_BLK
    IN_PATH -->|"No"| IS_VIS
    IS_VIS -->|"No"| REC_DFS --> NEXT_V
    IS_VIS -->|"Sí"| NEXT_V
    NEXT_V -->|"No"| POP_NODE --> MORE_STACK
    MORE_STACK -->|"Sí"| NEXT_V
    MORE_STACK -->|"No (Exploración completa sin ciclos)"| COMMIT --> END_OK
```

### Complejidad Computacional
- **Tiempo:** `O(V + E)` sobre el subgrafo alcanzable desde el nodo afectado, permitiendo respuestas en milisegundos durante la captura interactiva en el ERP.
- **Espacio:** `O(V)` para la pila de recursión y el conjunto de nodos visitados.

---

## 2. Diagrama de Flujo — Agente Inteligente (Diagnóstico, Sugerencia, Auditoría y Coordinación)

El Agente Inteligente opera bajo dos disparadores:
1. **Reactivo-inmediato (en tiempo real):** Al recibir un bloqueo preventivo `ERR_BOM_CIRCULAR_REF` desde el ERP.
2. **Proactivo (programado):** Antes de la corrida nocturna del MRP o tras cargas masivas de datos maestros.

```mermaid
flowchart TD
    TRIG(["Inicio: Disparador del Agente Inteligente"])
    MODE{"¿Tipo de disparador?"}

    %% Rama 1: Bloqueo en tiempo real
    R_IN["Recibir payload de bloqueo: ruta del ciclo, usuario y relación intentada"]
    R_CTX["Consultar historial de versiones BOM, catálogo de artículos y ECOs previas"]
    R_CLASS{"Clasificar causa raíz probable"}
    C1["Tipo 1: Error de captura / código duplicado similar"]
    C2["Tipo 2: Producto terminado usado como insumo (Retrabajo)"]
    C3["Tipo 3: Sustitución conflictiva entre versiones o niveles"]
    R_EXPLAIN["Generar explicación clara en lenguaje natural del nodo y nivel que cerró el ciclo"]
    R_SUGGEST["Proponer acción concreta: código alternativo, ajuste jerárquico o Orden de Retrabajo"]
    R_USER{"¿Ingeniería acepta corrección vía ECO?"}
    R_IMPACT["Calcular resumen de impacto en costos (cost roll-up) y materiales (MRP)"]
    R_NOTIFY["Notificar a Ingeniería, Planeación y Finanzas para acelerar aprobación ECO"]

    %% Rama 2: Auditoría proactiva
    P_SCAN["Escanear catálogo completo de BOMs heredados y cargas masivas pendientes"]
    P_CHK{"¿Se detectaron ciclos latentes, obsoletos o inconsistencias?"}
    P_REPORT["Generar reporte priorizado de hallazgos y propuestas de remediación"]
    P_ALERT["Enviar alerta preventiva a Ingeniería y TI antes del MRP nocturno"]
    P_OK["Registrar certificación de integridad 100% pre-MRP"]

    END_AI(["Fin: Gestión completada y registrada en bitácora"])

    TRIG --> MODE
    MODE -->|"Bloqueo DFS en tiempo real"| R_IN --> R_CTX --> R_CLASS
    R_CLASS -->|"Similitud de SKU / copia"| C1 --> R_EXPLAIN
    R_CLASS -->|"Hijo = Producto Terminado"| C2 --> R_EXPLAIN
    R_CLASS -->|"Conflicto de versión"| C3 --> R_EXPLAIN
    R_EXPLAIN --> R_SUGGEST --> R_USER
    R_USER -->|"Sí"| R_IMPACT --> R_NOTIFY --> END_AI
    R_USER -->|"No (Corrección manual / Retrabajo)"| END_AI

    MODE -->|"Auditoría Proactiva Pre-MRP"| P_SCAN --> P_CHK
    P_CHK -->|"Sí"| P_REPORT --> P_ALERT --> END_AI
    P_CHK -->|"No"| P_OK --> END_AI
```
