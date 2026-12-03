# Agente 5: UoM & Sourcing Parameter Resolver

**Proyecto:** Agentes Inteligentes para ERP · Área *Item Master Data* (TechAssembly S.A.)
**Alumno:** Francisco Javier Cruz Juárez · **Matrícula:** 177622 · **Rama:** `feature/177622`

El agente cumple dos funciones:

1. **Convierte unidades de medida** entre compra, inventario y venta (tarimas, cajas, piezas, gramos, onzas, bobinas, metros). Busca la cadena de equivalencias en un grafo y bloquea conversiones entre dimensiones incompatibles.
2. **Selecciona el proveedor y la cantidad de compra** de cada artículo que necesita reabasto. Respeta el estatus del proveedor, el Lead Time, el MOQ y el múltiplo de compra.

| Sub-agente | Algoritmos |
|---|---|
| Conversor de grupos UoM | **BFS** (menos saltos) y **A\*** (menor error de redondeo) |
| Selector de proveedor preferente y MOQ | **Greedy Best-First** con heurística **MRV** + restricciones (CSP) |

El diseño completo (PEAS, reglas, heurísticas, esquema y BPMN) está en [`docs/diseno.md`](docs/diseno.md).

---

## Estructura

```
item/agentes/177622_uom_sourcing_resolver/
├── data/seed.json               # Datos sintéticos: unidades, equivalencias, artículos, proveedores
├── cypher/
│   ├── 01_schema.cypher         # Restricciones e índices
│   ├── 02_seed.cypher           # Carga del Knowledge Graph (generado desde seed.json)
│   └── 03_consultas.cypher      # 10 consultas del agente (BFS en Cypher, MRV, alertas...)
├── uom_sourcing/
│   ├── models.py                # Entidades del ERP
│   ├── repository.py            # Fuente JSON y Neo4j (lectura + escritura de decisiones)
│   ├── uom_converter.py         # Sub-agente 1: BFS / A* + reglas R1–R4
│   ├── sourcing_selector.py     # Sub-agente 2: MRV + Greedy + restricciones C1–C4
│   ├── agent.py                 # Ciclo percibir → razonar → actuar
│   └── cli.py                   # Línea de comandos y reportes
├── scripts/
│   ├── generar_seed_cypher.py   # seed.json → 02_seed.cypher
│   └── ejecutar_consultas.py    # Ejecuta 03_consultas.cypher y guarda la evidencia
├── tests/                       # 30 pruebas (pytest), 1 de integración con Neo4j
├── evidencias/                  # Salidas de ejecución
└── docs/diseno.md
```

El workflow está en `.github/workflows/item_agente_uom_177622.yml`, en la raíz del repositorio.

## Ejecución local

```bash
cd item/agentes/177622_uom_sourcing_resolver
pip install -r requirements.txt

# 1) Pruebas
python -m pytest -v

# 2) Agente completo con datos locales
python -m uom_sourcing run --source json

# 3) Conversión puntual (A* por defecto, o --method bfs)
python -m uom_sourcing convert --item RAM-DDR5-16 --qty 3 --from TARIMA --to PZA
```

### Con Neo4j

```bash
docker run -d --name neo4j-177622 -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password123 neo4j:5-community

export NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j NEO4J_PASSWORD=password123
python -m uom_sourcing run --source neo4j --seed --reset --write-back
python scripts/ejecutar_consultas.py
```

También puedes pegar `cypher/01_schema.cypher`, `02_seed.cypher` y las consultas de `03_consultas.cypher` en Neo4j Browser (http://localhost:7474).

## GitHub Actions

El workflow `Agente 5 - UoM & Sourcing Resolver (177622)` se ejecuta en `push` a `feature/177622`, en Pull Requests, manualmente (`workflow_dispatch`) y de forma cíclica (lunes a viernes, 07:17 hora del centro de México). Tiene dos jobs:

1. **Pruebas unitarias (modo JSON):** pytest + ejecución del agente.
2. **Agente sobre Neo4j:** levanta `neo4j:5-community` como servicio, carga el grafo, ejecuta el agente con `--write-back`, corre las 10 consultas Cypher y la prueba de integración (JSON y Neo4j deben dar el mismo resultado).

Los reportes se publican en el *Job Summary* y como artefactos descargables (`evidencias-json-177622`, `evidencias-neo4j-177622`).

## Resultado de la ejecución (datos semilla)

| Acción | Cantidad | Ejemplo |
|---|---|---|
| APROBACION_AUTOMATICA | 3 | CPU-R7-7700: 5 cajas a Ingram Micro (sobrecompra 4.2 %) |
| RECOMENDACION | 3 | MB-B650: 8 cajas a CT Internacional (el preferente está bloqueado) |
| ESCALAMIENTO | 1 | GPU-RTX4060: proveedor bloqueado y el alternativo excede el Lead Time |
| BLOQUEO | 2 | REQ-04: piezas → kg (dimensión incompatible) |
| ALERTA | 4 | Equivalencia no autorizada, cantidad no entera, preferentes bloqueados |

El detalle completo está en [`evidencias/reporte_json.md`](evidencias/reporte_json.md).
