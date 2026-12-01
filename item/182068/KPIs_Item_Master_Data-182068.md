# Indicadores Clave de Desempeño (KPIs) - Item Master Data (182068)

A continuación se definen las métricas operativas para evaluar el impacto de la gobernanza del Maestro de Artículos, la detección topológica de ciclos (DFS), la recomendación de sustitutos en Neo4j (BFS) y las alertas tempranas (`EarlyWarningThreshold`).

---

## 1. Índice de Integridad del Maestro de Artículos (IIMA)
* **Objetivo:** Medir la calidad estructural del catálogo maestro, asegurando que los artículos activos no presenten anomalías de ciclo de vida, ciclos en BOM ni dependencias huérfanas.
* **Fórmula:**
  `IIMA = ( SKUs Activos sin Inconsistencias / Total de SKUs Activos en Item_Master ) x 100`
* **Frecuencia de medición:** Semanal / Previo a cada corrida MRP.
* **Meta:** 99.5% (Cero inconsistencias críticas en producción).

---

## 2. Tiempo de Ciclo de Resolución de Quiebres de Stock (TCRQ)
* **Objetivo:** Evaluar la reducción en el tiempo operativo desde que el MRP detecta un déficit de inventario hasta que se asigna un componente sustituto compatible.
* **Fórmula:**
  `TCRQ = Σ (Hora_Asignacion_Sustituto - Hora_Deteccion_Deficit) / Total_Eventos_Desabasto`
* **Frecuencia de medición:** Por corrida MRP / Mensual.
* **Meta:** Reducción del ≥ 85% respecto al proceso manual (pasar de horas/días a < 5 minutos mediante consulta BFS).

---

## 3. Tasa de Mitigación Automática por Sustitutos (TMAS)
* **Objetivo:** Cuantificar la efectividad del grafo de Neo4j y del agente `ItemMaster Guardian` para resolver faltantes sin detener el flujo de manufactura ni requerir búsqueda manual en hojas de cálculo.
* **Fórmula:**
  `TMAS = (Déficits Resueltos vía Sugerencia BFS con Stock Disponible / Total de Déficits Detectados en MRP) × 100`
* **Frecuencia de medición:** Mensual.
* **Meta:** 75% de mitigación automática en componentes con `SubstituteGroup` definido.

---

## 4. Efectividad de Alertas Preventivas de Reabastecimiento (EAPR)
* **Objetivo:** Medir qué porcentaje de las alertas disparadas por `EarlyWarningThreshold` (parametrizadas con el `LeadTimeDays` del proveedor) lograron reabastecer el inventario antes de invadir la reserva crítica (`SafetyStock`).
* **Fórmula:**
  `EAPR = (Alertas Tempranas Abastecidas sin Tocar SafetyStock / Total de Alertas Generadas por EarlyWarningThreshold) × 100`
* **Frecuencia de medición:** Mensual.
* **Meta:** 90% de cumplimiento preventivo (Nivel de Servicio).

---

## 5. Tasa de Rechazo por Errores Estructurales de BOM (TREB)
* **Objetivo:** Garantizar que las validaciones en PostgreSQL (`chk_no_self_reference`) y el recorrido en profundidad (DFS) bloqueen cualquier referencia circular o uso de SKUs obsoletos antes de ejecutar el MRP.
* **Fórmula:**
  `TREB = (Corridas MRP Fallidas por Ciclos o SKUs Obsoletos / Total de Corridas MRP Ejecutadas) × 100`
* **Frecuencia de medición:** Por corrida MRP.
* **Meta:** 0% (Eliminación total de fallos estructurales en tiempo de ejecución).

---

## Resumen de Tablero de Control

| KPI | Sigla | Enfoque Principal | Meta Objetivo |
| :--- | :---: | :--- | :---: |
| Índice de Integridad del Maestro | **IIMA** | Gobernanza de datos (`Item_Master`) | 99.5% |
| Tiempo de Resolución de Quiebres | **TCRQ** | Agilidad operativa (Búsqueda BFS) | < 5min |
| Tasa de Mitigación por Sustitutos | **TMAS** | Automatización IA / Grafos Neo4j | 75% |
| Efectividad de Alertas Preventivas | **EAPR** | Abastecimiento y `LeadTimeDays` | 90% |
| Tasa de Rechazo por Errores BOM | **TREB** | Integridad topológica (DFS / SQL) | 0% |
