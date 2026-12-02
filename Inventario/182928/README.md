# Agente de Enrutamiento de Almacenes, Ubicaciones (Bin Locations) y Drop Ship

- **Alumno (Matrícula):** 182928
- **Issue:** `#410`
- **Módulo ERP:** Inventario (Múltiples Almacenes, Ubicaciones *Bin Locations* y *Drop Ship*)
- **Rama de trabajo:** `feature/182928`

## 1. Descripción del Problema y Objetivo

En el módulo de Inventario de un ERP, el stock se distribuye en diferentes almacenes físicos y lógicos:

- **Almacén Físico (`FISICO`):** Ubicaciones internas (`Bin Locations`) con capacidad máxima.
- **Recepción Temporal (`RECEPCION_TEMPORAL`):** Área de respaldo para entradas cuando las ubicaciones físicas están llenas o en proceso de acomodo.
- **Zona de Tránsito (`TRANSITO`):** Inventario en traslado aún no disponible para entrega inmediata.
- **Almacén Virtual Drop Ship (`DROPSHIP`):** Permite surtir un pedido mediante envío directo desde el proveedor cuando no hay stock físico disponible.

Este agente automatiza la decisión de **dónde ubicar entradas** y **desde dónde surtir pedidos**, aplicando reglas de negocio sobre un **Knowledge Graph** modelado para Neo4j.

## 2. Modelo del Grafo de Conocimiento (Neo4j)

```mermaid
flowchart LR
    P["Proveedor (soporta_dropship)"] -->|SURTE| A["Articulo (item_code, permite_dropship)"]
    A -->|"ALMACENADO_EN (cantidad)"| U["Ubicacion / Bin Location (bin_code, capacidad_max)"]
    ALM["Almacen (FISICO / RECEPCION_TEMPORAL / TRANSITO / DROPSHIP)"] -->|CONTIENE| U
```

## 3. Reglas de Decisión del Agente

### Entradas de Mercancía (`evaluar_entrada`)
1. Valida que el `item_code` exista en el Maestro de Artículos (integridad referencial `ID01`).
2. Busca una *Bin Location* del almacén físico con capacidad suficiente.
3. Si ninguna ubicación física tiene espacio, emite una **alerta de capacidad** y desvía la mercancía a **Recepción Temporal (`BIN-REC-01`)**.

### Salidas / Pedidos de Venta (`evaluar_salida`)
1. **Surtido Físico:** Si existe stock suficiente en una *Bin Location* física, aprueba el pedido indicando el almacén y `bin_code`.
2. **Enrutamiento Drop Ship:** Si no hay stock físico, verifica si el artículo (`permite_dropship = true`) y su proveedor (`soporta_dropship = true`) soportan envío directo; de ser así, redirige al almacén virtual `ALM-DS (BIN-DS-01)`.
3. **Alerta de Tránsito:** Si no aplica *Drop Ship*, revisa si existe mercancía en `ALM-TRN (BIN-TRN-01)` y genera una alerta informativa.
4. **Escalamiento:** Si no hay stock físico, ni en tránsito, ni opción *Drop Ship*, escala la incidencia por desabasto al área de Compras.

## 4. Estructura de Archivos

- `grafo_almacenes.cypher`: Creación del grafo de conocimiento en Neo4j y las 5 consultas Cypher del agente.
- `agente_dropship.py`: Implementación del agente inteligente en Python (con modo local listo para ejecutar y conector opcional para Neo4j).
- `test_agente.py`: Suite de 7 pruebas unitarias/funcionales que validan todos los escenarios.
- `evidencias/resultados_ejecucion.txt`: Salida real de la ejecución del agente y de las pruebas.

## 5. Cómo Ejecutar

### A) En Neo4j (Browser o AuraDB)
1. Abrir `grafo_almacenes.cypher`.
2. Ejecutar las sentencias `CREATE` y `MATCH` para poblar el grafo.
3. Ejecutar las consultas comentadas `Q1` a `Q5` para validar stock, capacidades, *Drop Ship* y tránsito.

### B) Agente y Pruebas en Python (Python 3.10+)

```bash
# Ejecutar demostración de los 7 escenarios del agente
python agente_dropship.py

# Ejecutar pruebas automatizadas
python -m unittest test_agente.py -v
```
