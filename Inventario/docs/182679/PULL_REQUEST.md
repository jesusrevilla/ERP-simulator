# Resumen

Catálogo maestro de artículos (`item`) y grupos de unidades de medida (`udm`, `udm_conversiones`) como fuente única y validada para el módulo de Inventarios, junto con la función `fn_convert_uom`, que convierte cantidades sin pérdida de decimales (PU03). Incluye los ENUM compartidos, triggers de integridad (unidad base, bloqueo de banderas de trazabilidad tras el primer movimiento, artículos que no se borran), vistas, consultas SQL/Cypher, pruebas automatizadas y CI.

Closes #254

---

# Actividades Realizadas

- **Análisis:** comparación de `tablas_item_182679.sql` con las secciones 0–2 del schema completo, integración de los ENUM y revisión de compatibilidad con las tablas que dependen de `item` (ID01). Supuestos documentados en `Inventario/docs/182679/README.md`.
- **Diseño:** diagrama ER y diccionario de ENUM y de datos (`Inventario/docs/182679/modelo_er.md`).
- **Implementación:** `tablas_item_182679.sql`, `funciones_uom_182679.sql`, `vistas_item_182679.sql`, `datos_prueba_182679.sql`.
- **Pruebas:** 24 pruebas pytest + psycopg (`Inventario/tests/182679/`), ejecutadas en GitHub Actions (`.github/workflows/ci-inventario-182679.yml`) contra PostgreSQL 16.
- **Documentación:** README técnico, ER, diccionarios y evidencias en `Inventario/docs/182679/`.

---

# Objetos Implementados

## Tablas
- `udm` — grupo de unidades de medida y su `unidad_base`
- `udm_conversiones` — unidades del grupo y `factor_a_base` (NUMERIC, `> 0`)
- `item` — maestro de artículos (comportamiento, trazabilidad, costeo, `udm_id`, `activo`)
- ENUM: `metodo_contable`, `warehouse_type`, `inv_doc_type`, `inv_doc_status`, `order_status`, `serial_status`

## Vistas
- `v_item_activos` — artículos activos con comportamiento, trazabilidad y UoM base
- `v_item_equivalencias` — equivalencias por artículo (`1 CAJA = 50 PZA`)
- `v_calidad_datos_item` — ESTANDAR sin costo, grupos sin conversiones, grupos sin artículos

## Procedimientos
Funciones PL/pgSQL:
- `fn_convert_uom(p_item_code, p_qty, p_from_uom, p_to_uom) RETURNS NUMERIC(19,6)` — conversión exacta vía unidad base; `InvalidUoM` si la unidad no pertenece al grupo
- `fn_item_has_movements(p_item_code)` — indica si el artículo ya tiene movimientos
- `fn_attach_uom_guard(p_table regclass)` — engancha la validación de UoM a una tabla de líneas
- Funciones de trigger: `fn_trg_udm_base`, `fn_trg_udm_immutable`, `fn_trg_udm_conversiones_guard`, `fn_trg_item_guard`, `fn_trg_validate_line_uom`

## Índices
- PK: `udm(udm_id)`, `udm_conversiones(udm_id, udm_codigo)`, `item(codigo)`
- UNIQUE: `udm(name)`, `udm_conversiones(udm_codigo)`
- `idx_item_udm` sobre `item(udm_id)`
- `idx_item_activo` parcial sobre `item(activo) WHERE activo`

## Triggers
| Trigger | Tabla | Efecto |
|---|---|---|
| `trg_udm_base` | `udm` (AFTER INSERT) | Inserta la `unidad_base` en `udm_conversiones` con factor 1 |
| `trg_udm_immutable` | `udm` (BEFORE UPDATE) | `unidad_base` y `udm_id` inmutables |
| `trg_udm_conversiones_guard` | `udm_conversiones` | La unidad base vale 1 y no se borra ni se renombra |
| `trg_item_guard` | `item` (BEFORE UPDATE/DELETE) | Bloquea cambios de `es_por_lotes`, `es_por_serie`, `udm_id` con movimientos; impide borrar y cambiar `codigo` |
| `trg_validate_line_uom` | `inventory_doc_line` (si existe) | `uom_code` debe pertenecer al grupo del artículo |

Restricciones relevantes: `chk_item_tracking`, `chk_item_no_es_ambos`, CHECK de costos `>= 0`, `fk_udm_unidad_base` (FK compuesta diferida).

---

# Consultas SQL

Archivo completo: `Inventario/queries/consultas_item_182679.sql`

```sql
-- Artículos activos por comportamiento
SELECT codigo, descripcion, es_de_venta, es_de_compra, es_inventario FROM v_item_activos;

-- Artículos gestionados por lote o serie
SELECT codigo, trazabilidad FROM v_item_activos WHERE trazabilidad <> 'NINGUNA';

-- Calidad de datos
SELECT * FROM v_calidad_datos_item;

-- Tabla de equivalencias de un artículo
SELECT equivalencia FROM v_item_equivalencias WHERE codigo = 'A1' ORDER BY factor_a_base DESC;

-- Conversión (PU03)
SELECT fn_convert_uom('A1', 2.5, 'CAJA', 'PZA');   -- 125.000000
SELECT fn_convert_uom('A1', 7,   'PZA',  'CAJA');  -- 0.140000
```

---

# Consultas Cypher

Archivo completo: `Inventario/queries/consultas_cypher_182679.cypher` (carga del grafo, artículos por comportamiento y trazabilidad, calidad de datos, equivalencias y conversión vía unidad base).

```cypher
MATCH (:Item {codigo: 'A1'})-[:USA_GRUPO]->(g:UomGroup)-[:BASE]->(b:Uom),
      (g)-[c:CONVIERTE]->(u:Uom)
RETURN '1 ' + u.code + ' = ' + toString(c.factor_a_base) + ' ' + b.code AS equivalencia
ORDER BY c.factor_a_base DESC;
```

---

# Evidencias

Carpeta: `Inventario/docs/182679/evidencias/`

- ☐ Captura de `pytest -v` con las 24 pruebas en verde
- ☐ Captura del workflow de GitHub Actions en verde
- ☐ Resultado de PU03 (`125.000000` y `0.140000`) y del error `InvalidUoM`
- ☐ Resultado del rechazo al cambiar `es_por_lotes` con movimientos
- ☐ Resultado de las consultas SQL
- ☐ Diagrama ER (`modelo_er.md`)

---

# Relación con el Proyecto

`item`, `udm` y `udm_conversiones` son la base de la que dependen lote, serial, stock, líneas de OC/PV, `inventory_doc_line`, `cost_layer`, precios y descuentos (ID01). Para los agentes inteligentes del ERP aportan:

- **Agente de abastecimiento:** compara lo comprado en cajas con lo vendido en piezas llamando a `fn_convert_uom`, con resultado exacto, en lugar de calcular fuera de la base de datos. Es también la base de `inventory_doc_line.qty_base`.
- **Agentes de disponibilidad (ATP) y valuación:** leen `v_item_activos` para saber qué artículos son de inventario, cuáles se gestionan por lote o serie (RN02) y con qué método se costean.
- **Agentes de calidad de datos:** `v_calidad_datos_item` entrega los hallazgos listos para corregir.
- **Knowledge Graph (Neo4j):** el modelo `Item → UomGroup → Uom` permite a los agentes explorar equivalencias y qué artículos comparten unidades.
- **Integridad:** si un agente intenta usar una unidad ajena al artículo, la BD lo rechaza con `InvalidUoM` en vez de aceptar un dato incorrecto.
