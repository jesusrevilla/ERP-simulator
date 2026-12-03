# Información del Alumno

Matrícula: 177622
Nombre: Francisco Javier Cruz Juárez
Tema Asignado: Item Master Data (Maestro de Artículos e Inventarios), Agente 5

# Nombre del Agente

**UoM & Sourcing Parameter Resolver** (Resolutor de Unidades de Medida y Parámetros de Abastecimiento)

# Problema que Resolverá

En el maestro de artículos de TechAssembly S.A., cada componente se maneja en unidades distintas para compra, inventario y venta (tarimas, cajas, piezas, gramos, onzas, bobinas, metros). Hoy esto causa tres problemas:

- Las conversiones se hacen a mano o con factores redondeados heredados (ej. 1 g = 0.035274 oz), lo que acumula error en recepciones y cotizaciones.
- Nada impide convertir entre dimensiones incompatibles (ej. piezas → kilogramos) sin una equivalencia autorizada.
- La selección del proveedor ignora sus parámetros logísticos (Proveedor Preferente, Lead Time, MOQ y múltiplo de compra) y su estatus. Así se generan órdenes a socios bloqueados o con sobrecompras innecesarias.

# Objetivo del Agente

Automatizar dos tareas:

1. **Conversión exacta entre unidades compatibles.** Se modelan las unidades como un grafo de equivalencias y se busca la ruta de conversión con BFS (menos saltos) y A* (menor error de redondeo). Las conversiones entre dimensiones no autorizadas se bloquean.
2. **Selección del proveedor óptimo y la cantidad de compra** de cada artículo bajo su punto de reorden. Se descartan proveedores bloqueados o fuera de Lead Time, se ajusta la cantidad a MOQ y múltiplo, y se prioriza con Greedy Best-First + MRV.

Resultado esperado: alertas, bloqueos, recomendaciones de compra, aprobaciones automáticas y escalamientos, registrados en el Knowledge Graph de Neo4j.

# Entradas del Agente

- Catálogo de unidades de medida con su dimensión (Masa, Longitud, UnidadConteo)
- Equivalencias globales y propias de cada artículo (factor, exacta, autorizada)
- Datos ERP del maestro de artículos (Item_Master): unidad de inventario, existencia, punto de reorden, stock máximo, Lead Time máximo
- Proveedores: estatus (Activo/Bloqueado) y capacidad de órdenes
- Item_Vendor_Params: proveedor preferente, Lead Time, unidad de compra, MOQ, múltiplo de compra, costo
- Solicitudes de conversión generadas por recepciones, ventas y cotizaciones

# Decisiones o Acciones del Agente

- **Bloqueos:** conversiones entre dimensiones incompatibles o con equivalencias no autorizadas
- **Alertas:** proveedor preferente bloqueado, conversión aproximada, cantidad no entera de empaques, sobrecompra mayor al 50 % por MOQ
- **Recomendaciones:** proveedor y cantidad a pedir cuando no aplica la aprobación automática
- **Aprobaciones automáticas:** proveedor preferente, conversión exacta y sobrecompra ≤ 20 %
- **Escalamiento de incidencias:** artículos sin ningún proveedor válido (a Gerencia de Compras)
- **Registro en el grafo:** nodos `:AgentDecision` y `:PurchaseRecommendation` vinculados al artículo y al proveedor

# Tecnologías a Utilizar

- GitHub
- GitHub Actions (CI con servicio Neo4j y ejecución cíclica programada)
- Neo4j
- Cypher
- Python
- Knowledge Graphs
- Sistemas Expertos (reglas de integridad R1–R4 y restricciones C1–C4)
- Planeación y búsqueda: BFS, A*, Greedy Best-First con heurística MRV (CSP)

# Plan de Actividades

## Fase 1. Investigación

- Analizar el flujo BPMN y el esquema del maestro de artículos (Item_Master, Inventory_Stock)
- Revisar el manejo de grupos de unidades de medida y de parámetros de compra en ERPs
- Seleccionar algoritmos de los parciales 1 y 2: BFS, A*, Greedy Best-First, MRV/CSP

## Fase 2. Diseño

- Modelo del Knowledge Graph: `(:Unit)-[:CONVERTS_TO]->(:Unit)`, `(:Item)-[:SUPPLIED_BY]->(:Vendor)`
- Definir la función de costo y la heurística admisible de A*
- Definir la heurística Greedy y las restricciones C1–C4 del selector de proveedor
- Propuesta de mejora al esquema: `Dimension`, `ConversionFactor` e `Item_Vendor_Params`

## Fase 3. Implementación

- Datos semilla y scripts Cypher (esquema, carga y consultas)
- Sub-agente Conversor UoM (BFS y A*) con reglas de integridad
- Sub-agente Selector de Proveedor (MRV + Greedy, ajuste a MOQ y múltiplo)
- Integración con Neo4j (lectura y escritura de decisiones) y CLI
- Workflow de GitHub Actions

## Fase 4. Pruebas

- Pruebas unitarias con pytest: conversiones, bloqueos, BFS vs A*, MRV, forward checking, MOQ
- Prueba de integración contra Neo4j en GitHub Actions (mismo resultado que el modo JSON)
- Ejecución de las consultas Cypher como evidencia

## Fase 5. Documentación

- README con instrucciones de ejecución
- Documento de diseño (PEAS, arquitectura, algoritmos, esquema, BPMN)
- Reportes de ejecución y evidencias de CI
- Pull Request final

# Entregables

- Código fuente (`item/agentes/177622_uom_sourcing_resolver/`)
- Consultas Cypher (`cypher/`)
- Evidencias (`evidencias/` y artefactos de GitHub Actions)
- Documentación (`README.md`, `docs/diseno.md`)

# Criterios de Aceptación

- [ ] Agente implementado (conversor BFS/A* + selector MRV/Greedy)
- [ ] Evidencias de ejecución (reportes, pruebas y workflow en verde)
- [ ] Documentación completa
- [ ] Pull Request generado
