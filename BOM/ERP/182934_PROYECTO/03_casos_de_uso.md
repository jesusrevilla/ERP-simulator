# Entregable 3: Especificación de Casos de Uso

- **Matrícula:** 182934
- **Issue:** #237
- **Módulo:** BOM — Prevención de Referencias Circulares y Asistencia Inteligente

---

## 1. Diagrama General de Casos de Uso

```mermaid
flowchart LR
    ING["Ingeniero de Producto"]
    PLAN["Planeación (MRP)"]
    FIN["Finanzas / Costos"]
    TI["TI / Admin ERP"]
    AI["Agente Inteligente"]

    subgraph SYS ["Sistema ERP — Módulo BOM Inteligente"]
        CU01["CU-01: Alta / Modificación de BOM"]
        CU02["CU-02: Bloqueo Automático por Referencia Circular"]
        CU03["CU-03: Diagnóstico y Resolución Asistida por Agente IA"]
        CU04["CU-04: Gestión de Cambios de Ingeniería (ECO)"]
        CU05["CU-05: Auditoría Proactiva de Datos Maestros"]
        CU06["CU-06: Registro de Orden de Retrabajo Independiente"]
    end

    ING --> CU01
    ING --> CU04
    ING --> CU06
    CU01 -.->|"<<include>>"| CU02
    CU02 -.->|"<<extend>> si hay ciclo"| CU03
    CU03 -.->|"<<extend>> si es retrabajo"| CU06
    AI --> CU03
    AI --> CU05
    CU04 --> PLAN
    CU04 --> FIN
    CU05 --> TI
    CU05 --> ING
```

---

## 2. Especificación Detallada

### CU-01: Alta y Modificación de Estructura BOM
- **Actor Principal:** Ingeniero de Producto / Diseño.
- **Actores Secundarios:** Sistema ERP (Motor de Validación DAG/DFS).
- **Precondiciones:**
  - El usuario cuenta con sesión autenticada y rol autorizado (`Ingeniería_Editor`).
  - Los artículos padre e hijo existen y están en estado `ACTIVO` en el Maestro de Artículos.
- **Flujo Principal:**
  1. El ingeniero selecciona un artículo padre en estado `BORRADOR` (o abre una modificación dentro de una `ECO` activa).
  2. Captura o duplica los componentes hijos especificando cantidad, unidad de medida y vigencia.
  3. Presiona **Guardar**.
  4. El ERP invoca obligatoriamente la validación de grafo (`CU-02`).
  5. Al confirmarse que no existen referencias circulares, el ERP guarda la estructura y registra la traza de auditoría (usuario, fecha, versión).
- **Flujos Alternos:**
  - **1a.** Si el BOM está en estado `LIBERADO` y no existe ECO activa, el ERP rechaza la edición directa y solicita iniciar `CU-04`.
  - **4a.** Si se detecta un ciclo directo o indirecto, el ERP ejecuta *rollback* y transfiere el contexto a `CU-03`.
- **Postcondiciones:** La relación padre-hijo queda persistida garantizando integridad acíclica (DAG).

---

### CU-02: Bloqueo Automático por Referencia Circular
- **Actor Principal:** Sistema ERP (ejecución automática en alta, edición, duplicado o carga masiva).
- **Actores Secundarios:** Ingeniero de Producto, Agente Inteligente.
- **Precondiciones:** Existe una transacción pendiente de insertar o modificar una o más aristas `(padre → hijo)`.
- **Flujo Principal:**
  1. El motor verifica primero la autorreferencia directa (`padre == hijo`).
  2. Construye el subgrafo simulado con la nueva relación y ejecuta búsqueda en profundidad (DFS).
  3. Identifica una arista de retroceso (*back-edge*) que cierra un ciclo directo (`A → B → A`) o multinivel (`A → B → C → A`).
  4. Cancela la transacción (*rollback*) impidiendo el guardado o liberación del BOM.
  5. Despliega una alerta inmediata al usuario con el código `ERR_BOM_CIRCULAR_REF` y la ruta exacta del ciclo.
  6. Registra el evento bloqueado en la bitácora de auditoría y envía el payload al Agente Inteligente (`CU-03`).
- **Flujo Alterno:**
  - **3a.** El recorrido DFS finaliza sin detectar ciclos → Devuelve estado `VALID_DAG` y permite continuar `CU-01`.
- **Postcondiciones:** El BOM productivo permanece libre de ciclos; el intento queda auditado.

---

