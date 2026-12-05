# Documentación Técnica: Validación DAG, Where-Used y Knowledge Graph del BOM

- **Matrícula:** 185019
- **Rama:** `feature/185019`
- **Issue:** #295
- **Archivo SQL principal:** `BOM/BD/03_dag_validation_where_used.sql`
- **Archivo Cypher:** `BOM/BD/bom_knowledge_graph.cypher`
- **Script de sincronización:** `BOM/BD/sync_bom_graph.py`
- **Archivo de pruebas:** `BOM/BD/tests/03_test_dag_where_used.sql`
- **Dependencias directas:** `01_catalogos_maestros.sql` (Issue 1) y `02_bom_core_vigencias.sql` (Issue 2).

---

## 1. Modelo Estructural y de Grafo

```mermaid
flowchart LR
    PT["(:Articulo:ProductoTerminado)"] -->|":TIENE_VERSION"| V["(:VersionBOM)"]
    PT -->|":ENSAMBLA_CON {cantidad, scrap_merma, uom, version}"| SE["(:Articulo:Subensamble)"]
    SE -->|":ENSAMBLA_CON {cantidad, scrap_merma, uom, version}"| MP["(:Articulo:MateriaPrima)"]
```

- **En PostgreSQL:** El trigger de restricción `trg_validar_linea_y_ciclo_dag` (`fn_validar_linea_y_ciclo_dag`) recorre de forma recursiva (`WITH RECURSIVE`) las relaciones padre-componente sobre `bom_cabecera` y `bom_detalle` para impedir ciclos directos e indirectos (RN03 / RN-13). La función `fn_bom_where_used` resuelve la implosión ascendente desde un componente hacia subensambles y productos terminados (RF03 / RN-12).
- **En Neo4j:** Se modelan nodos `:Articulo` (etiquetados también como `:ProductoTerminado`, `:Subensamble` o `:MateriaPrima`) y `:VersionBOM`, vinculados mediante `:TIENE_VERSION` y `:ENSAMBLA_CON`.

---

## 2. Objetos y Artefactos Implementados

- **Función y trigger PostgreSQL:** `fn_validar_linea_y_ciclo_dag()` y `trg_validar_linea_y_ciclo_dag` sobre `bom_detalle`.
- **Función de implosión ascendente:** `fn_bom_where_used(p_component_sku, p_solo_activos)`.
- **Consultas y restricciones Cypher (`bom_knowledge_graph.cypher`):** unicidad de `sku` y `bom_id`, detección de ciclos, explosión con merma acumulada y recorrido *Where-Used*.
- **Sincronización (`sync_bom_graph.py`):** extracción desde PostgreSQL (`psycopg`) y carga idempotente con `MERGE` en Neo4j (`neo4j` driver).

---

## 3. Relación con los Agentes Inteligentes del ERP

### 3.1 Prevención de Ciclos en Explosiones Estructurales (`BOMGraphExplosionAgent`)
- **Componente:** `trg_validar_linea_y_ciclo_dag` / `fn_validar_linea_y_ciclo_dag()` y consulta Cypher de auditoría de ciclos.
- **Consulta / Validación:** Bloqueo automático (`Error RN-13`) en `bom_detalle` y auditoría de rutas cerradas en Neo4j.
- **Decisión Soportada:** Garantizar que el agente de explosión estructural recorra un grafo acíclico dirigido finito y determinista, evitando bucles infinitos o fallos en cálculos MRP.

### 3.2 Análisis de Impacto ante Desabasto de Componentes (`Where-Used`)
- **Componente:** `fn_bom_where_used(...)` y consulta Cypher de implosión ascendente.
- **Consulta SQL:**
```sql
SELECT *
FROM fn_bom_where_used('GPU001', FALSE);
```
- **Decisión Soportada:** Identificar en qué subensambles, productos terminados y versiones BOM impacta el faltante o retraso de un componente para priorizar compras, reasignaciones o alertas de producción.
