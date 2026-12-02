# Módulo de Base de Datos: Control de Envíos, Pruebas de Entrega (POD) y Cumplimiento OTIF

- **Alumna:** Sandra Elizabeth Puente Niño
- **Matrícula:** `177886`
- **Materia:** Base de Datos
- **Tema General:** Recibos y Entregas
- **Issue Asociado:** `#394`

---

## 1. Descripción del Componente

Componente de base de datos políglota (**PostgreSQL**, **Neo4j** y **MongoDB**) que gestiona guías de embarque, eventos de seguimiento en tránsito, Pruebas de Entrega (**POD**), cálculo automático del indicador **OTIF** (*On-Time In-Full*) y generación automática de incidencias ante retrasos SLA o faltantes de bultos.

## 2. Modelo Entidad-Relación (PostgreSQL)

```mermaid
erDiagram
    transportistas_177886 ||--o{ guias_embarque_177886 : "opera"
    transportistas_177886 ||--o{ incidencias_entrega_177886 : "acumula"
    zonas_entrega_177886 ||--o{ guias_embarque_177886 : "recibe"
    guias_embarque_177886 ||--o{ eventos_transito_177886 : "registra"
    guias_embarque_177886 ||--o| pruebas_entrega_pod_177886 : "se_confirma_con"
    guias_embarque_177886 ||--o{ incidencias_entrega_177886 : "genera"

    transportistas_177886 {
        int transportista_id PK
        varchar codigo UK
        varchar nombre
        varchar tipo_servicio
        boolean activo
    }
    zonas_entrega_177886 {
        int zona_id PK
        varchar codigo_zona UK
        varchar nombre
        int sla_horas_max
    }
    guias_embarque_177886 {
        int guia_id PK
        varchar folio_guia UK
        varchar folio_entrega_ref
        varchar cliente
        int transportista_id FK
        int zona_id FK
        int bultos_enviados
        timestamptz fecha_despacho
        timestamptz fecha_compromiso
        varchar estatus
    }
    eventos_transito_177886 {
        int evento_id PK
        int guia_id FK
        varchar ubicacion
        varchar tipo_evento
        timestamptz fecha_evento
        text observaciones
    }
    pruebas_entrega_pod_177886 {
        int pod_id PK
        int guia_id FK,UK
        varchar receptor_nombre
        int bultos_recibidos
        timestamptz fecha_entrega_real
        boolean cumplio_tiempo
        boolean cumplio_completo
        boolean es_otif
    }
    incidencias_entrega_177886 {
        int incidencia_id PK
        varchar folio_incidencia UK
        int guia_id FK
        int transportista_id FK
        varchar tipo_incidencia
        int bultos_faltantes
        varchar estatus
        timestamptz fecha_registro
    }
```

## 3. Objetos Implementados

- **Tablas (6):** `transportistas_177886`, `zonas_entrega_177886`, `guias_embarque_177886`, `eventos_transito_177886`, `pruebas_entrega_pod_177886`, `incidencias_entrega_177886`.
- **Vistas (2):**
  - `vw_ranking_otif_transportistas_177886`: calcula entregas a tiempo, entregas completas, porcentaje OTIF y total de incidencias por transportista.
  - `vw_guias_riesgo_sla_177886`: lista guías `EN_TRANSITO` con horas restantes y clasificación de riesgo (`VENCIDO`, `PROXIMO_A_VENCER`, `EN_TIEMPO`).
- **Índices (4):** `idx_guias_transportista_zona_177886`, `idx_guias_estatus_compromiso_177886`, `idx_eventos_guia_fecha_177886`, `idx_incidencias_estatus_177886`.
- **Triggers (2):**
  - `trg_validar_evento_transito_177886`: bloquea nuevos eventos sobre guías ya `ENTREGADA` o `CANCELADA`.
  - `trg_validar_pod_177886`: bloquea el registro de POD sobre guías `CANCELADA` o cuando `bultos_recibidos > bultos_enviados`.
- **Procedimiento Almacenado (1):** `sp_registrar_pod(guia_id, receptor, bultos_recibidos, fecha_entrega_real)` — evalúa puntualidad, completitud y OTIF, actualiza la guía (`ENTREGADA` o `CON_INCIDENCIA`) y crea automáticamente la incidencia en `incidencias_entrega_177886` cuando `es_otif = FALSE`.
- **Knowledge Graph (Neo4j):** Nodos `Transportista`, `ZonaEntrega`, `GuiaEmbarque`, `PruebaEntregaPOD` e `IncidenciaEntrega` (etiquetados con `proyecto: '177886'`) sincronizados vía `db_pipeline_177886.py` y consultados en `neo4j_177886.cypher`.
- **Evidencias Documentales (MongoDB):** Colección `evidencias_pod_177886` con firma digital simulada, sello de recepción, evaluación OTIF y detalle de incidencias en JSON.

## 4. Relación con el Agente Inteligente (`#395`)

| Fuente de Datos | Consulta / Objeto | Decisión Soportada en `DeliverySLAAgent` |
|---|---|---|
| PostgreSQL | `SELECT * FROM vw_guias_riesgo_sla_177886` | Detecta guías con SLA vencido o próximas a vencer (≤ 12h) para escalar alertas. |
| PostgreSQL | `incidencias_entrega_177886` (`estatus = 'ABIERTA'`) | Planifica reenvíos compensatorios exactos cuando existen `bultos_faltantes > 0`. |
| Neo4j | `neo4j_177886.cypher` (Consulta #3 por zona) | Selecciona al transportista con mejor tasa OTIF y menos incidencias para cada zona. |
| MongoDB | `evidencias_pod_177886` | Respalda la auditoría documental de entregas y discrepancias de bultos. |

## 5. Archivos y Ejecución (vía GitHub Actions o entorno con servicios activos)

- `schema_177886.sql` — DDL completo (tablas, vistas, índices, triggers y procedimiento).
- `seed_177886.sql` — Datos semilla y ejecución de `sp_registrar_pod`.
- `consultas_177886.sql` — Consultas analíticas SQL.
- `neo4j_177886.cypher` — Consultas Cypher de trazabilidad y ranking OTIF por zona.
- `db_pipeline_177886.py` — Carga y sincronización automática PostgreSQL → Neo4j → MongoDB.

```bash
python Recibos_y_entregas/177886_pod_otif/db_pipeline_177886.py
pytest -vv Recibos_y_entregas/177886_agente_sla_otif/test_proyecto_177886.py
```
