# Evidencias — 182679

## 1. Resultado real registrado

Ejecución en GitHub Actions (PostgreSQL 16, Python 3.12, pytest 9.2):

```
collected 24 items
... 24 passed in 0.30s
```
Archivo: `Inventario/docs/182679/evidencias/salida_pytest.txt` y `resultados_pytest.xml` (artifact `evidencias-182679`).

## 2. Capturas de los Workflows, vistas y consultas

Worflow 1
![Evidencia workflow 1](Workflow-funcionando.PNG)
Workflow 2
![Evidencia workflow 2](Workflow-funcionando-2.PNG)
Workflow 3
![Evidencia workflow 3](Historial-de-workflows-ejecutados-correctamente.PNG)


Consultas
![Evidencia consultas](Consultas.png)
Vista 1
![Evidencia vista1](vista1.png)
Vista 2
![Evidencia vista2](vista2.png)
Vista 3
![Evidencia vista3](vista3.png)

## 3. Matriz de pruebas

| Caso (plan de trabajo) | Prueba | Esperado | CI con 21 pruebas | CI con 24 pruebas |
|---|---|---|---|---|
| PU03: 2.5 CAJA → PZA | `test_pu03_caja_a_pza` | `125.000000` | ✅ passed | ☐ |
| PU03: 7 PZA → CAJA | `test_pu03_pza_a_caja` | `0.140000` | ✅ passed | ☐ |
| Sin pérdida de decimales | `test_sin_perdida_de_decimales` | exacto a 6 decimales | ✅ passed | ☐ |
| Misma unidad / minúsculas | `test_misma_unidad_y_minusculas` | resultado idéntico | ✅ passed | ☐ |
| Unidad ajena al grupo | `test_unidad_ajena_al_grupo` | `InvalidUoM` | ✅ passed | ☐ |
| Artículo inexistente / args nulos | `test_articulo_inexistente`, `test_argumentos_nulos` | `ItemNotFound`, `InvalidArgument` | ✅ passed | ☐ |
| Base con factor 1 al crear grupo | `test_unidad_base_se_inserta_con_factor_1` | fila base, factor 1 | ✅ passed | ☐ |
| Base protegida e inmutable | `test_unidad_base_protegida` | `BaseUoMProtected`, `BaseUoMFactorInvalid`, `BaseUoMImmutable` | ✅ passed | ☐ |
| Factor positivo | `test_factor_debe_ser_positivo` | CHECK `> 0` | ✅ passed | ☐ |
| CHECK de `item` | `test_checks_de_item` | `chk_item_tracking`, `chk_item_no_es_ambos`, costos ≥ 0 | ✅ passed | ☐ |
| FK de `item` a `udm` | `test_item_requiere_grupo_valido` | `item_udm_id_fkey` (23503) | ✅ passed (versión débil) | ☐ |
| Artículos no se borran / código inmutable | `test_articulos_no_se_borran_se_desactivan`, `test_codigo_inmutable` | `ItemNotDeletable`, `ItemCodeImmutable` | ✅ passed | ☐ |
| Cambiar `es_por_lotes` con movimientos | `test_con_movimientos_se_bloquean_banderas_y_grupo` | `ItemLockedByMovements` | ✅ passed | ☐ |
| Sin movimientos se pueden cambiar | `test_sin_movimientos_se_pueden_cambiar_banderas` | permitido | ✅ passed | ☐ |
| UoM válida / ajena en línea de documento | `test_linea_con_unidad_del_grupo`, `test_linea_con_unidad_ajena_se_rechaza` | permitido / `InvalidUoM` | ✅ passed | ☐ |
| Consultas esperadas | `test_tabla_de_equivalencias`, `test_calidad_estandar_sin_costo` | filas esperadas | ✅ passed | ☐ |
| Vistas | `test_vista_equivalencias`, `test_vista_activos_y_trazabilidad`, `test_vista_calidad_de_datos` | filas esperadas | — (no existían) | ☐ |

## 4. Capturas / adjuntos

- [ ] Workflow de GitHub Actions en verde (versión final)
- [ ] Salida de `pytest -v` (versión final)
- [ ] Resultado de las consultas SQL y de las vistas
- [ ] Diagrama ER renderizado (de `modelo_er.md`)
