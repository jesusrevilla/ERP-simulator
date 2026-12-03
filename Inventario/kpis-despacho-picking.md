# KPIs — Gestión de Despacho y Picking

Proyecto Integrador ERP Inteligente · Issue #220 · Matrícula 181662
Repositorio: `jesusrevilla/ERP-simulator` (rama de trabajo `feature/181662`, fork `tacodepastor25/ERP-simulator`)

Matriz de KPIs con métricas y fórmulas de cálculo, según el Plan de Trabajo (issue #220). Las metas son propuestas y deben calibrarse con la primera medición de línea base en operación.

## KPI-01 — Tiempo de ciclo de picking

- **Definición:** Tiempo transcurrido desde la asignación del pedido (lista de picking generada) hasta su embalaje.
- **Fórmula:** `Hora de embalaje − Hora de asignación del pedido`
- **Unidad:** Minutos por pedido.
- **Meta propuesta:** Reducir el tiempo de ciclo 20% respecto a la línea base medida en la primera semana de operación del proceso TO-BE.
- **Frecuencia de medición:** Por pedido; reporte semanal.
- **Fuente de datos:** Marcas de tiempo del ERP (asignación de ola, validación de surtido, embalaje).
- **Reglas asociadas:** RN05, RN08.

## KPI-02 — Tasa de precisión del surtido

- **Definición:** Porcentaje de pedidos entregados sin errores de artículo o de cantidad.
- **Fórmula:** `(Pedidos surtidos sin error / Pedidos surtidos en total) × 100`
- **Unidad:** Porcentaje.
- **Meta propuesta:** ≥ 99%.
- **Frecuencia de medición:** Por ola de picking; reporte semanal.
- **Fuente de datos:** Resultado de la verificación del Despachador (UC-03) y correcciones registradas.
- **Reglas asociadas:** RN02, RN06, RN07.

## KPI-03 — Pedidos preparados por hora por operador

- **Definición:** Productividad de surtido: pedidos completados por cada operador en una hora de trabajo.
- **Fórmula:** `Pedidos surtidos / (Horas trabajadas × Operadores)`
- **Unidad:** Pedidos / hora / operador.
- **Meta propuesta:** Aumentar 25% respecto a la línea base medida en el proceso AS-IS (recorrido sin ruta optimizada).
- **Frecuencia de medición:** Por turno; reporte semanal.
- **Fuente de datos:** Listas de picking completadas y registro de turnos del ERP.
- **Reglas asociadas:** RN05, RN08.

## KPI-04 — Tiempo de permanencia en rampa

- **Definición:** Tiempo que la mercancía ya empacada espera en la zona de rampa antes de la salida del transporte de entrega.
- **Fórmula:** `Hora de salida del transporte − Hora de embalaje`
- **Unidad:** Minutos por pedido.
- **Meta propuesta:** ≤ 30 minutos por pedido.
- **Frecuencia de medición:** Por pedido; reporte semanal.
- **Fuente de datos:** Hora de embalaje (UC-03) y hora de salida registrada por Transporte / Logística.
- **Reglas asociadas:** RN09.

## Resumen

| KPI | Métrica | Fórmula | Meta propuesta |
|---|---|---|---|
| KPI-01 | Tiempo de ciclo de picking | Hora embalaje − Hora asignación | −20% vs. línea base |
| KPI-02 | Tasa de precisión del surtido | (Pedidos sin error / Pedidos surtidos) × 100 | ≥ 99% |
| KPI-03 | Pedidos preparados por hora por operador | Pedidos surtidos / (Horas × Operadores) | +25% vs. AS-IS |
| KPI-04 | Tiempo de permanencia en rampa | Hora salida transporte − Hora embalaje | ≤ 30 min |
