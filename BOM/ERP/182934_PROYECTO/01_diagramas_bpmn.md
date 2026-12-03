# Entregable 1: Diagramas BPMN (As-Is y To-Be)

- **Matrícula:** 182934
- **Issue:** #237
- **Módulo:** BOM (Bill of Materials) — Prevención de Referencias Circulares

Este documento modela formalmente el comportamiento del proceso de gestión del BOM en su estado actual (**As-Is**) y en el estado optimizado (**To-Be**), separando carriles (*lanes*) por actor: **Ingeniería**, **Sistema ERP**, **Agente Inteligente**, **Planeación (MRP)**, **Compras / Producción / Almacén**, **Finanzas / Costos** y **TI**.

---

## 1. Diagrama BPMN — Proceso Actual (As-Is)

En el proceso actual no existe validación preventiva en el guardado. Las referencias circulares (directas o multinivel) permanecen latentes hasta que Planeación ejecuta el MRP o Finanzas corre el cálculo acumulado de costos (*cost roll-up*), generando bucles infinitos, interrupción operativa y reprocesos manuales en Excel.

```mermaid
flowchart TB
    subgraph ING ["Carril: Ingeniería de Producto / Diseño"]
        A1(["Inicio: Solicitud de alta o cambio de BOM"])
        A2["Capturar componentes manualmente o duplicar estructura existente"]
        A3["Auditar manualmente niveles del BOM para localizar el ciclo"]
        A4["Corregir relación padre-hijo conflictiva en el ERP"]
    end

    subgraph ERP ["Carril: Sistema ERP (Sin Control Preventivo)"]
        E1["Guardar y liberar BOM sin validar integridad jerárquica"]
        E2["Ejecutar explosión recursiva de materiales / costos"]
        E3{"¿Existe referencia circular?"}
        E4["Bucle infinito / Timeout / Cancelación del proceso"]
        E5["Generar requerimientos netos y costos calculados"]
    end

    subgraph PLAN ["Carril: Planeación de la Producción (MRP)"]
        P1["Ejecutar corrida de MRP"]
        P2["Recibir fallo del MRP (sin plan confiable)"]
        P3["Calcular materiales temporalmente en Excel externo"]
        P4["Relanzar corrida MRP tras corrección"]
    end

    subgraph OPS ["Carril: Compras, Producción y Almacén"]
        O1["Emitir órdenes de compra, picking y backflushing"]
        O2["Riesgo de retrasos, desabasto o paros de línea"]
    end

    subgraph FIN ["Carril: Finanzas / Costos"]
        F1["Ejecutar cálculo de Cost Roll-up"]
        F2["Fallo o distorsión en valuación de costos e inventario"]
        F3["Recalcular costos y cerrar valuación"]
    end

    subgraph TI ["Carril: TI / Administración del ERP"]
        T1["Recibir ticket urgente y revisar logs del sistema"]
        T2["Escalar incidencia crítica a Ingeniería"]
    end

    A1 --> A2 --> E1
    E1 --> P1
    E1 --> F1
    P1 --> E2
    F1 --> E2
    E2 --> E3
    E3 -->|"Sí (Ciclo oculto)"| E4
    E3 -->|"No"| E5
    E4 --> P2
    E4 --> F2
    P2 --> P3 --> O2
    P2 --> T1
    F2 --> T1
    T1 --> T2 --> A3 --> A4 --> E1
    E5 --> P4 --> O1
    E5 --> F3 --> END_ASIS(["Fin del proceso operativo"])
    O1 --> END_ASIS
```

### Puntos Críticos de Falla y Cuellos de Botella (As-Is)
1. **Punto de Falla 1 (`E1`):** Persistencia y liberación directa sin validación de grafo.
2. **Punto de Falla 2 (`E4`):** Detección tardía durante procesos batch críticos (MRP y *Cost Roll-up*).
3. **Cuello de Botella (`T1 → T2 → A3`):** TI e Ingeniería se saturan rastreando manualmente niveles del BOM mientras Planeación, Compras, Producción y Finanzas permanecen bloqueados.
4. **Riesgo de Control (`P3`):** Uso de hojas de cálculo externas sin trazabilidad ni control de versiones.

---

## 2. Diagrama BPMN — Proceso Optimizado (To-Be)