### CU-03: Diagnóstico y Resolución Asistida por Agente Inteligente
- **Actor Principal:** Agente Inteligente.
- **Actores Secundarios:** Ingeniero de Producto, Planeación (MRP), Finanzas / Costos.
- **Precondiciones:** El ERP bloqueó un guardado por referencia circular (`CU-02`) y emitió la ruta completa del ciclo.
- **Flujo Principal:**
  1. El agente recibe la ruta del ciclo, el artículo padre, el componente conflictivo y el usuario responsable.
  2. Consulta versiones históricas del BOM, el catálogo maestro de artículos y reglas de ingeniería.
  3. Determina la causa raíz probable (error de captura al duplicar, sustitución incorrecta entre versiones o intento de modelar un retrabajo).
  4. Muestra al ingeniero una explicación clara en lenguaje natural señalando qué componente y en qué nivel se originó el ciclo.
  5. Sugiere correcciones accionables: código de componente correcto, ajuste de nivel jerárquico o desvío a `CU-06` (Orden de Retrabajo).
  6. Si el ingeniero aplica la corrección dentro de una ECO, el agente calcula el impacto en materiales y *cost roll-up* y notifica a Planeación y Finanzas.
- **Postcondiciones:** Error resuelto con mínimo MTTR y aprobaciones coordinadas sin cuellos de botella.

---

### CU-04: Gestión Formal de Cambios de Ingeniería (ECO)
- **Actor Principal:** Ingeniero de Producto / Diseño.
- **Actores Secundarios:** Ingeniería Aprobador, Planeación (MRP), Finanzas / Costos, Agente Inteligente.
- **Precondiciones:** Existe la necesidad de modificar un BOM actualmente en estado `LIBERADO`.
- **Flujo Principal:**
  1. El ingeniero crea una Orden de Cambio de Ingeniería (`ECO`) indicando motivo, alcance y fecha efectiva.
  2. El ERP crea una versión borrador (`v+1`) sin afectar la versión vigente utilizada por Producción y MRP.
  3. El ingeniero realiza los cambios y el ERP ejecuta validación DFS (`CU-02`).
  4. El Agente Inteligente genera el resumen de impacto en costos y requerimientos netos y notifica a Planeación y Finanzas.
  5. Los responsables aprueban la ECO en el sistema.
  6. El ERP promueve la nueva versión a `LIBERADO` y marca la versión anterior como `HISTÓRICA`.
- **Flujo Alterno:**
  - **5a.** Si la ECO es rechazada, el cambio permanece en `RECHAZADO` y la versión activa no sufre alteraciones.
- **Postcondiciones:** Nueva versión de BOM liberada con trazabilidad completa y sin riesgo para MRP ni Finanzas.

---

### CU-05: Auditoría Proactiva de Datos Maestros del BOM
- **Actor Principal:** Agente Inteligente (programado diariamente pre-MRP o ejecutado bajo demanda por TI).
- **Actores Secundarios:** TI / Administración del ERP, Ingeniería de Producto, Planeación (MRP).
- **Precondiciones:** Existen estructuras heredadas, cambios recientes o archivos de carga masiva en cola.
- **Flujo Principal:**
  1. El agente recorre el grafo completo de BOMs activos y pendientes de liberación antes de la corrida nocturna del MRP.
  2. Ejecuta detección de ciclos (DFS), identifica componentes obsoletos, cantidades inválidas o niveles inconsistentes.
  3. Clasifica los hallazgos por nivel de criticidad (Crítico / Alto / Medio).
  4. Emite reporte automatizado a TI e Ingeniería con sugerencias de remediación antes del inicio del MRP.
- **Flujo Alterno:**
  - **2a.** Si no se encuentran anomalías, registra el sello de integridad `PRE_MRP_OK` en la bitácora y alimenta el KPI de integridad de datos maestros.
- **Postcondiciones:** Corridas nocturnas de MRP y cierre financiero libres de incidencias estructurales.

---

### CU-06: Registro de Orden de Retrabajo Independiente
- **Actor Principal:** Ingeniero de Producto / Planeación de Producción.
- **Actores Secundarios:** Producción, Almacén, Costos, Agente Inteligente.
- **Precondiciones:** Se requiere recuperar, reprocesar o reciclar un producto terminado o subensamble defectuoso.
- **Flujo Principal:**
  1. Ante la necesidad de retrabajo (o por recomendación del Agente IA en `CU-03`), el usuario abre el módulo de **Órdenes de Retrabajo** en lugar de modificar el BOM estándar.
  2. Registra el producto defectuoso como material de entrada de la orden de retrabajo y define las operaciones y componentes adicionales requeridos.
  3. El ERP vincula los consumos y costos exclusivamente a la orden de retrabajo sin alterar la jerarquía maestra del BOM.
- **Postcondiciones:** Se modela correctamente el retrabajo manteniendo el BOM estándar 100% acíclico y preservando la exactitud del *cost roll-up*.
