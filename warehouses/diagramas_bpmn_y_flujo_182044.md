# Modelado de Procesos: Gestión Multi-Almacén y MRP (BPMN y Flujo IA)

## 1. Diagrama BPMN: Evaluación de Disponibilidad por Almacén en MRP

```mermaid
flowchart TD
    classDef startEvent fill:#d4edda,stroke:#28a745,stroke-width:2px,color:#155724;
    classDef endEvent fill:#f8d7da,stroke:#dc3545,stroke-width:2px,color:#721c24;
    classDef task fill:#e2e3e5,stroke:#383d41,stroke-width:1px,color:#383d41;
    classDef gateway fill:#fff3cd,stroke:#ffc107,stroke-width:2px,color:#856404;

    Start([Inicio: Demanda de Ensamble Gaming PC]):::startEvent --> T1[Explorar BOM de Gaming PC en Neo4j]:::task
    T1 --> T2[Filtrar Almacenes con include_in_mrp = True en PostgreSQL]:::task
    T2 --> G1{¿Modalidad de Corrida MRP?}:::gateway

    G1 -- Por Almacén WH-PROD --> T3[Consultar Stock Neto solo en WH-PROD]:::task
    G1 -- Consolidado Empresa --> T4[Sumar Stock Neto WH-PROD + WH-CENT]:::task

    T3 --> G2{¿Stock Neto cubre Demanda?}:::gateway
    T4 --> G2

    G2 -- Sí --> T5[Comprometer Stock en PostgreSQL]:::task
    T5 --> End1([Fin: Orden Lista para Ensamble]):::endEvent

    G2 -- No --> G3{¿Hay Excedente en WH-CENT?}:::gateway
    G3 -- Sí --> T6[Generar Solicitud de Traslado WH-CENT a WH-PROD]:::task
    T6 --> T7[Registrar Log en MongoDB]:::task
    T7 --> End2([Fin: Reabastecimiento Interno Programado]):::endEvent

    G3 -- No --> T8[Generar Recomendación de Orden de Compra]:::task
    T8 --> T9[Registrar Log en MongoDB]:::task
    T9 --> End3([Fin: Sugerencia de Compra Emitida]):::endEvent
```

---

## 2. Diagrama de Flujo: Decisión del Agente Inteligente de Inventarios

```mermaid
flowchart LR
    A[Monitoreo Continuo PostgreSQL] --> B{¿Stock WH-PROD < Reorder Point?}
    B -- No --> A
    B -- Sí --> C{¿Stock WH-CENT >= Déficit?}
    C -- Sí --> D[Agente IA: Genera Orden de Traslado Interno]
    C -- No --> E[Agente IA: Dispara Corrida MRP y Orden de Compra]
    D --> F[Guardar Evidencia en MongoDB]
    E --> F
```