El proceso optimizado combina **control preventivo nativo en el ERP** (flujo ECO, validación DAG/DFS en tiempo real y separación de retrabajos) con **asistencia y automatización mediante Agentes Inteligentes** (diagnóstico inmediato, sugerencia de corrección, auditoría proactiva y coordinación de aprobaciones).

```mermaid
flowchart TB
    subgraph ING ["Carril: Ingeniería de Producto / Diseño"]
        B1(["Inicio: Alta o solicitud de modificación de BOM"])
        B2["Crear borrador de BOM o iniciar Orden de Cambio (ECO)"]
        B3["Revisar alerta con ruta exacta y diagnóstico del Agente IA"]
        B4{"¿Es proceso de retrabajo?"}
        B5["Aplicar sugerencia de corrección en BOM / ECO"]
        B6["Crear Orden de Retrabajo independiente"]
    end

    subgraph ERP ["Carril: Sistema ERP (Validación Preventiva DAG/DFS)"]
        S1{"¿BOM en estado LIBERADO?"}
        S2["Bloquear edición directa y exigir ECO"]
        S3["Ejecutar validación de grafo en tiempo real (DFS)"]
        S4{"¿Referencia circular detectada?"}
        S5["Bloquear guardado y mostrar ruta exacta (A → B → C → A)"]
        S6["Registrar intento en bitácora de auditoría"]
        S7["Guardar versión validada y liberar BOM"]
    end

    subgraph AI ["Carril: Agente Inteligente"]
        I1["Analizar ciclo, historial de versiones y catálogo maestro"]
        I2["Explicar causa raíz en lenguaje natural y sugerir corrección"]
        I3["Redactar resumen de impacto en costos y materiales"]
        I4["Notificar automáticamente para aprobación ECO"]
        I5["Ejecutar auditoría proactiva de datos maestros (pre-MRP)"]
    end

    subgraph PLAN_FIN ["Carril: Planeación (MRP) y Finanzas / Costos"]
        PF1["Revisar resumen de impacto y aprobar ECO"]
        PF2["Ejecutar MRP y Cost Roll-up con 0% fallos por ciclos"]
    end

    subgraph OPS_TOBE ["Carril: Compras, Producción y Almacén"]
        OP1["Generar OC, órdenes de fabricación, picking y backflushing confiables"]
        OP2(["Fin: Operación continua y datos maestros íntegros"])
    end

    subgraph TI_TOBE ["Carril: TI / Administración del ERP"]
        TI1["Supervisar reportes de auditoría proactiva y KPIs de integridad"]
    end

    B1 --> S1
    S1 -->|"Sí"| S2 --> B2
    S1 -->|"No (Nuevo/Borrador)"| B2
    B2 --> S3 --> S4
    S4 -->|"Sí (Directo o Multinivel)"| S5 --> S6 --> I1 --> I2 --> B3 --> B4
    B4 -->|"No"| B5 --> S3
    B4 -->|"Sí"| B6 --> OP2
    S4 -->|"No (DAG Válido)"| I3 --> I4 --> PF1 --> S7 --> PF2 --> OP1 --> OP2
    I5 -.->|"Escaneo programado de BOMs y cargas masivas"| S3
    I5 -.->|"Reporte preventivo"| TI1
```

---

## 3. Comparativa de Transformación (As-Is vs. To-Be)

| Dimensión | Proceso Actual (As-Is) | Proceso Optimizado (To-Be) |
| :--- | :--- | :--- |
| **Momento de detección** | Reactivo (durante la corrida de MRP o *Cost Roll-up*). | Preventivo (en tiempo real antes de guardar o liberar el BOM). |
| **Control de cambios** | Edición directa sin restricciones sobre BOMs activos. | Flujo formal mediante Orden de Cambio de Ingeniería (ECO). |
| **Manejo de retrabajos** | Mezclado en el BOM estándar (genera ciclos). | Separado mediante Órdenes de Retrabajo independientes. |
| **Resolución del error** | Rastreo visual manual por Ingeniería y TI. | Ruta exacta del ciclo + diagnóstico y sugerencia automática por Agente IA. |
| **Coordinación entre áreas** | Tickets urgentes y hojas de cálculo paralelas en Excel. | Resumen de impacto en costos/materiales y notificaciones automatizadas. |
