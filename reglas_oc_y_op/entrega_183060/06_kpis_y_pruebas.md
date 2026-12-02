# Indicadores de Desempeño (KPIs) y Matriz de Pruebas

## 1. Indicadores de Desempeño (KPIs)

| Indicador | Fórmula / Definición | Meta | Responsable |
| :--- | :--- | :--- | :--- |
| **Precisión del Pronóstico (Forecast Accuracy)** | `1 - (|Pedidos Reales - Forecast| / Pedidos Reales)` | ≥ 85% | Planeación de Demanda |
| **Tasa de Sobreproducción por Duplicidad** | `(OPs generadas por encima de Demanda Bruta real / Total OPs) × 100` | 0% | Planeación de Producción |
| **Cumplimiento de Pagos Validados** | `(OC pagadas con estado previo Recibida / Total OC pagadas) × 100` | 100% | Finanzas / CxP |
| **Tiempo de Ciclo Forecast-to-Finished Goods** | `timestamp(WO_COMPLETED) - timestamp(FORECAST)` (Trazabilidad ISA-95) | Reducir ≥ 15% | Operaciones / Almacén |
| **Efectividad de Bloqueo RBAC** | `(Operaciones no autorizadas bloqueadas / Total intentos indebidos) × 100` | 100% | Auditoría / Sistema ERP |

---

## 2. Matriz de Pruebas Unitarias y Funcionales

### Pruebas Unitarias
| ID | Caso de Prueba | Entrada / Escenario | Resultado Esperado |
| :--- | :--- | :--- | :--- |
| **UT-01** | `test_inventario_no_negativo` | `descontar_stock("MP-50", 100)` cuando `stock_fisico = 90` | Lanza excepción; inventario permanece en `90`. |
| **UT-02** | `test_validacion_pago_oc` | `aprobar_pago_oc("OC-001")` con `estado = "Pendiente"` | Retorna error; bloquea transición a `Pagada`. |
| **UT-03** | `test_calculo_reorden` | `requiere_compra(stock=80, punto_reorden=120)` | Retorna `True` y dispara sugerencia de `OC`. |
| **UT-04** | `test_validar_tipos_datos` | `crear_linea_oc(cantidad=-5, precio=-10)` | Rechaza inserción por restricción `>= 0`. |
| **UT-05** | `test_consumo_forecast` | `Forecast = 100`, `Pedidos Reales = 40` para `PT-100` | Calcula `Demanda Bruta = 100` (evita sumar `140`). |
| **UT-06** | `test_explosion_bom` | Propuesta de `OP` por `10` unidades de `PT-100` (`4` `MP-50`, `1` `MP-51`) | Genera requerimiento de `40` `MP-50` y `10` `MP-51`. |

### Pruebas Funcionales
| ID | Caso de Prueba | Pasos de Ejecución | Resultado Esperado |
| :--- | :--- | :--- | :--- |
| **FT-01** | **Flujo Completo de OP Exitoso** | Crear `OP-100` → Liberar a `En Proceso` → Ejecutar `MACHINE_PRODUCTION` → Cerrar `WO_COMPLETED`. | Reserva materiales al iniciar; al cerrar descuenta `MP` y suma `PT-100` en una sola transacción. |
| **FT-02** | **Prevención de Producción sin Stock** | Intentar pasar `OP-100` a `En Proceso` sin stock físico suficiente en `MP-50`. | Muestra mensaje de error y mantiene la `OP` en estado `Planeada`. |
| **FT-03** | **Recepción y Pago de OC** | Intentar pagar `OC-001` en `Pendiente` → Registrar `PO_RECEIVED` → Pagar como `Finanzas`. | Primer intento rechazado; tras recepción suma stock y permite pasar a `Pagada` (inmutable). |
| **FT-04** | **Manejo de Transacciones Fallidas** | Simular fallo de red tras cambiar `OC-001` a `Recibida` pero antes de actualizar `stock_fisico`. | Ejecuta `ROLLBACK` automático; `OC-001` vuelve a `Pendiente` sin alterar inventario. |
