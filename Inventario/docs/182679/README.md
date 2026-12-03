# Tipos, Unidades de Medida y Maestro de Artículos — 182679

- **Alumno:** Alejandro Domínguez Castro
- **Matrícula:** 182679
- **Módulo:** Inventario (secciones 0, 1 y 2 del esquema `erp`, prueba PU03)

## Qué incluye esta parte

### `Inventario/tablas_item_182679.sql`

- **Sección 0:** ENUMs compartidos por todo el módulo: `costing_method`, `warehouse_type`, `inv_doc_type`, `inv_doc_status`, `order_status`, `serial_status`.
- **Sección 1:** `uom_group` (grupo con unidad base) y `uom_conversion` (PK compuesta, para que la misma unidad pueda tener factores distintos en grupos distintos). La unidad base queda ligada con una FK diferida.
- **Sección 2:** `item`, el maestro de artículos y fuente única para ID01. Define:
  - comportamiento: de venta, de compra, de inventario;
  - trazabilidad: por lote o por serie, nunca ambas;
  - método de costeo y costos;
  - grupo de UoM.

### `Inventario/funciones_uom_182679.sql`

| Objeto | Regla |
|---|---|
| `fn_convert_uom(item, qty, de, a)` | **PU03:** conversión exacta pasando por la unidad base (`InvalidUoM` si la unidad no es del grupo) |
| `trg_uom_group_base` | Al crear un grupo, su unidad base entra con factor 1 |
| `trg_uom_group_immutable` | La unidad base no se cambia |
| `trg_uom_conversion_guard` | La unidad base vale siempre 1 y no se borra |
| `trg_item_guard` | Los artículos no se borran (se desactivan), y con movimientos no se puede cambiar lote/serie ni grupo de UoM |
| `fn_attach_uom_guard` / `trg_validate_line_uom` | La unidad de cada línea de documento debe pertenecer al grupo del artículo |

`Inventario/consultas_item_182679.sql` y `Inventario/graph/consultas_cypher_182679.cypher` contienen las consultas del catálogo: comportamiento, trazabilidad, calidad de datos, equivalencias y PU03.

## Cambios en la integración final

- **Nombres:** se alinearon al esquema que usan las secciones 3 a 9, el procedimiento de contabilización (182134) y la valuación (181884):

  | Antes | Ahora |
  |---|---|
  | `codigo` | `item_code` |
  | `udm` / `udm_conversiones` | `uom_group` / `uom_conversion` |
  | `metodo_contable` | `costing_method` |
  | `es_por_lotes` | `batch_managed` |

  También los valores de los ENUM (`NORMAL`, `PUBLICADO`, `EN_STOCK`, …).
- **UNIQUE global:** se quitó el `UNIQUE` sobre el código de unidad, que impedía tener `CAJA` en dos grupos.
- **Bug:** se corrigió el marcador `@@LINE_UOM@@` en `fn_trg_validate_line_uom`, que impedía crear la función.

## Pruebas

En `Inventario/tests/test_requerimientos_inventario.py`:
- PU03: 2.5 CAJA = 25.000000 PZA, 7 PZA = 0.700000 CAJA, unidad ajena → `InvalidUoM`;
- entrada en cajas guardada en piezas;
- bloqueo de cambios con movimientos y de borrado.
