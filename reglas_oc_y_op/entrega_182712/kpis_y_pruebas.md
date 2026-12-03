# Indicadores de Desempeño (KPIs) y Matriz de Pruebas (182712)

**Matrícula:** `182712` (Rafael Sánchez Saucedo) · **Issue:** [#229](https://github.com/jesusrevilla/ERP-simulator/issues/229)

---

## 1. Indicadores de Desempeño (KPIs)

| ID | Indicador | Fórmula | Fuente de Datos y Periodicidad | Meta |
| :--- | :--- | :--- | :--- | :---: |
| **KPI-01** | Tasa de Aceptación de Calidad en Recepción | $\frac{\text{Unidades Aceptadas en QA}}{\text{Unidades Recibidas}} \times 100$ | `ordenes_compra_detalle` — Corte semanal / por proveedor | $\ge 97\%$ |
| **KPI-02** | Cumplimiento de Tolerancia de Entrega ($\pm 5\%$) | $\frac{\text{OCs recibidas dentro de } \pm 5\% \text{ sin bloqueo}}{\text{Total de OCs recibidas}} \times 100$ | `ordenes_compra`, `ordenes_compra_detalle` — Corte mensual | $\ge 95\%$ |
| **KPI-03** | Cumplimiento FEFO | $\frac{\text{Reservas OP surtidas en orden FEFO con 0 lotes vencidos}}{\text{Total de reservas OP}} \times 100$ | `lotes_inventario`, `op_lotes_consumidos` — Corte semanal | $100\%$ |
| **KPI-04** | Desviación de Merma / Balance de Masa | $\frac{\text{OPs cerradas con desvío } \le \pm 3\%}{\text{Total de OPs cerradas}} \times 100$ | `ordenes_produccion`, `op_lotes_consumidos` — Por corrida / mensual | $\ge 96\%$ |
| **KPI-05** | Tiempo de Respuesta de *Recall* (Trazabilidad Inversa) | $t_{\text{reporte completo}} - t_{\text{alerta lote defectuoso}}$ | Consulta inversa `op_lotes_consumidos` $\rightarrow$ `ordenes_produccion` $\rightarrow$ `sales_orders` — Por simulacro/incidente | $< 1\text{ min}$ |

*Regla de cálculo:* Si el denominador de cualquier KPI porcentual es cero en el periodo evaluado, reportar el indicador como `N/A` registrando la causa.

---

## 2. Matriz de Pruebas Unitarias (`UT-01` a `UT-07`)

> Escenarios de verificación propuestos para los servicios del ERP y la capa de persistencia; los resultados listados corresponden al comportamiento esperado de diseño.

| ID | Prueba Unitaria | Datos de Entrada / Preparación | Acción | Resultado Esperado | Regla / Evento |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **UT-01** | `test_prioridad_fefo_lotes` | Lote A recibido hoy (caduca en 10 días) y Lote B recibido hace 15 días (caduca en 30 días), ambos `Disponible`. | Ejecutar reserva FEFO para OP. | El algoritmo asigna primero el Lote A sin importar la fecha de recepción. | `RN-05` / `EVT-INT-004` |
| **UT-02** | `test_bloqueo_lote_vencido` | Lote con `fecha_caducidad` anterior a la fecha actual. | Llamar `reservar_componente()`. | Lanza `ExpiredBatchException`, bloquea el lote y no realiza reserva. | `RN-06` / `EVT-INT-004` |
| **UT-03** | `test_calculo_merma_scrap` | Demanda neta = 100 unidades; merma nominal configurada = 10%. | Calcular explosión BOM con merma. | Calcula demanda bruta de `111.11` (redondeo superior `112` unidades). | `RN-01` / `EVT-INT-001` |
| **UT-04** | `test_recepcion_excede_tolerancia` | OC solicitada = 100 unidades; recepción física = 110 unidades (+10%). | Registrar entrada en recepción sin firma gerencial. | Rechaza la recepción por exceder $\pm 5\%$ y solicita autorización gerencial. | `RN-03` / `EVT-INT-005` |
| **UT-05** | `test_cuarentena_aislada` | 50 piezas en `Inspección/Calidad` y 10 piezas en almacén `Disponible`. | Ejecutar `obtener_stock_disponible_mrp(id_material)`. | Devuelve exclusivamente `10` piezas (excluye las 50 en cuarentena). | `RN-02` / `EVT-INT-005` |
| **UT-06** | `test_balance_masa_y_desvio` | Insumos consumidos = 100, PT producido = 90, Scrap real = 10 (merma nominal 2%, desvío = +8%). | Intentar cerrar OP sin justificación del supervisor. | Bloquea el cierre por desvío $> \pm 3\%$ y exige justificación auditada. | `RN-09` / `EVT-INT-007` |
| **UT-07** | `test_inmutabilidad_lote_cerrado` | OC en estado `Cerrada Conforme` o OP en estado `Cerrada`. | Intentar `UPDATE` o `DELETE` sobre cantidades o lotes asociados. | Operación denegada por trigger/regla de solo lectura (`EVT-INT-009`). | `RN-11` / `EVT-INT-009` |

---

## 3. Matriz de Pruebas Funcionales (`FT-01` a `FT-05`)

| ID | Escenario Funcional | Flujo Ejecutado | Resultado Esperado | Evidencia / Criterio |
| :--- | :--- | :--- | :--- | :--- |
| **FT-01** | Ciclo de aprobación de calidad y devolución parcial en OC | Emitir OC de 1 000 unidades $\rightarrow$ ingresar a `Inspección/Calidad` $\rightarrow$ QA aprueba 900 y rechaza 100. | Stock disponible aumenta solo en 900; se genera devolución/nota de crédito por 100; OC pasa a `Cerrada con Discrepancia`. | `CU-03`, `RN-02`, `RN-04` |
| **FT-02** | Trazabilidad de retiro de mercado (*Recall* inverso) | Seleccionar `id_lote_mp` defectuoso de `GPU001` consumido en dos OPs $\rightarrow$ ejecutar consulta inversa SQL. | Devuelve en $< 1\text{ min}$ todos los folios de OP, lotes de `PC001` resultantes, stock remanente bloqueado y pedidos/clientes afectados. | `CU-07`, `RN-10`, `KPI-05` |
| **FT-03** | Paro de línea por insumo degradado y sustitución FEFO | OP activa en ensamble $\rightarrow$ se invalida un lote asignado por daño físico $\rightarrow$ Agente IA propone lote sustituto FEFO. | OP pasa a `Paro de Línea`, se bloquea cierre, se registra merma del lote dañado y se despacha lote sustituto sin reiniciar la OP. | `CU-05`, `RN-08` |
| **FT-04** | Cierre de OP con genealogía incompleta | Finalizar ensamble de `PC001` omitiendo el `id_lote_mp` de `PSU001`. | El sistema impide el alta del producto terminado y el cierre de la OP (`EVT-INT-008`) hasta registrar los 6 componentes base. | `CU-06`, `RN-10` |
| **FT-05** | Prevención de sobredelivery y stock negativo bajo concurrencia | Intentar recibir +8% sobre OC sin firma y, en paralelo, liberar dos OPs que compiten por el último lote vigente de `RAM001`. | La recepción queda retenida en espera de firma (`EVT-INT-005`); solo una OP reserva el lote y la segunda se frena sin stock negativo (`EVT-INT-006`). | `CU-03`, `CU-04`, `RN-07` |

---

[Volver a la Entrega Final](../entrega_final_182712.md)
