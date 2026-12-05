# Diagramas del proceso MRP / OC / OP

**Issue:** #230 · **Matrícula:** 181591  
Los diagramas se expresan en Mermaid para que GitHub los renderice directamente dentro de este archivo Markdown. Son modelos propuestos; deben verificarse contra la implementación efectiva.

## 1. Proceso integral por áreas (BPMN simplificado por carriles)

```mermaid
flowchart LR
  subgraph PLAN[Planeación / MRP]
    A([Inicio]) --> B[Recibir demanda y horizonte]
    B --> C[Adquirir candado de corrida]
    C --> D{¿Candado disponible?}
    D -- No --> E[Rechazar o encolar corrida]
    D -- Sí --> F[Expandir BOM y validar ciclos]
    F --> G{¿BOM válida?}
    G -- No --> H[Registrar error y liberar candado]
    G -- Sí --> I[Calcular requerimiento neto]
    I --> J[Calcular fechas con calendario hábil]
    J --> K{Tipo de abastecimiento}
  end
  subgraph COMP[Compras]
    K -- Compra --> L[Validar proveedor homologado]
    L --> M[Aplicar MOQ y MPQ]
    M --> N[Crear propuesta de OC]
    N --> O[Revisión y aprobación humana]
    O --> P[Enviar OC al proveedor]
  end
  subgraph ALM[Almacén]
    P --> Q[Registrar recepción]
    Q --> R[Validar cantidad pendiente]
    R --> S[Actualizar inventario y Kardex]
  end
  subgraph PROD[Producción]
    K -- Fabricación --> T[Crear OP con snapshot BOM y ruta]
    T --> U[Reservar material con bloqueo de filas]
    U --> V{¿Stock suficiente?}
    V -- No --> W[Retener OP y reportar faltante]
    V -- Sí --> X[Ejecutar operaciones en secuencia]
    X --> Y[Aplicar Backflush]
    Y --> Z[Cierre ACID: inventario + Kardex + auditoría]
  end
  S --> AA([Fin])
  Z --> AA
  E --> AA
  H --> AA
  W --> AA
```

## 2. Flujo de cálculo MRP

```mermaid
flowchart TD
  A([Iniciar corrida]) --> B[Validar idempotency key]
  B --> C[Obtener candado por planta/plan]
  C --> D[Leer demanda, BOM e inventario]
  D --> E[Detectar ciclos BOM]
  E --> F{¿Hay ciclo?}
  F -- Sí --> G[Detener y reportar ruta del ciclo]
  F -- No --> H[Expandir demanda bruta]
  H --> I[Consultar reservas y entradas confirmadas]
  I --> J[Calcular requerimiento neto]
  J --> K[Calcular fechas con días hábiles]
  K --> L{¿Comprar o fabricar?}
  L -- Comprar --> M[Validar proveedor y MOQ/MPQ]
  L -- Fabricar --> N[Proponer OP y snapshot]
  M --> O[Guardar propuestas sin duplicidad]
  N --> O
  O --> P[Registrar resultado y liberar candado]
  G --> P
```

## 3. Flujo de orden de compra y recepción

```mermaid
flowchart TD
  A([Necesidad neta > 0]) --> B[Buscar proveedores por material/planta]
  B --> C{¿Activo y homologado?}
  C -- No --> D[Descartar proveedor y buscar alternativa]
  D --> B
  C -- Sí --> E[Leer MOQ, MPQ y Lead Time]
  E --> F[Calcular cantidad = ceil(max(neto, MOQ) / MPQ) * MPQ]
  F --> G[Calcular fecha prometida hábil]
  G --> H[Crear propuesta OC]
  H --> I{¿Aprobada?}
  I -- No --> J[Dejar pendiente / rechazar]
  I -- Sí --> K[Enviar OC y fijar horizonte]
  K --> L[Registrar recepción parcial/total]
  L --> M{¿Cantidad recibida <= saldo pendiente?}
  M -- No --> N[Rechazar o escalar tolerancia autorizada]
  M -- Sí --> O[Actualizar inventario + Kardex + auditoría]
  O --> P([Fin])
```

