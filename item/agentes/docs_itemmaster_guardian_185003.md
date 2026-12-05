# Documentación Técnica: ItemMaster Guardian & Inventory Optimizer

* **Matrícula:** 185003
* **Módulo / Tema Asignado:** Item Master (Inteligencia Artificial)
* **Issue Asociado:** `#211`
* **Rama de Desarrollo:** `feature/185003`

---

## 1. Descripción y Arquitectura del Agente

**ItemMaster Guardian & Inventory Optimizer** es un agente híbrido autónomo diseñado para operar sobre el catálogo maestro de artículos (*Item Master*) y las estructuras de materiales (*BOM*) de la línea de ensamble de PCs Gaming. Su arquitectura se divide en dos sub-agentes:

1. **Sub-agente Supervisor de Estructuras (Simbólico-Lógico):** Valida reglas de negocio booleanas sobre el estado de los SKUs (`Activo`, `Obsoleto`, `Bloqueado`), impide movimientos con inventario negativo y protege la integridad referencial del grafo BOM evitando ciclos infinitos o bajas de componentes con dependencias activas.
2. **Sub-agente Optimizador de Umbrales de Stock:** Evalúa el consumo diario, el *Safety Stock* y el *Lead Time* de los proveedores para calibrar automáticamente los puntos de alerta temprana y anticiparse a rupturas de inventario.

---

## 2. Algoritmos de Inteligencia Artificial Aplicados

| Algoritmo | Función en el Agente | Implementación |
| :--- | :--- | :--- |
| **Model Checking (Lógica Proposicional)** | Evalúa la fórmula `Existe(sku) ∧ Activo(sku) ∧ ¬InventarioNegativo(sku, qty)` para autorizar o bloquear transacciones. | `validar_transaccion_model_checking()` |
| **Búsqueda en Profundidad (DFS)** | Realiza rastreo inverso (*Where-Used*) para detectar padres/abuelos antes de dar de baja un SKU y verifica que el BOM sea un Grafo Acíclico Dirigido (DAG). | `rastrear_dependencias_dfs()` y `detectar_ciclos_dfs()` |
| **Búsqueda Local (Hill Climbing)** | Ajusta incrementalmente el umbral de alerta temprana minimizando la distancia al objetivo óptimo (`SafetyStock + ConsumoDiario * LeadTime`) con penalización por debajo del límite seguro. | `optimizar_umbral_hill_climbing()` |

---

## 3. Propuesta de Mejora al Esquema JSON

Se propone incorporar explícitamente la propiedad **`UmbralAlertaTemprana`** (*EarlyWarningThreshold*) en el esquema de cada artículo del *Item Master*. Esto permite disparar alertas preventivas de reabastecimiento antes de consumir el *Safety Stock* o provocar bloqueos por inventario negativo:

```json
{
  "sku": "CPU-RYZEN-7",
  "nombre": "CPU Ryzen 7",
  "estado": "Activo",
  "stockActual": 11,
  "safetyStock": 8,
  "UmbralAlertaTemprana": 14,
  "leadTimeDias": 7,
  "consumoDiario": 2
}
```

---

## 4. Integración con Neo4j y Consultas Cypher

El archivo `item/agentes/itemmaster_guardian_185003.cypher` construye el grafo de conocimiento de la Gaming PC y ejecuta cuatro validaciones clave en Neo4j:
* **Carga de nodos y relaciones `[:REQUIRES]`** con la propiedad `umbralAlertaTemprana`.
* **Detección de ciclos (DAG):** `MATCH path = (n:ItemSKU)-[:REQUIRES*]->(n) RETURN path`.
* **Rastreo de dependencias (*Where-Used*):** Identifica todos los ensambles afectados antes de modificar o dar de baja un componente.
* **Auditoría de estados y alertas:** Detecta SKUs no activos referenciados en BOMs activos y lista artículos cuyo `stockActual <= umbralAlertaTemprana`.

---

## 5. Evidencias de Ejecución y Pruebas

