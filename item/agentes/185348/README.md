# ItemMaster Guardian & Inventory Optimizer — 185348

Agente inteligente del **Maestro de Artículos (Item Master Data)** del ERP-Simulator. Es el "Agente 2" de `item/Agentes Item.txt`. Tiene dos sub-agentes:

- **Supervisor de Estructuras** (simbólico-lógico): una base de conocimiento en lógica proposicional decide, por *model checking*:
  - si un artículo puede comprarse, producirse, moverse, usarse en una BOM, activarse u obsoletarse;
  - con un DFS sobre la lista de materiales, si hay dependencias directas o indirectas y dependencias circulares.
- **Optimizador de Umbrales** (búsqueda local):
  - calibra el **punto de reorden** y el **umbral de alerta temprana** (`EarlyWarningThreshold`) de cada artículo con Hill Climbing, usando el lead time del proveedor aprobado;
  - genera alertas antes de que el inventario llegue a cero.

## Qué cubre

| Fuente | Requerimiento | Implementación |
|---|---|---|
| `Agentes Item.txt` · Supervisor | Ningún artículo inactivo u obsoleto en movimientos nuevos; sin dependencias circulares | Reglas `PuedeEntrada` / `PuedeSalida` / `PuedeTransferencia` / `PuedeUsarEnBOM`, DFS `would_create_cycle` y trigger `fn_bom_no_cycles` |
| `Agentes Item.txt` · Algoritmos | Model Checking en lógica proposicional sobre Activo / Obsoleto / Bloqueado | `itemmaster_guardian/logic.py` (TT-ENTAILS con poda) y `kb.py` |
| `Agentes Item.txt` · Algoritmos | DFS de dependencias antes de modificar o dar de baja | `bom.py` (`where_used`, `explode`, `cycles`) |
| `Agentes Item.txt` · Optimizador | Hill Climbing con lead time para umbrales de alerta | `optimizer.py` |
| `Agentes Item.txt` · mejora de esquema | `UmbralAlertaTemprana` (EarlyWarningThreshold) | `sql/01_extension_guardian_185348.sql` |
| `item_master_events_182239.json` · EVT-402 | `ItemObsoletedEvent` bloquea compras y producción | `cambiar_estado` + reglas `PuedeComprar` / `PuedeProducir` |
| `item_master_events_182239.json` · EVT-301 | `BOMAttachedToItemEvent` | `vincular_bom` |
| `item_master_events_182239.json` · EVT-403 | `ApprovedSupplierLinkedEvent` actualiza el punto de reorden | `vincular_proveedor` → re-optimiza |
| `item-master.mmd` (BPMN) | Entrada / Salida / Transferencia, "Cero Inventario Negativo", "Validar Almacén Destino Activo", Fin Procesado / Rechazado | `validar_movimiento` (ejecución atómica con ROLLBACK) |
| Feedback del equipo (182239, 182068, 179804) | Catálogo de almacenes, `CHECK (Quantity > 0)`, BOM recursiva, auditoría de cambios | Extensión del esquema |

**En qué se diferencia de otras propuestas del repo:**
- **178823 (SKU Sentinel)** valida la calidad de los *datos* de un SKU al darlo de alta. Este agente controla el *ciclo de vida, las estructuras y los umbrales* de artículos ya existentes.
- **185003** propuso por escrito un agente con este nombre, pero su implementación (`item_agent_guardian_185003.yml`) es un cargador de BOM con CSP. Aquí se implementan model checking, DFS y Hill Climbing sobre `Item_Master`.

## Base de conocimiento

**Hechos** (se leen del ERP para cada consulta):
- estado: `Activo`, `Obsoleto`, `EnDesarrollo`, `Suspendido`;
- `BloqueoCalidad`;
- abastecimiento: `EsComprado`, `EsFabricado`, `ProveedorAprobado`;
- BOM: `TieneBOM`, `ComponentesActivos`, `UsadoEnBOMActiva` (los tres calculados por DFS), `TieneSustituto`;
- movimiento: `StockSuficiente`, `OrigenActivo`, `DestinoActivo`.

**Axiomas:**
- exactamente un estado de ciclo de vida;
- `EsComprado ↔ ¬EsFabricado`;
- `Bloqueado ↔ Obsoleto ∨ Suspendido ∨ BloqueoCalidad`.

**Reglas de acción:**

| Acción | ↔ condiciones |
|---|---|
| PuedeComprar | (Activo ∨ EnDesarrollo) ∧ ¬Bloqueado ∧ EsComprado ∧ ProveedorAprobado |
| PuedeProducir | Activo ∧ ¬Bloqueado ∧ EsFabricado ∧ TieneBOM ∧ ComponentesActivos |
| PuedeSalida | Activo ∧ ¬Bloqueado ∧ StockSuficiente |
| PuedeEntrada | (Activo ∨ EnDesarrollo) ∧ ¬Bloqueado ∧ DestinoActivo |
| PuedeTransferencia | Activo ∧ ¬Bloqueado ∧ StockSuficiente ∧ OrigenActivo ∧ DestinoActivo |
| PuedeUsarEnBOM | (Activo ∨ EnDesarrollo) ∧ ¬Bloqueado |
| PuedeObsoletar | (Activo ∨ Suspendido) ∧ (¬UsadoEnBOMActiva ∨ TieneSustituto) |
| PuedeActivar | (EnDesarrollo ∨ Suspendido) ∧ ¬BloqueoCalidad ∧ (EsComprado → ProveedorAprobado) ∧ (EsFabricado → TieneBOM ∧ ComponentesActivos) |
| PuedeSuspender | Activo |

