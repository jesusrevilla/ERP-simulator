# Módulo de Recibos y Entregas — Base de Datos e Integración (Matrícula: 179019)

## 1. Propósito del Módulo
Implementa el flujo operativo de **Recibos de Mercancía** (entradas de inventario desde proveedores) y **Entregas de Mercancía** (salidas de inventario hacia clientes) dentro de `ERP-simulator`, manteniendo trazabilidad entre modelo relacional, grafo de conocimiento y almacenamiento documental.

## 2. Arquitectura y Bases de Datos
* **Modelo Relacional (SQL / PostgreSQL):**
  * Tablas: `socios_negocio`, `productos_inventario`, `recibos_mercancia`, `detalle_recibos_mercancia`, `entregas_mercancia`, `detalle_entregas_mercancia` y `movimientos_inventario`.
  * Vista: `vw_trazabilidad_recibos_entregas` (consolida entradas, salidas y stock actual por SKU).
  * Procedimientos: `sp_registrar_recibo` (actualiza stock y recalcula costo promedio ponderado) y `sp_registrar_entrega` (valida disponibilidad de stock y registra salida).
* **Knowledge Graph (Neo4j / Cypher):**
  * Nodos: `Socio`, `Producto`, `Almacen`, `Recibo`, `Entrega`.
  * Relaciones: `EMITE_RECIBO`, `INGRESA_A`, `CONTIENE_ITEM`, `RECIBE_ENTREGA`, `SALE_DE`, `INCLUYE_ITEM`.
* **Almacén Documental (MongoDB):**
  * Carga automática vía `.github/workflows/mongo_179019.yml` en la base `erpdb` (`coleccion.recibos_y_entregas` y `coleccion.datos_recibos_entregas_179019`).
  * Servicio en Python (`mongodb_recibos_entregas_179019.py`) para registro de comprobantes, consulta por folio y agregaciones por tipo de operación.
* **Integración PostgreSQL + Neo4j:**
  * Clase `IntegradorRecibosEntregas179019` en `integracion_pg_neo4j_recibos_179019.py` para consultar trazabilidad relacional, sincronizar eventos al grafo y validar consistencia de cantidades recibidas/entregadas.

## 3. Archivos Entregados (Matrícula 179019)
* `Recibos y las entregas/datos_recibos_entregas_179019.json`
* `Recibos y las entregas/schema_recibos_entregas_179019.sql`
* `Recibos y las entregas/consultas_y_procedimientos_recibos_179019.sql`
* `Recibos y las entregas/neo4j_recibos_entregas_179019.cypher`
* `Recibos y las entregas/neo4j_recibos_entregas_179019.py`
* `Recibos y las entregas/mongodb_recibos_entregas_179019.py`
* `Recibos y las entregas/integracion_pg_neo4j_recibos_179019.py`
* `Recibos y las entregas/README_DB_Recibos_Entregas_179019.md`
* `Recibos y las entregas/EVIDENCIAS_PRUEBAS_179019.md`
* `tests/test_recibos_entregas_179019.py`
* `.github/workflows/mongo_179019.yml`