### Ejecución del Agente (`python item/agentes/itemmaster_guardian_185003.py`)

```text
======================================================================
 ITEMMASTER GUARDIAN & INVENTORY OPTIMIZER (Matrícula: 185003)
======================================================================
SKU             | Estado     | Stock  | Safety | UmbralAlerta
----------------------------------------------------------------------
GAMING-PC-01    | Activo     | 12     | 5      | 10          
MB-B650         | Activo     | 18     | 10     | 15          
CPU-RYZEN-7     | Activo     | 11     | 8      | 14          
RAM-16GB-DDR5   | Activo     | 25     | 10     | 18          
SSD-1TB-NVME    | Activo     | 9      | 8      | 12          
PSU-750W        | Obsoleto   | 4      | 5      | 10          
GPU-RTX         | Bloqueado  | 2      | 5      | 10          
======================================================================

--- FASE 1: MODEL CHECKING (Lógica Proposicional) ---
[OK] Movimiento válido para MB-B650. Stock restante: 16.
[OK + ALERTA TEMPRANA] Movimiento permitido para CPU-RYZEN-7. Stock restante (9) <= UmbralAlertaTemprana (14).
[BLOQUEO LÓGICO] Movimiento rechazado para PSU-750W: estado='Obsoleto' (debe ser 'Activo').
[BLOQUEO LÓGICO] Movimiento rechazado para GPU-RTX: estado='Bloqueado' (debe ser 'Activo'), inventario negativo (stock=2, salida=5).

--- FASE 2: BÚSQUEDA EN PROFUNDIDAD (DFS) E INTEGRIDAD BOM ---
[BLOQUEO BAJA] No se puede eliminar CPU-RYZEN-7. Dependencias activas (DFS): ['MB-B650', 'GAMING-PC-01']
[OK BAJA] GAMING-PC-01 no tiene padres dependientes. Baja segura.
[OK DAG] Estructura BOM libre de ciclos infinitos.

--- FASE 3: OPTIMIZACIÓN DE UMBRALES (HILL CLIMBING + LEAD TIME) ---
[OPTIMIZADO] MB-B650: Umbral ajustado de 15 -> 25 (LeadTime=5d, Consumo=3/d, Safety=10).
[OPTIMIZADO] CPU-RYZEN-7: Umbral ajustado de 14 -> 22 (LeadTime=7d, Consumo=2/d, Safety=8).
[OPTIMIZADO] SSD-1TB-NVME: Umbral ajustado de 12 -> 20 (LeadTime=6d, Consumo=2/d, Safety=8).
```

### Suite de Pruebas Unitarias (`pytest -v item/agentes/test_itemmaster_guardian_185003.py`)

```text
test_itemmaster_guardian_185003.py::test_transaccion_valida_sku_activo PASSED           [ 12%]
test_itemmaster_guardian_185003.py::test_transaccion_dispara_alerta_temprana PASSED     [ 25%]
test_itemmaster_guardian_185003.py::test_bloqueo_sku_obsoleto PASSED                    [ 37%]
test_itemmaster_guardian_185003.py::test_bloqueo_inventario_negativo PASSED             [ 50%]
test_itemmaster_guardian_185003.py::test_dfs_rastrea_dependencias_padre_y_abuelo PASSED [ 62%]
test_itemmaster_guardian_185003.py::test_dfs_baja_segura_sin_padres PASSED              [ 75%]
test_itemmaster_guardian_185003.py::test_dfs_detecta_ciclo_infinito PASSED              [ 87%]
test_itemmaster_guardian_185003.py::test_hill_climbing_calibra_umbral_con_lead_time PASSED [100%]

8 passed in 0.06s
```

---

## 6. Ejecución Automatizada (GitHub Actions)

El flujo `.github/workflows/itemmaster_guardian_185003.yml` levanta de forma independiente un contenedor de **Neo4j 5.26**, ejecuta todas las consultas de `itemmaster_guardian_185003.cypher`, corre el agente en modo conectado a Neo4j y valida las 8 pruebas unitarias con `pytest`.