## 4. Flujo de orden de producción

```mermaid
flowchart TD
  A([Propuesta de fabricación aprobada]) --> B[Crear OP]
  B --> C[Congelar snapshot de BOM y ruta]
  C --> D[Iniciar transacción]
  D --> E[Bloquear filas de inventario en orden estable]
  E --> F{¿Disponible suficiente?}
  F -- No --> G[ROLLBACK / retener OP]
  F -- Sí --> H[Crear reservas]
  H --> I[Ejecutar primera operación]
  I --> J{¿Predecesora completada?}
  J -- No --> K[Impedir inicio de operación]
  J -- Sí --> L[Confirmar producción y consumo]
  L --> M[Backflush según snapshot y merma autorizada]
  M --> N{¿Validaciones correctas?}
  N -- No --> G
  N -- Sí --> O[Actualizar inventario y Kardex]
  O --> P[Actualizar OP y audit_log]
  P --> Q[COMMIT]
  Q --> R([OP cerrada])
```

## 5. Casos de uso (actores y capacidades)

```mermaid
flowchart LR
  P[Planeador MRP] --> U1((Ejecutar MRP))
  P --> U2((Consultar propuestas))
  C[Comprador / Gerente] --> U2
  C --> U3((Aprobar y enviar OC))
  S[Proveedor homologado] --> U4((Confirmar entrega))
  A[Almacenista] --> U5((Registrar recepción))
  O[Operador / Supervisor] --> U6((Ejecutar ruta y Backflush))
  O --> U7((Cerrar OP))
  AU[Auditor / Administrador] --> U8((Consultar trazabilidad))
  IA[Agente IA] --> U9((Emitir recomendaciones))
  U9 -. requiere aprobación humana .-> C
  U9 -. recomienda prioridad .-> P
```

## 6. Secuencia de reserva concurrente de inventario

```mermaid
sequenceDiagram
  participant OP1 as Orden de Producción A
  participant OP2 as Orden de Producción B
  participant DB as PostgreSQL / Inventario
  OP1->>DB: BEGIN + SELECT FOR UPDATE
  DB-->>OP1: Fila bloqueada, disponible 10
  OP2->>DB: BEGIN + SELECT FOR UPDATE
  Note over OP2,DB: La segunda operación espera el bloqueo
  OP1->>DB: Reservar 8 unidades
  OP1->>DB: COMMIT
  DB-->>OP2: Liberar bloqueo y devolver saldo actualizado
  DB-->>OP2: Disponible 2
  OP2->>DB: Validar necesidad de 8
  DB-->>OP2: Rechazar reserva por faltante
  OP2->>DB: ROLLBACK
```

## 7. Arquitectura de integración propuesta

```mermaid
flowchart TB
  subgraph ERP[ERP Simulator]
    MRP[Motor MRP]
    OC[Compras / OC]
    OP[Producción / OP]
    INV[Inventario y Kardex]
    OUT[Outbox de eventos]
    MRP --> OC
    MRP --> OP
    OC --> INV
    OP --> INV
    OC --> OUT
    OP --> OUT
    INV --> OUT
  end
  PG[(PostgreSQL\nFuente transaccional)]
  MG[(MongoDB\nProyección de eventos)]
  N4[(Neo4j\nGrafo BOM)]
  AI[Agentes IA\nRecomendación solamente]
  ERP <--> PG
  MRP <--> N4
  OUT --> MG
  MG --> AI
  AI -. recomendación con aprobación .-> OC
  AI -. recomendación con aprobación .-> MRP
```

## Consideraciones de modelado

- Los pasos de aprobación se representan como intervención humana: la IA no confirma OC, no libera OP ni modifica saldos.
- Los eventos externos deben publicarse después del `COMMIT`; se recomienda Outbox para no perder consistencia entre base y mensajería.
- Los carriles representan responsabilidades; si el curso exige BPMN 2.0 formal, importar o recrear el proceso en una herramienta BPMN usando estos pasos como base.
