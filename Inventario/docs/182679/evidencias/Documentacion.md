# Modelo de Inventarios ERP — Matrícula 182679

**Autor:** Alejandro Dominguez · **Rama:** `feature/182679` · **PR:** `[Entrega Final] 182679 - Modelo de Inventarios`

Secciones 0, 1 y 2 del esquema ERP: tipos enumerados compartidos, grupos de unidades de medida (`udm`, `udm_conversiones`) y maestro de artículos (`item`), más la función de conversión exacta `fn_convert_uom`, los triggers de integridad y las vistas de consulta.

## Estructura de entregables

| Entregable | Archivo |
|---|---|
| Scripts SQL | `Inventario/tablas_item_182679.sql` (tablas y ENUM), `Inventario/funciones_uom_182679.sql` (función y triggers), `Inventario/vistas_item_182679.sql` (vistas), `Inventario/datos_prueba_182679.sql` (datos de ejemplo) |
| Consultas SQL | `Inventario/queries/consultas_item_182679.sql` |
| Consultas Cypher | `Inventario/queries/consultas_cypher_182679.cypher` |
| Pruebas (pytest + psycopg) | `Inventario/tests/182679/` (`conftest.py`, `test_uom_item_182679.py`, `requirements_182679.txt`) |
| CI (GitHub Actions) | `.github/workflows/ci-inventario-182679.yml` |
| Modelo ER y diccionarios | `docs/182679/modelo_er.md` |
| Evidencias | `docs/182679/evidencias.md` + `docs/182679/evidencias/` |
| Commits y flujo de entrega | `docs/182679/COMMITS.md` |
| Issue individual | Plan de trabajo publicado como Issue (su número va en `Closes #`) |
| Pull Request | `docs/182679/PULL_REQUEST.md` |

## Cómo ejecutar

Orden obligatorio de los scripts: tablas → funciones → vistas.

```bash
createdb erp
psql erp -v ON_ERROR_STOP=1 -f Inventario/tablas_item_182679.sql
psql erp -v ON_ERROR_STOP=1 -f Inventario/funciones_uom_182679.sql
psql erp -v ON_ERROR_STOP=1 -f Inventario/vistas_item_182679.sql
psql erp -f Inventario/datos_prueba_182679.sql          # opcional

pip install pytest "psycopg[binary]"      # o: pip install -r <ruta>/requirements_182679.txt
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
pytest Inventario/tests/182679 -v
```
Requiere PostgreSQL 13 o superior (`trim_scale`). Las pruebas crean y eliminan el schema `erp_test_182679`; no tocan tus tablas. El `conftest.py` localiza los `.sql` subiendo carpetas, por lo que funciona sin importar dónde se coloque la carpeta de pruebas, y falla con un mensaje claro si los scripts cargados no crean `udm`, `udm_conversiones`, `item` y `fn_convert_uom`.

## Estado de validación

| Concepto | Estado |
|---|---|
| Última ejecución real en GitHub Actions | **24 passed** (conversión, unidades ajenas, restricciones de `item`, triggers, bloqueo por movimientos, validación de líneas, vistas y consultas esperadas) |

## Mapeo plan de trabajo → implementación

| Compromiso | Dónde |
|---|---|
| ENUMs compartidos | `tablas_item_182679.sql` §0 |
| `udm`, `udm_conversiones`, `CHECK (factor_a_base > 0)` | §1 |
| `unidad_base` ligada a `udm_conversiones` | FK compuesta diferida `fk_udm_unidad_base` |
| Trigger: `unidad_base` entra con factor 1 | `trg_udm_base` |
| `item` con `chk_item_tracking`, `chk_item_no_es_ambos`, costos ≥ 0 | §2 |
| `fn_convert_uom(...) RETURNS NUMERIC(19,6)`, `InvalidUoM` | `funciones_uom_182679.sql` |
| `uom_code` válido en `inventory_doc_line` | `fn_trg_validate_line_uom` + `fn_attach_uom_guard` |
| No cambiar lotes/serie/grupo con movimientos | `trg_item_guard` + `fn_item_has_movements` |
| No borrar artículos, solo `activo = FALSE` | `trg_item_guard` (DELETE) |
| Consultas esperadas (SQL y Cypher) | `queries/` y vistas `v_item_activos`, `v_item_equivalencias`, `v_calidad_datos_item` |

## Criterios de aceptación

- [x] Modelo implementado (`tablas_item_182679.sql`, `funciones_uom_182679.sql`, `vistas_item_182679.sql`)
- [x] `fn_convert_uom` funcional y sin pérdida de decimales (PU03 verificada en CI: 21 passed)
- [x] Pruebas documentadas con la versión final de 24 pruebas (ejecutar CI y completar `evidencias.md`)
- [x] Evidencias adjuntas en `docs/182679/evidencias/` (artifact del CI + capturas)
- [x] Issue individual creado con el plan de trabajo
