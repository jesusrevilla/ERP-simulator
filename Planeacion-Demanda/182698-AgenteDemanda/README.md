# Agente de Planeación de Demanda para el MRP - 182698

Agente que convierte las previsiones de demanda en recomendaciones de compra para el
MRP de TechAssembly S.A. (producto: Gaming PC). Issue: #343

## Problema que resuelve
El MRP necesita saber cuánto se va a demandar de cada producto para calcular qué
componentes comprar y cuándo. Sin considerar de forma automática la demanda prevista,
el inventario y el lead time del proveedor aparecen faltantes de componentes o
sobrestock.

## Qué hace el agente
1. Lee las previsiones de demanda (`cantidad`, `dias_hasta_necesidad`).
2. Las convierte en necesidades de componentes usando la BOM del Gaming PC.
3. Compara contra inventario disponible (stock + en tránsito) y lead time del proveedor.
4. Aplica reglas de un sistema experto y emite una recomendación por componente.

### Reglas del sistema experto
| Condición | Estado | Acción |
|---|---|---|
| necesidad + stock de seguridad > disponible | FALTANTE | COMPRAR la diferencia |
| FALTANTE y el lead time es mayor a los días disponibles | FALTANTE | COMPRA URGENTE y se escala |
| FALTANTE y la cantidad supera la capacidad de abasto | FALTANTE | COMPRAR y se escala |
| disponible > 2 × necesidad | SOBRESTOCK | NO COMPRAR |
| en otro caso | OK | MANTENER |

## Archivos
| Archivo | Descripción |
|---|---|
| `agente_demanda_mrp.py` | Agente y reglas de decisión (Python) |
| `test_agente_demanda_mrp.py` | 10 pruebas unitarias |
| `grafo_demanda.cypher` | Knowledge Graph en Neo4j y consultas Cypher Q1 a Q3 |
| `cargar_grafo.py` | Carga el grafo en Neo4j y valida las consultas |
| `.github/workflows/agente_demanda_182698.yml` | Workflow de GitHub Actions del agente |
| `Neo4j_tutorial/182698/` | Tutorial de Neo4j de DataCamp y su workflow |

## Knowledge Graph (Neo4j)
Nodos: `Producto`, `Componente`, `Proveedor`, `Pronostico`.
Relaciones: `(Producto)-[:REQUIERE]->(Componente)`,
`(Componente)-[:SUMINISTRADO_POR]->(Proveedor)`,
`(Pronostico)-[:PRONOSTICA_DEMANDA_DE]->(Producto)`.

| Consulta | Qué responde |
|---|---|
| Q1 | Necesidad vs inventario por componente |
| Q2 | Componentes en riesgo: hay faltante y el lead time no alcanza |
| Q3 | A qué proveedor pedirle y cuántas unidades |

## Resultado con los datos de ejemplo (100 Gaming PC en 30 días)
| Componente | Estado | Acción | Cantidad |
|---|---|---|---|
| Graphics Card RTX | FALTANTE | COMPRA URGENTE (se escala) | 80 |
| CPU Ryzen 7 | FALTANTE | COMPRAR | 50 |
| Power Supply 750W | FALTANTE | COMPRAR | 40 |
| RAM 16GB DDR5 | SOBRESTOCK | NO COMPRAR | 0 |
| Motherboard B650 | OK | MANTENER | 0 |
| SSD 1TB NVMe | OK | MANTENER | 0 |

Las consultas Cypher Q1, Q2 y Q3 devuelven los mismos valores (80, 50 y 40 unidades).

## Cómo ejecutarlo
```bash
python agente_demanda_mrp.py
python -m unittest discover -s . -p "test_*.py" -v
```
Para el grafo se necesita una instancia de Neo4j (variables `NEO4J_URI`,
`NEO4J_USERNAME`, `NEO4J_PASSWORD`) y `python cargar_grafo.py`.
El workflow de GitHub Actions ejecuta todo esto automáticamente con Neo4j en un contenedor.

## Evidencias
**GitHub Actions - agente (pruebas, agente y grafo validados)**
![Actions agente](01_actions_agente.png)

**GitHub Actions - tutorial de Neo4j**
![Actions tutorial](02_actions_tutorial.png)

**Tutorial de DataCamp en Google Colab con AuraDB**
![Ingesta](03_colab_ingesta.png)
![Consultas](04_colab_consultas.png)

**Grafo del agente en AuraDB**
![Grafo del agente](05_colab_grafo_demanda.png)
![Instancia Aura](06_aura_instancia.png)
![Grafo visual](07_aura_grafo_visual.png)

## Relación con el proyecto
El agente toma las previsiones de demanda y las convierte en alertas y recomendaciones
de compra para el MRP. En la parte de Bases de Datos se diseña la tabla
`demand_forecasts`, que será la fuente de esas previsiones. Las decisiones del agente
(comprar, compra urgente, escalar) pueden pasar a aprobación como recomendaciones de compra.
