# Agente Inteligente de Monitoreo SLA y Selección de Transportistas OTIF (`DeliverySLAAgent`)

- **Alumna:** Sandra Elizabeth Puente Niño
- **Matrícula:** `177886`
- **Materia:** Inteligencia Artificial
- **Tema Asignado:** Recibos y Entregas
- **Issue Asociado:** `#395`

---

## 1. Descripción del Agente

`DeliverySLAAgent` es un agente inteligente híbrido (Sistema Experto basado en reglas + Planeación logística + Knowledge Graphs) diseñado para prevenir incumplimientos de SLA en entregas, gestionar reenvíos ante faltantes en Prueba de Entrega (POD) y seleccionar automáticamente al transportista con mejor cumplimiento OTIF por zona. Opera sobre el esquema de **Base de Datos (`#394`)**, integrando **PostgreSQL**, **Neo4j** y **MongoDB**.

## 2. Arquitectura del Agente

```mermaid
flowchart LR
    PG[(PostgreSQL<br/>vw_guias_riesgo_sla_177886<br/>incidencias_entrega_177886)] --> P[Módulo de Percepción]
    N4[(Neo4j Knowledge Graph<br/>Transportista-Guia-Zona-OTIF)] --> P
    P --> R[Motor de Reglas<br/>Monitoreo SLA + Incidencias POD]
    R --> PL[Planeación<br/>Reenvío Compensatorio y Selección Carrier]
    PL --> MG[(MongoDB<br/>decisiones_sla_177886)]
    PL --> OUT[Reporte JSON de Alertas y Acciones]
```

## 3. Reglas del Sistema Experto Implementadas

1. **Regla SLA Vencido (`CRITICO`):** Si una guía `EN_TRANSITO` tiene `horas_restantes < 0`, emite `SLA_VENCIDO`, escala a Logística para notificar al cliente y recomienda al mejor transportista de la zona desde Neo4j.
2. **Regla Alerta Preventiva SLA (`ADVERTENCIA`):** Si `0 <= horas_restantes <= 12`, clasifica como `RIESGO_SLA_PROXIMO` y activa seguimiento preventivo con el transportista actual, sugiriendo respaldo óptimo si su OTIF está bajo el umbral del 80%.
3. **Regla Reposición por Faltante POD (`CRITICO`):** Para toda incidencia abierta con `bultos_faltantes > 0`, genera un plan `REENVIO_COMPENSATORIO` por la cantidad exacta faltante asignando el transportista de mayor OTIF en esa zona.
4. **Selección por Knowledge Graph (Neo4j):** Consulta el desempeño OTIF real por `codigo_zona` (con respaldo global si la zona aún no tiene histórico) y advierte sobre transportistas debajo del 80% OTIF.
5. **Trazabilidad en MongoDB:** Persiste cada reporte de diagnóstico y recomendaciones en la colección `decisiones_sla_177886`.

## 4. Escenarios Validados Automáticamente (`pytest`)

- **`GUIA-177886-006` (`ZONA-CTR`):** Detecta `SLA_VENCIDO` (`CRITICO`) y recomienda a `TR-01` (`Express Bajío Logística`, 100% OTIF).
- **`GUIA-177886-007` (`ZONA-NTE`):** Detecta `RIESGO_SLA_PROXIMO` (`ADVERTENCIA`, ~6h restantes) y sugiere respaldo `TR-01`.
- **`GUIA-177886-008` (`ZONA-OCC`):** Estado `EN_TIEMPO` (`INFO`, +30h disponibles).
- **Incidencias POD (`INC-GUIA-177886-004` y `INC-GUIA-177886-005`):** Genera `REENVIO_COMPENSATORIO` por 3 y 2 bultos faltantes respectivamente, seleccionando `TR-01` desde Neo4j.
- **Persistencia MongoDB:** Valida el registro del documento de decisiones en `decisiones_sla_177886`.

## 5. Ejecución (vía GitHub Actions o entorno con servicios activos)

```bash
# 1. Inicializar bases de datos (PostgreSQL, Neo4j, MongoDB)
python Recibos_y_entregas/177886_pod_otif/db_pipeline_177886.py

# 2. Ejecutar el agente inteligente
python Recibos_y_entregas/177886_agente_sla_otif/agente_sla_otif_177886.py

# 3. Correr pruebas automatizadas
pytest -vv Recibos_y_entregas/177886_agente_sla_otif/test_proyecto_177886.py
```
