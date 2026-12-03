# Entregable 5: Matriz de Indicadores de Desempeño (KPIs)

- **Matrícula:** 182934
- **Issue:** #237
- **Propósito:** Medir de forma cuantitativa la efectividad de los controles preventivos del ERP y de la asistencia del Agente Inteligente para erradicar referencias circulares en el BOM.

---

## 1. Matriz Consolidada de KPIs

| ID | Indicador (KPI) | Definición Operativa | Fórmula de Cálculo | Fuente de Datos | Frecuencia | Responsable | Meta |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **KPI-01** | **Tasa de fallos en MRP por referencia circular** | Porcentaje de corridas del MRP interrumpidas, congeladas o canceladas debido a bucles infinitos en la explosión de materiales. | `(Corridas MRP fallidas por ciclo / Total de corridas MRP ejecutadas) × 100` | Logs de ejecución MRP / Bitácora ERP | Mensual | Planeación de la Producción (MRP) y TI | **0%** |
| **KPI-02** | **Tasa de bloqueo preventivo** | Porcentaje de referencias circulares (directas o multinivel) detectadas y bloqueadas automáticamente antes de guardar o liberar el BOM. | `(Ciclos bloqueados preventivamente / Total de intentos de ciclo detectados) × 100` | `bom_audit_log` (eventos `ERR_BOM_CIRCULAR_REF`) | Mensual | TI / Ingeniería de Producto | **100%** |
| **KPI-03** | **Tiempo medio de resolución de errores en BOM (MTTR)** | Tiempo promedio que tarda Ingeniería en identificar y corregir un ciclo detectado, optimizado con el diagnóstico y sugerencias del Agente Inteligente. | `Σ (Hora corrección − Hora detección) / Total de incidencias resueltas` | Bitácora de incidencias BOM y telemetría del Agente IA | Mensual | Ingeniería de Producto | **≤ 15 min** (reducción ≥ 70% vs. línea base manual) |
| **KPI-04** | **Tasa de éxito en el cálculo de costos (*Cost Roll-up*)** | Porcentaje de productos terminados cuyo costo acumulado se calcula correctamente sin errores de recursividad durante el cierre financiero. | `(Productos con cost roll-up exitoso / Total de productos valuados en cierre) × 100` | Módulo de Finanzas / Costos ERP | Por cierre mensual | Finanzas / Costos | **100%** |
| **KPI-05** | **Horas-hombre en auditoría y corrección manual** | Cantidad de horas mensuales invertidas por Ingeniería y TI en rastrear ciclos manualmente o generar planes paralelos en hojas de cálculo (Excel). | `Σ Horas registradas en auditoría manual y planes Excel` | Sistema de tickets TI / Registro de tiempos Ingeniería | Mensual | Ingeniería de Producto y TI | **Reducción progresiva cercana a 0 h/mes** (≥ 85% de reducción) |
| **KPI-06** | **Integridad de datos maestros del BOM** | Porcentaje de estructuras de BOM activas (`LIBERADO`) en el ERP libres de ciclos, errores jerárquicos o inconsistencias estructurales. | `(BOMs activos sin errores estructurales / Total de BOMs activos en el ERP) × 100` | Reporte de auditoría proactiva del Agente IA | Semanal / Mensual | TI / Gobierno de Datos Maestros | **100%** |

---

## 2. Reglas de Seguimiento y Umbrales de Alerta (Semáforo)

| KPI | Verde (Óptimo) | Amarillo (Atención) | Rojo (Acción Inmediata) |
| :--- | :--- | :--- | :--- |
| **KPI-01 (Fallos MRP por ciclo)** | `0%` | N/A (Tolerancia cero) | `> 0%` |
| **KPI-02 (Bloqueo preventivo)** | `100%` | `98% – 99.9%` | `< 98%` |
| **KPI-03 (MTTR errores BOM)** | `≤ 15 min` | `16 – 30 min` | `> 30 min` |
| **KPI-04 (Éxito Cost Roll-up)** | `100%` | `99% – 99.9%` | `< 99%` |
| **KPI-05 (Horas manuales)** | `≤ 2 h/mes` | `3 – 6 h/mes` | `> 6 h/mes` |
| **KPI-06 (Integridad BOM)** | `100%` | `99.5% – 99.9%` | `< 99.5%` |
