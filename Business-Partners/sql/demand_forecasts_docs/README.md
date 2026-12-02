# Previsiones de Demanda para el MRP (demand_forecasts) - 182698

Componente de Bases de Datos que almacena las previsiones de demanda del ERP y las
expone al Agente de Planeación de Demanda (Issue #343, PR #346). Issue: #401

## Modelo entidad-relación

```mermaid
erDiagram
    demand_forecasts ||--o{ demand_forecasts_audit : "registra cambios"
    demand_forecasts }o..o{ demand_actuals : "se compara por articulo y periodo"

    demand_forecasts {
        bigint forecast_id PK
        varchar item_code
        date period_start
        date period_end
        int version
        numeric forecast_qty
        varchar forecast_method
        numeric confidence
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }
    demand_forecasts_audit {
        bigint audit_id PK
        bigint forecast_id FK
        varchar action
        numeric old_qty
        numeric new_qty
        varchar old_status
        varchar new_status
        timestamptz changed_at
    }
    demand_actuals {
        bigint actual_id PK
        varchar item_code
        date period_start
        date period_end
        numeric actual_qty
    }
```

## Restricciones y reglas de integridad
| Regla | Dónde |
|---|---|
| Cantidad prevista mayor o igual a 0 | `ck_df_qty` |
| El periodo termina después de empezar | `ck_df_period` |
| Confianza entre 0 y 1 | `ck_df_confidence` |
| Estado solo `DRAFT`, `APPROVED` o `REJECTED` | `ck_df_status` |
| Sin duplicados por artículo, periodo y versión | `uq_df_item_period_version` |
| Una previsión aprobada no se edita; se reemplaza con una versión nueva | trigger `trg_df_before_update` |
| Cada alta y cambio de cantidad o estado queda en la bitácora | trigger `trg_df_audit` |

## Objetos implementados
- **Tablas:** `demand_forecasts`, `demand_forecasts_audit`, `demand_actuals`
- **Vistas:** `v_demand_forecasts_current` (aprobadas, última versión), `v_demand_forecasts_pending` (borradores)
- **Funciones de trigger:** `fn_df_before_update`, `fn_df_audit`
- **Triggers:** `trg_df_before_update`, `trg_df_audit`
- **Índices:** `idx_df_item_period`, `idx_df_status`, `idx_dfa_forecast`

## Archivos
| Archivo | Descripción |
|---|---|
| `../demand_forecasts.sql` | Tablas, índices, triggers, vistas, datos de ejemplo y consultas Q1 a Q4 |
| `../test_demand_forecasts.sql` | 10 pruebas de restricciones, triggers y vistas |
| `.github/workflows/bd_demand_forecasts_182698.yml` | Workflow de GitHub Actions con PostgreSQL 16 |

## Consultas
| Consulta | Qué responde |
|---|---|
| Q1 | Previsiones vigentes por artículo |
| Q2 | Demanda total prevista por artículo en un rango de fechas (la usa el agente) |
| Q3 | Artículos con previsión pendiente de aprobación |
| Q4 | Demanda prevista contra demanda real (desviación y error porcentual) |

## Pruebas
Las 10 pruebas (`T1` a `T10`) corren en GitHub Actions: cantidad negativa, periodo
invertido, confianza inválida, estado inválido, duplicado, protección de previsión
aprobada, bitácora, versión más reciente en la vista, exclusión de no aprobadas y
demanda total para el agente.

## Evidencias
**Workflow en verde**
![Workflow](01_actions_bd.png)

**Consultas Q1 a Q4**
![Consultas](02_actions_consultas.png)

**Objetos creados**
![Objetos](03_actions_objetos.png)

**Pruebas T1 a T10**
![Pruebas](04_actions_pruebas.png)

## Relación con los agentes inteligentes
El Agente de Planeación de Demanda para el MRP necesita saber cuánto se espera
demandar de cada artículo. La consulta Q2 entrega esa demanda a partir de las
previsiones aprobadas y vigentes:

```sql
SELECT item_code, SUM(forecast_qty) AS demanda_prevista
FROM v_demand_forecasts_current
WHERE period_start >= DATE '2026-12-01'
  AND period_end   <= DATE '2027-01-31'
GROUP BY item_code;
```

**Decisión soportada:** con esa demanda, el agente la compara contra inventario y lead
time de proveedores, y recomienda comprar, comprar con urgencia o escalar. Los mismos
datos se modelan como grafo en el Knowledge Graph del agente (Neo4j).
