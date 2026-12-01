# Indicadores de desempeño (KPIs)

**Matrícula:** 181779

## Resumen

| ID | KPI | Fórmula | Fuente | Frecuencia | Meta |
|---|---|---|---|---|---|
| KPI-01 | OC creadas desde recomendaciones del MRP | OC con `origen='MRP'` y recomendación ligada ÷ total de OC | `ordenes_compra` | Semanal | ≥ 95 % |
| KPI-02 | OC a proveedores aprobados | OC con proveedor activo y aprobado ÷ total de OC | `ordenes_compra`, `proveedores` | Semanal | 100 % |
| KPI-03 | Líneas que respetan lote mínimo y múltiplo | Líneas con `cantidad ≥ lote_min` y `(cantidad − lote_min)` múltiplo exacto ÷ total de líneas | `oc_linea`, `condiciones_compra` | Semanal | 100 % |
| KPI-04 | Tiempo de aprobación de una OC | `aprobada_en − enviada_a_aprobacion_en` (promedio y máximo, en horas) | `ordenes_compra` | Semanal | ≤ 24 h |
| KPI-05 | Variación de precio contra lo pactado | `Σ (facturado − pactado) × cantidad`, y como % de `Σ pactado × cantidad` | `variaciones_precio` | Mensual | ≤ 1 % |
| KPI-06 | Diferencia entre pagos comprometidos y pagos reales del mes | `(Σ pagado − Σ comprometido) ÷ Σ comprometido` para las fechas estimadas del mes | `compromisos_pago` | Mensual | ± 5 % |
| KPI-07 | *(Control)* OC que violan la segregación de funciones | Conteo de OC donde aprobador = creador o pagador ∈ {creador, aprobador} | `ordenes_compra`, `compromisos_pago` | Semanal | 0 |
