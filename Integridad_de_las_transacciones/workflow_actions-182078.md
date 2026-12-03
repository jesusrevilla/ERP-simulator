# Workflow de GitHub Actions — Integridad Transaccional (`-182078`)

**Autoría:** `182078`  
**Archivo ejecutable de GitHub Actions:** `.github/workflows/integridad_transaccional-182078.yml`

> **Nota técnica:** Para que GitHub muestre el botón **"Ejecutar workflow" (*Run workflow*)** en la pestaña **Actions**, la definición ejecutable debe residir como archivo `.yml` dentro de `.github/workflows/` con el disparador `on: workflow_dispatch:`. Este documento `.md` acompaña y documenta dicho workflow.

---

## 1. Cómo ejecutar las pruebas desde GitHub Actions

1. Sube los cambios de tu rama al repositorio en GitHub (`git push`).
2. Abre el repositorio en GitHub y entra a la pestaña **Actions**.
3. En el menú izquierdo selecciona el workflow **`182078 - Integridad Transaccional y Agentes IA (Pruebas)`**.
4. Haz clic en el botón **"Run workflow" / "Ejecutar workflow"**, elige tu rama (`featured/182078`), deja activadas las opciones deseadas y confirma con **"Run workflow"**.

---

## 2. Parámetros del botón "Ejecutar workflow" (`workflow_dispatch`)

| Parámetro | Tipo | Valor por defecto | Descripción |
| :--- | :--- | :---: | :--- |
| `ejecutar_demo` | `boolean` | `true` | Ejecuta la demostración end-to-end de los 8 Agentes IA (`coordinador_integridad-182078.py --demo`). |
| `validar_postgresql` | `boolean` | `true` | Levanta un contenedor `postgres:16`, aplica `schema_integridad_postgres-182078.sql` y verifica triggers `RF-03` y el procedimiento `sp_reservar_stock_optimista` (`RF-02`). |
| `ejecutar_regresion_repo` | `boolean` | `true` | Ejecuta las suites offline preexistentes del repositorio (`tests/test_erp_comercial_cristian.py` y `Business-Partners/CristianGodinez/tests`) para verificar cero regresiones. |

---

## 3. Flujo de Ejecución del Pipeline

```mermaid
flowchart TD
    Btn["Botón Ejecutar workflow (workflow_dispatch)"] --> Checkout["Checkout repo + Python 3.12 + pytest / psycopg2"]
    Checkout --> SQLiteDDL["Validar DDL y 6 triggers SQLite"]
    SQLiteDDL --> PgDDL["Validar DDL, RF-03 y SP RF-02 en PostgreSQL 16"]
    PgDDL --> Demo["Ejecutar coordinador_integridad-182078.py --demo"]
    Demo --> PytestNew["pytest tests/test_integridad_transaccional-182078.py (20 pruebas: TU-01..05, TF-01..03, 8 Agentes, RNF-01)"]
    PytestNew --> UnittestCheck["Verificación cruzada con python -m unittest"]
    UnittestCheck --> Regresion["Pruebas offline preexistentes del repositorio (65 pruebas)"]
    Regresion --> Summary["Resumen visual en GITHUB_STEP_SUMMARY + artefacto XML"]
```
