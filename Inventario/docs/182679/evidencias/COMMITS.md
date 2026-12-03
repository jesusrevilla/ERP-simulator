# Commits y flujo de entrega — 182679

Flujo esperado: Fork → rama `feature/182679` → Issue → diseño → implementación → pruebas → commits → Pull Request → integración.

Repositorio: `https://github.com/jesusrevilla/ERP-simulator` · Autor: Alex001584 (Alejandro Dominguez, 182679)

## 1. Historial real de commits (de más antiguo a más reciente)

| # | Commit | Mensaje | Qué hizo |
|---|---|---|---|
| 1 | [`5aaa195`](https://github.com/jesusrevilla/ERP-simulator/commit/5aaa1954b0bc5a39e2e4cb0a947a784400222569) | `feat(database): agregadas las vistas de items` | Agrega `Inventario/vistas_item_182679.sql` |
| 2 | [`12da316`](https://github.com/jesusrevilla/ERP-simulator/commit/12da3169bcb1295cf37a2f22b2442094dfebb67a) | `feat(database): insertados las pruebas y el yaml para la construccion` | Primera versión de las pruebas (conversiones e items) y del workflow |
| 3 | [`9fdccde`](https://github.com/jesusrevilla/ERP-simulator/commit/9fdccdeaaca1a107141a871df131ee7a298a8b59) | `test(db): correccion de error de ubicacion del archivo` | Corrige la ubicación de un archivo |
| 4 | [`7e93b0e`](https://github.com/jesusrevilla/ERP-simulator/commit/7e93b0e9cfa9723faac25cf58baeca2fef444133) | `test(database): Segundo pase de solucion de errores, se mueve los requirements a la ruta correcta` | `requirements_182679.txt` → `Inventario/tests/182679/` |
| 5 | [`92d25d1`](https://github.com/jesusrevilla/ERP-simulator/commit/92d25d113003c7b2e67a3774437767a621c0f502) | `test(database): tercera correccion de ubicacion de los requirements en el workflow` | Ajusta `ci-inventario-182679.yml` |
| 6 | [`97c4b78`](https://github.com/jesusrevilla/ERP-simulator/commit/97c4b7823a6b3ae42fb6aee932d4fd8320e5e42b) | `test(database): limpieza final y organizacion de los archivos del workflow` | Reorganiza `conftest.py`, `requirements_182679.txt` y el archivo de pruebas |
| 7 | [`67b2d3a`](https://github.com/jesusrevilla/ERP-simulator/commit/67b2d3a0f727a9c020a364ba999acf8c243da250) | `test(database): correccion del workflow reflejando los cambios de archivos del commit anterior` | Ajusta el workflow |
| 8 | [`43fd4ee`](https://github.com/jesusrevilla/ERP-simulator/commit/43fd4ee1fc442e0b84c56c0a5bca36ad65ffa9c2) | `test(database): Workflow funcionando correctamente, asignando los test.` | El workflow ejecuta las pruebas |
| 9 | [`f0568c6`](https://github.com/jesusrevilla/ERP-simulator/commit/f0568c63e568fee382a8fc852efa97d26203f0c3) | `test(database): primer test final, corriendo primera prueba` | Primera ejecución real |
| 10 | [`5bacd3e`](https://github.com/jesusrevilla/ERP-simulator/commit/5bacd3e5cabb2a50438b4364119bcab1297eae54) | `test(database): primera prueba falla porque el nombre del archivo sql es incorrecto; corrigiendo` | `tests/182679/conftest.py`: nombre de archivo SQL |
| 11 | [`8cd45a2`](https://github.com/jesusrevilla/ERP-simulator/commit/8cd45a2eb0872ef3216c41bebcfd462fc9cec397) | `test(database): el workflow crea un schema vacio, arreglando el conftest para revisar errores` | `conftest.py`: diagnóstico de carga |
| 12 | [`194cce6`](https://github.com/jesusrevilla/ERP-simulator/commit/194cce6b26de4b0a192fff40e8f46394ed8742a7) | `test(database): se logro encontrar el error, un error al momento de escribir tablas en el sql de funciones` | `funciones_uom_182679.sql`: corrige nombres de tablas |
| 13 | [`e0e35ab`](https://github.com/jesusrevilla/ERP-simulator/commit/e0e35abf70f2599971e78d340e18c81a7b4255bc) | `test(database): Surgen mas errores de dedo en los archivos que se deben corregir despues de las pruebas` | Corrige `funciones_uom_182679.sql`, `tablas_item_182679.sql` y `conftest.py` |
| 14 | [`cc612c5`](https://github.com/jesusrevilla/ERP-simulator/commit/cc612c59ed6526391f1735f03318d4ddc51ece12) | `test(database): ya funciona todo correctamente, agregando los test para las vistas` | Agrega las pruebas de las vistas |

Ejecución verificada en CI antes del commit 14 (sin pruebas de vistas): **21 passed**. La ejecución con el commit 14 debe confirmarse en la pestaña Actions.

> Los commits de creación de `tablas_item_182679.sql` y `funciones_uom_182679.sql` son anteriores a esta lista. Agrégalos a la tabla (hash y mensaje) si quieres que el documento muestre el historial completo.

## 2. Equivalencia con el plan de trabajo

| Commit previsto en el plan | Cubierto por |
|---|---|
| `feat(database): align item master and uom tables with erp schema` | Commit de `tablas_item_182679.sql` (anterior a la lista) y correcciones del #13 |
| `feat(sql): add exact uom conversion function` | `funciones_uom_182679.sql` (`fn_convert_uom`) y correcciones #12–#13 |
| `feat(sql): lock item tracking flags after first movement` | Mismo archivo (`fn_item_has_movements`, `trg_item_guard`) |
| `test(database): validate uom conversion and item rules` | Commits #2–#14 (pruebas y CI) |
| Vistas (entregable "Scripts SQL") | Commit #1 |

# Evidencias commit
![Evidencia](commits.png)