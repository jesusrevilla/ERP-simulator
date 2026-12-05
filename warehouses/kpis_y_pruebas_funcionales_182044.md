# Matriz de KPIs y Pruebas Funcionales: Warehouses & MRP

## 1. Indicadores Clave de Desempeño (KPIs)

| KPI | Fórmula de Cálculo | Meta Objetivo | Frecuencia |
| :--- | :--- | :---: | :---: |
| **Exactitud de Registro de Inventario (IRA)** | $\left( \frac{\text{Registros Exactos en PostgreSQL}}{\text{Total de Ítems Auditados}} \right) \times 100$ | $\ge 98\%$ | Mensual |
| **Tasa de Quiebre de Stock en Ensamble** | $\left( \frac{\text{Órdenes Detenidas por Falta de Stock en WH-PROD}}{\text{Total de Órdenes de Ensamble}} \right) \times 100$ | $< 2\%$ | Semanal |
| **Tiempo de Ciclo de Reabastecimiento Interno** | $\text{Promedio}(\text{Hora Recepción en WH-PROD} - \text{Hora Solicitud})$ | $-40\%$ vs. proceso manual | Semanal |
| **Rotación de Inventario** | $\frac{\text{Costo de Componentes Consumidos en Ensamble}}{\text{Inventario Promedio en Almacenes Activos}}$ | $\ge 6\text{ vueltas/año}$ | Trimestral |

---

## 2. Caso de Prueba Funcional: `PF-WH-01`

* **Nombre:** Ejecución de MRP por almacén específico vs. Consolidado y aislamiento de cuarentena.
* **Herramienta de Automatización:** `pytest` (integrado en workflow de GitHub Actions).

### Datos Semilla (Precondiciones en PostgreSQL)
* **Demanda:** 5 unidades de `Gaming PC` en `WH-PROD`.
* **Inventario inicial:**

| Componente | `WH-PROD` (`include=True`) | `WH-CENT` (`include=True`) | `WH-QUAR` (`include=False`) |
| :--- | :---: | :---: | :---: |
| **CPU Ryzen 7** | `0` | `10` | `5` |
| **Motherboard B650** | `2` | `8` | `0` |
| **RAM 16GB DDR5** | `4` | `20` | `2` |
| **SSD 1TB NVMe** | `0` | `15` | `0` |
| **Power Supply 750W** | `1` | `12` | `0` |
| **Graphics Card RTX** | `0` | `5` | `3` |

### Escenarios y Criterios de Aceptación
1. **Escenario A (`Run by Warehouse` -> `WH-PROD`):**
   * **Entrada:** Corrida MRP filtrando solo `WH-PROD`.
   * **Resultado Esperado:** Ignora `WH-CENT` y `WH-QUAR`. Sugiere comprar/trasladar a `WH-PROD`: `5` CPU, `3` Motherboard, `1` RAM, `5` SSD, `4` Power Supply y `5` Graphics Card RTX.
2. **Escenario B (`Run by Company` -> Consolidado):**
   * **Entrada:** Corrida MRP consolidando almacenes con `include_in_mrp = True`.
   * **Resultado Esperado:** Suma `WH-PROD + WH-CENT`, cubre al 100% las 5 *Gaming PC* sin generar órdenes de compra y mantiene intactas las piezas dañadas de `WH-QUAR`.
