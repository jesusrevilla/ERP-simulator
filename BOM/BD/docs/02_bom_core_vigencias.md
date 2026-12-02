# Documentación Técnica: Estructura Relacional BOM, Ciclo de Vida y Vigencias Temporales

- **Matrícula:** 185003
- **Rama:** `feature/185003`
- **Archivo principal:** `BOM/BD/02_bom_core_vigencias.sql`
- **Archivo de pruebas:** `BOM/BD/tests/02_test_bom_core_vigencias.sql`
- **Dependencia directa:** `01_catalogos_maestros.sql` (Integrante 1: `articulos`, `unidades_medida` y funciones de validación de dominio).

---

## 1. Modelo Entidad-Relación (E-R)

```mermaid
erDiagram
    unidades_medida ||--o{ articulos : "uom_base_id"
    unidades_medida ||--o{ bom_cabecera : "uom_id"
    unidades_medida ||--o{ bom_detalle : "uom_id"
    articulos ||--o{ bom_cabecera : "parent_sku"
    articulos ||--o{ bom_detalle : "component_sku"
    bom_cabecera ||--o{ bom_detalle : "bom_id"

    articulos {
        varchar sku PK
        varchar descripcion
        varchar tipo_item
        varchar uom_base_id FK
        boolean es_discreto
        numeric costo_estandar
    }

    bom_cabecera {
        bigint bom_id PK
        varchar parent_sku FK
        varchar version_codigo
        numeric cantidad_base
        varchar uom_id FK
        varchar estado
        timestamptz fecha_inicio
        timestamptz fecha_fin
        varchar usuario_creacion
        varchar usuario_aprobacion
        int version_concurrencia
    }

    bom_detalle {
        bigint linea_id PK
        bigint bom_id FK
        varchar component_sku FK
        numeric cantidad
        varchar uom_id FK
        numeric scrap_merma
        varchar notas_posicion
    }
```

---

## 2. Diagrama de Estados (Ciclo de Vida BOM)

Controlado mediante el trigger `trg_check_transicion_estado_bom` (RN05 / RN-07) y la restricción temporal `no_traslape_versiones_activas` (`EXCLUDE USING gist`):

```mermaid
stateDiagram-v2
    [*] --> BORRADOR : Creación / fn_clonar_bom()
    BORRADOR --> ACTIVO : Aprobación (requiere >= 1 componente y sin traslape GiST)
    ACTIVO --> INACTIVO : Suspensión temporal
    ACTIVO --> OBSOLETO : Retiro definitivo
    INACTIVO --> ACTIVO : Reactivación (sin traslape GiST)
    INACTIVO --> OBSOLETO : Retiro definitivo
    OBSOLETO --> [*] : Estado terminal (inmutable)
```

---

## 3. Objetos Implementados

- **Tablas:** `bom_cabecera` (con exclusión temporal `btree_gist`) y `bom_detalle`.
- **Índices:** `idx_bom_cabecera_vigencia`, `idx_bom_cabecera_borradores`, `idx_bom_detalle_cabecera`, `idx_bom_detalle_componente`.
- **Triggers:** `trg_check_cabecera_bom`, `trg_check_transicion_estado_bom`, `trg_check_detalle_bom`.
- **Funciones:** `fn_clonar_bom(...)` y `fn_obtener_bom_vigente(...)`.
- **Vistas:** `vw_bom_vigentes_actuales`, `vw_historial_versiones_bom`, `vw_borradores_pendientes_bom`.

---

## 4. Relación con los Agentes Inteligentes del ERP

### 4.1 Selección Determinista de Versión Vigente para Explosión MRP
- **Componente:** Estructura Relacional BOM, Ciclo de Vida y Vigencias Temporales (`bom_cabecera`, `bom_detalle` y restricción `btree_gist`).
- **Consulta SQL:**
```sql
SELECT *
FROM fn_obtener_bom_vigente('PC001', '2026-11-29 12:00:00+00');
```
- **Decisión Soportada:** Permitir que el agente inteligente (`BOMGraphExplosionAgent`) seleccione de forma determinista la **única versión `ACTIVO`** válida para una fecha de demanda específica, evitando explosiones MRP con recetas obsoletas o traslapadas antes de generar órdenes de producción o compra.

### 4.2 Validación de Borradores Antes de Liberación a Producción
- **Componente:** Control de Ciclo de Vida y Vistas de Revisión de Ingeniería (`vw_borradores_pendientes_bom`).
- **Consulta SQL:**
```sql
SELECT bom_id, parent_sku, version_codigo, estado_revision
FROM vw_borradores_pendientes_bom
WHERE estado_revision = 'SIN_COMPONENTES';
```
- **Decisión Soportada:** Detectar listas de materiales incompletas y alertar al área de ingeniería, impidiendo que el agente libere estructuras vacías hacia el flujo productivo.

### 4.3 Versionamiento Seguro ante Cambios de Ingeniería o Desabasto
- **Componente:** Inmutabilidad Estructural y Clonación Atómica (`fn_clonar_bom`).
- **Consulta SQL:**
```sql
SELECT fn_clonar_bom(1, 'v2.1-DRAFT', 'agente_mrp', 'Clonación preventiva por sustitución de componente');
```
- **Decisión Soportada:** Permitir que un agente cree automáticamente un nuevo `BORRADOR` editable ante desabasto crítico o sustitución de componentes sin alterar la estructura activa que ya está en uso en planta.