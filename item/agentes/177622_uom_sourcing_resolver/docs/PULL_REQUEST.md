# Resumen

Implementación del **Agente 5: UoM & Sourcing Parameter Resolver** para el área de *Item Master Data*. El agente tiene dos sub-agentes:

- **Conversor de grupos UoM:** modela las unidades como un grafo de equivalencias en Neo4j. Busca la ruta de conversión con **BFS** (menos saltos) y **A\*** (menor error de redondeo, con heurística admisible). Bloquea conversiones entre dimensiones incompatibles o no autorizadas.
- **Selector de proveedor preferente y MOQ:** asigna proveedor y cantidad de compra a cada artículo bajo su punto de reorden. Usa **Greedy Best-First** con **MRV** dinámico, restricciones C1–C4 (estatus, Lead Time, conversión, capacidad) y ajuste a MOQ y múltiplo de compra.

Closes #381

# Actividades Realizadas

- **Investigación:** análisis del maestro de artículos, grupos de UoM y parámetros de compra; selección de BFS, A*, Greedy y MRV (parciales 1 y 2).
- **Diseño:** modelo del Knowledge Graph (`Unit`, `CONVERTS_TO`, `Item`, `Vendor`, `SUPPLIED_BY`), reglas del sistema experto (R1–R4), heurísticas y propuesta de esquema (`Dimension`, `ConversionFactor`, `Item_Vendor_Params`). Ver `docs/diseno.md`.
- **Implementación:** paquete Python `uom_sourcing`, scripts Cypher (esquema, carga y 10 consultas), CLI y escritura de decisiones en Neo4j (`:AgentDecision`, `:PurchaseRecommendation`).
- **Pruebas:** 29 pruebas unitarias con pytest y 1 de integración contra Neo4j, más el workflow de GitHub Actions con servicio `neo4j:5-community`.

# Evidencias

- `item/agentes/177622_uom_sourcing_resolver/evidencias/reporte_json.md`: reporte completo de ejecución
- `evidencias/pytest_local.txt`: resultado de las pruebas
- `evidencias/convert_bfs_REQ02.json` vs `convert_astar_REQ02.json`: comparación BFS vs A*
- GitHub Actions → *Agente 5 - UoM & Sourcing Resolver (177622)*: Job Summary y artefactos `evidencias-json-177622` y `evidencias-neo4j-177622` (incluye `consultas_neo4j.md`)

Resultado con los datos semilla:

| Acción | Cantidad |
|---|---|
| APROBACION_AUTOMATICA | 3 |
| RECOMENDACION | 3 |
| ESCALAMIENTO | 1 |
| BLOQUEO | 2 |
| ALERTA | 4 |

Ejemplo BFS vs A* (500 g → oz): BFS usa el factor redondeado `G→OZ` y obtiene 17.637. A* elige `G→KG→LB→OZ`, que es exacta, y obtiene 17.636981.

# Resultado Obtenido

Se aporta al proyecto un agente autónomo que:

1. Elimina conversiones manuales y errores de redondeo en recepciones, ventas y cotizaciones.
2. Protege la integridad del maestro: no permite conversiones entre dimensiones sin una equivalencia autorizada.
3. Automatiza la selección del proveedor y la cantidad de compra. Respeta estatus, Lead Time, MOQ y múltiplos, aprueba automáticamente los casos seguros y escala los que no tienen solución.
4. Deja trazabilidad de cada decisión en el Knowledge Graph y se ejecuta de forma cíclica con GitHub Actions.
5. Propone mejoras concretas al esquema de datos (`Dimension`, `ConversionFactor`, `Item_Vendor_Params`).