Para cada consulta el agente comprueba `KB ∧ hechos ⊨ acción` enumerando modelos. Las ramas donde la KB ya es falsa se podan, así que se revisan unos 7–11 modelos por consulta.
- Si **no** se deduce la acción, el agente toma el modelo que sí satisface la KB y lista qué condiciones de la regla son falsas: esa es la explicación del rechazo.
- Si la KB no tiene ningún modelo, el estado del artículo es inconsistente y se reporta como tal.

## DFS sobre la BOM

| Función | Uso |
|---|---|
| `explode(sku)` / `requirements(sku, n)` | Explosión de materiales con cantidades acumuladas (órdenes de producción) |
| `where_used(sku)` | Ensambles que usan el artículo, directo o indirecto, con nivel y camino (antes de obsoletar) |
| `would_create_cycle(padre, comp)` | ¿Existe un camino comp →* padre? Si sí, la liga nueva cerraría un ciclo |
| `cycles()` | DFS con colores blanco / gris / negro para encontrar ciclos existentes |

Con Neo4j activo, la BOM se publica como `(:Item)-[:HAS_COMPONENT {qty}]->(:Item)` y el *where-used* del DFS se compara contra la consulta Cypher equivalente.

## Hill Climbing con lead time

1. Se reproduce el consumo diario real de 120 días con una política (s, Q):
   - s = punto de reorden;
   - Q = lote económico (EOQ), nunca menor al mínimo del proveedor;
   - cada pedido llega `LeadTimeDays` después.
2. Costo simulado = mantener (25 % anual) + faltantes (50 % del costo por pieza) + pedir ($500 por pedido).
3. Estado = ReorderPoint. Dominio factible = [SafetyStock, SafetyStock + 2 × demanda máxima en el lead time]. Vecinos = s ± 1 y s ± paso.
4. Descenso más pronunciado hasta un óptimo local; la trayectoria completa queda en la evidencia.
5. `EarlyWarningThreshold = s + demanda promedio × ⌈LeadTime / 2⌉`. La BD exige `EWT > ROP ≥ SafetyStock`.

Con los datos semilla:
- GPU-RTX (lead time 21 días) pasa de ROP 8 y fill rate 36.5 % a ROP 35 y fill rate 100 %.
- Si NVIDIA amplía el lead time a 28 días, el agente re-optimiza a ROP 44.

## Monitoreo

Niveles, del más leve al más grave: `ALERTA_TEMPRANA` (≤ EWT) → `PUNTO_REORDEN` (≤ ROP) → `BAJO_SAFETY_STOCK` (≤ SS) → `CERO_CRITICO`.

Cada alerta incluye la acción sugerida: proveedor, lead time, fecha estimada de llegada y días de cobertura. Las alertas se guardan en `Guardian_Alert` y se cierran solas cuando el nivel se normaliza.

## Estructura

```
item/agentes/185348/
├── itemmaster_guardian/
│   ├── agent.py         # movimientos, órdenes, ciclo de vida, BOM, proveedor, optimizar, monitorear, auditar
│   ├── logic.py         # lógica proposicional + TT-ENTAILS
│   ├── kb.py            # base de conocimiento (hechos, axiomas, reglas)
│   ├── bom.py           # DFS sobre la BOM
│   ├── optimizer.py     # simulación (s, Q) + Hill Climbing
│   ├── repositories.py  # PostgreSQL, Neo4j, MongoDB
│   └── __main__.py      # línea de comandos
├── sql/                 # extensión del esquema, datos semilla, consultas
├── cypher/              # consultas Cypher de la BOM
├── mongo/               # consultas sobre la bitácora (.js y .py)
├── scripts/crear_bd_185348.sh
├── tests/               # 36 pruebas (unitarias + integración con PostgreSQL)
└── evidencias/
```

## Cómo ejecutarlo

```bash
cd item/agentes/185348
pip install -r requirements.txt
export PGHOST=localhost PGUSER=postgres PGPASSWORD=postgres
export PG_DSN="host=localhost dbname=erp_item_185348 user=postgres password=postgres"
bash scripts/crear_bd_185348.sh

python -m pytest -v tests
python -m itemmaster_guardian demo            # escenarios completos -> evidencias/demo_185348.md
python -m itemmaster_guardian reglas          # imprime la base de conocimiento
python -m itemmaster_guardian movimiento SALIDA GPU-RTX 3 --origen ALM-PROD --ejecutar
python -m itemmaster_guardian estado MB-B650 Obsoleto "fin de vida"
python -m itemmaster_guardian optimizar GPU-RTX
python -m itemmaster_guardian monitorear

# Opcional: NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD y MONGO_URI
```

`demo` espera una base recién creada, porque ejecuta movimientos y cambios de estado.

## Evidencias

| Archivo | Contenido |
|---|---|
| `evidencias/demo_185348.md` / `.json` | 7 movimientos, 4 órdenes, 3 ligas BOM, 6 cambios de estado, optimización de 8 artículos, cambio de proveedor, monitoreo y auditoría |
| `evidencias/pytest_185348.txt` | 36 pruebas en verde |
| `evidencias/postgres_185348.txt` | Salida de `sql/03_consultas_guardian_185348.sql` |
| `evidencias/decisiones_185348.jsonl` | Bitácora de decisiones (cuando no hay MongoDB) |

El workflow `.github/workflows/agente_itemmaster_guardian_185348.yml` corre el agente con PostgreSQL 16, Neo4j 5 y MongoDB 7. Verifica el where-used y la explosión con Cypher, y consulta la bitácora en MongoDB. Las evidencias se descargan en el artifact `evidencias-itemmaster-guardian-185348`.
