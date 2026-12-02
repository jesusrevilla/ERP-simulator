# Esquema Validado y Grafo de Integridad de OC y OP

**Matrícula:** 183433 · **Módulo:** Reglas de Orden de Compra (OC) y Orden de Producción (OP)

Este componente hace que las reglas de negocio de `docs_requerimientos/reglas_oc_y_op.md` se cumplan
**dentro de la base de datos**, sin depender de que cada agente o script las valide por su cuenta.

| Archivo | Motor | Qué aporta |
|---|---|---|
| `esquema_postgresql.sql` | PostgreSQL | Tablas con `CHECK` y llaves foráneas, triggers, procedimientos transaccionales y vistas |
| `esquema_mongodb.js` | MongoDB | Colecciones con validación `$jsonSchema` (`strict`/`error`) y vistas |
| `esquema_neo4j.cypher` | Neo4j | Knowledge Graph de OC y OP con consultas de auditoría de integridad |

## Modelo entidad-relación

```mermaid
erDiagram
    PROVEEDORES ||--o{ ORDENES_COMPRA : "recibe"
    ORDENES_COMPRA ||--|{ ORDENES_COMPRA_DETALLE : "contiene"
    MATERIALES ||--o{ ORDENES_COMPRA_DETALLE : "se pide en"
    PRODUCTOS_TERMINADOS ||--|{ BOM : "se arma con"
    MATERIALES ||--o{ BOM : "forma parte de"
    PRODUCTOS_TERMINADOS ||--o{ ORDENES_PRODUCCION : "se fabrica en"
    ORDENES_PRODUCCION ||--|{ ORDENES_PRODUCCION_DETALLE : "consume"
    MATERIALES ||--o{ ORDENES_PRODUCCION_DETALLE : "se consume en"

    PROVEEDORES {
        varchar id PK "PROV-001"
        varchar nombre UK
        boolean activo
    }
    MATERIALES {
        varchar id PK "MP-50"
        varchar descripcion UK
        varchar unidad_medida
        numeric stock_fisico "mayor o igual a 0"
        numeric stock_reservado "menor o igual al fisico"
        numeric stock_transito
        numeric punto_reorden
    }
    PRODUCTOS_TERMINADOS {
        varchar id PK "PT-100"
        varchar descripcion UK
        numeric stock_fisico
        boolean bom_vigente
    }
    BOM {
        varchar producto_id PK, FK
        varchar material_id PK, FK
        numeric cantidad_requerida "mayor a 0"
    }
    ORDENES_COMPRA {
        varchar id PK "OC-001"
        varchar proveedor_id FK
        timestamp fecha_creacion
        varchar estado "catalogo"
    }
    ORDENES_COMPRA_DETALLE {
        varchar oc_id PK, FK
        varchar material_id PK, FK
        numeric cantidad "mayor a 0"
        numeric cantidad_recibida "menor o igual a cantidad"
        numeric precio_unitario "mayor o igual a 0"
    }
    ORDENES_PRODUCCION {
        varchar id PK "OP-100"
        varchar producto_id FK
        numeric cantidad_a_fabricar "mayor a 0"
        varchar estado "catalogo"
    }
    ORDENES_PRODUCCION_DETALLE {
        varchar op_id PK, FK
        varchar material_id PK, FK
        numeric cantidad_requerida
        numeric cantidad_consumida
    }
```

En Neo4j el mismo modelo es un grafo: los detalles se vuelven relaciones con propiedades.

```mermaid
graph LR
    OC[OrdenCompra] -- SOLICITADA_A --> PV[Proveedor]
    OC -- "PIDE {cantidad, cantidad_recibida, precio_unitario}" --> M[Material]
    PT[ProductoTerminado] -- "REQUIERE {cantidad_requerida}" --> M
    OP[OrdenProduccion] -- PRODUCE --> PT
    OP -- "CONSUME {cantidad_requerida, cantidad_consumida}" --> M
```

En MongoDB, las partidas de la OC (`items`), el BOM (`bom`) y los materiales de la OP (`items_consumidos`)
van embebidos porque pertenecen solo a su documento padre.

## Objetos implementados

| Objeto | PostgreSQL | MongoDB | Neo4j |
|---|---|---|---|
| Tablas | 8: `proveedores`, `materiales`, `productos_terminados`, `bom`, `ordenes_compra`, `ordenes_compra_detalle`, `ordenes_produccion`, `ordenes_produccion_detalle` | 7 colecciones | 5 tipos de nodo y 5 relaciones |
| Vistas | `v_inventario_critico`, `v_ordenes_compra_pendientes`, `v_cumplimiento_proveedores` | `v_materiales_bajo_reorden`, `v_ordenes_compra_pendientes` | — |
| Procedimientos | `sp_recibir_oc`, `sp_pagar_oc`, `sp_liberar_op`, `sp_completar_op` | — | — |
| Índices | 4 (uno parcial para OC abiertas) | 7 (4 únicos) | 5 constraints `UNIQUE` y 3 índices |
| Triggers | `trg_oc_proveedor_activo`, `trg_oc_detalle_inmutable`, `trg_op_requiere_bom` | Validador `$jsonSchema` en cada escritura | 6 consultas de auditoría |

Todo el SQL vive en el esquema `oc_op`, para no chocar con las tablas de `sql/init.sql`.

## Reglas de integridad

| Regla (`reglas_oc_y_op.md`) | PostgreSQL | MongoDB | Neo4j |
|---|---|---|---|
| Inventario nunca negativo | `CHECK (stock_fisico >= 0)` | `minimum: 0` | "stock invalido" |
| Cantidad, precio y stock ≥ 0 | `CHECK` por columna | `minimum` | "cantidad o precio invalido" |
| Toda OC con proveedor activo | FK + `trg_oc_proveedor_activo` | `required: proveedor_id` | "OC sin proveedor activo" |
| Toda OP con BOM vigente | `trg_op_requiere_bom` | `minItems: 1` en `bom` | "OP sin BOM vigente" |
| No pagar una OC sin recepción | `sp_pagar_oc` | — | "pago sin recepcion" |
| Reserva de materiales al iniciar una OP | `sp_liberar_op` | — | "OP En Proceso sin reserva" |
| Documento cerrado inmutable | `trg_oc_detalle_inmutable` | — | — |
| Recepción atómica (stock y estado juntos) | `sp_recibir_oc` en una transacción | — | — |
| Estados acotados a catálogo | `CHECK (estado IN (...))` | `enum` | — |

## Consultas SQL

```sql
-- Inventarios críticos
SELECT * FROM oc_op.v_inventario_critico;

-- Órdenes pendientes
SELECT * FROM oc_op.v_ordenes_compra_pendientes;

-- Proveedores con mayor cumplimiento
SELECT * FROM oc_op.v_cumplimiento_proveedores ORDER BY cumplimiento_pct DESC;

-- Flujo de OC y OP con los procedimientos
CALL oc_op.sp_recibir_oc('OC-001', 'MP-50', 150);
CALL oc_op.sp_pagar_oc('OC-001');
CALL oc_op.sp_liberar_op('OP-100');
CALL oc_op.sp_completar_op('OP-100');
```

## Consultas Cypher

```cypher
// Inventario crítico
MATCH (m:Material)
WITH m, m.stock_fisico - m.stock_reservado + coalesce(m.stock_transito, 0) AS disponible
WHERE disponible < m.punto_reorden
RETURN m.id AS material, disponible, m.punto_reorden AS punto_reorden;

// Auditoría: OC pagada sin recepción completa
MATCH (oc:OrdenCompra)-[i:PIDE]->(:Material)
WHERE oc.estado = "Pagada" AND i.cantidad_recibida < i.cantidad
RETURN "pago sin recepcion" AS violacion, oc.id AS nodo;
```

`esquema_neo4j.cypher` tiene 6 consultas de auditoría y 4 consultas del MRP: inventario crítico,
explosión de materiales, órdenes pendientes y cumplimiento de proveedores.

## Relación con los agentes inteligentes

**Componente:** Esquema Validado y Grafo de Integridad de OC y OP

**Consulta SQL:**

```sql
SELECT * FROM oc_op.v_inventario_critico;
```

**Decisión soportada:** generar una orden de compra automática por el faltante.

| Consulta | Decisión soportada |
|---|---|
| `v_inventario_critico` | Generar una orden de compra automática. |
| `v_cumplimiento_proveedores` | Elegir a qué proveedor asignar la siguiente OC. |
| `v_ordenes_compra_pendientes` | Dar seguimiento o escalar las OC con recepción atrasada. |
| `sp_pagar_oc` / "pago sin recepcion" | Bloquear la autorización de pago de una OC no recibida. |
| `sp_liberar_op` / "OP En Proceso sin reserva" | Detener la OP y pedir la compra del material faltante. |

Un agente como el de Reglas de OC y OP no necesita reimplementar estas validaciones: llama a los
procedimientos, lee las vistas y confía en que la base de datos no aceptó datos inválidos.

## Pruebas y evidencias

Ejecutadas el 2026-12-02 en Docker con **PostgreSQL 16.15**, **MongoDB 7** y **Neo4j 5.22.0 Community**.
Los tres scripts corren completos y se pueden ejecutar dos veces seguidas sin errores.

### PostgreSQL: 20 de 20 casos pasan

| Caso | Prueba | Esperado | Resultado y mensaje del motor |
|---|---|---|---|
| R-01 | Stock físico negativo | Rechazado | ✅ `violates check constraint "ck_reservado_no_excede_fisico"` |
| R-02 | Update que deja stock negativo | Rechazado | ✅ `violates check constraint "ck_reservado_no_excede_fisico"` |
| R-03 | Reservado mayor al físico | Rechazado | ✅ `violates check constraint "ck_reservado_no_excede_fisico"` |
| R-04 | Precio unitario negativo | Rechazado | ✅ `violates check constraint "ordenes_compra_detalle_precio_unitario_check"` |
| R-05 | Cantidad en cero | Rechazado | ✅ `violates check constraint "ordenes_compra_detalle_cantidad_check"` |
| R-06 | Estado de OC fuera del catálogo | Rechazado | ✅ `violates check constraint "ordenes_compra_estado_check"` |
| R-07 | OC con proveedor inexistente | Rechazado | ✅ `La OC OC-004 requiere un proveedor activo (PROV-999)` |
| R-08 | OC con proveedor inactivo | Rechazado | ✅ `La OC OC-005 requiere un proveedor activo (PROV-002)` |
| R-09 | OP de producto sin BOM | Rechazado | ✅ `La OP OP-101 requiere un BOM vigente para PT-101` |
| R-10 | Código de material inválido | Rechazado | ✅ `violates check constraint "materiales_id_check"` |
| R-11 | Descripción de material duplicada | Rechazado | ✅ `violates unique constraint "materiales_descripcion_key"` |
| F-01 | Pagar la OC antes de recibirla | Rechazado | ✅ `La OC OC-001 no se puede pagar: aun no esta Recibida` |
| F-02 | Recibir 100 de 150 | Aceptado | ✅ OC pasa a `Parcialmente Recibida`; stock MP-50 de 90 a 190 |
| F-03 | Recibir de más (110 cuando faltan 50) | Rechazado | ✅ `ck_recibido_no_excede_pedido`; el stock sigue en 190 (rollback) |
| F-04 | Recibir los 50 restantes | Aceptado | ✅ OC pasa a `Recibida` |
| F-05 | Pagar la OC recibida | Aceptado | ✅ OC pasa a `Pagada` |
| F-06 | Modificar una línea de la OC pagada | Rechazado | ✅ `La OC OC-001 esta Pagada y sus lineas no se pueden modificar` |
| F-07 | Liberar OP-100 con stock suficiente | Aceptado | ✅ OP pasa a `En Proceso`; reservado MP-50 de 10 a 50 |
| F-08 | Completar OP-100 | Aceptado | ✅ MP-50: stock 240 a 200, reservado 50 a 10; PT-100 de 0 a 10 |
| F-09 | Liberar una OP sin stock suficiente | Rechazado | ✅ `Stock insuficiente de MP-50 para la OP OP-102`; la OP sigue `Planeada` |

Un stock negativo viola dos reglas a la vez (`stock_fisico >= 0` y `reservado <= físico`), y
PostgreSQL reporta la primera que encuentra.

### MongoDB: 20 de 20 casos pasan

7 inserciones válidas aceptadas y 13 inválidas rechazadas: stock negativo, update que deja stock
negativo, precio negativo, cantidad en cero, estado fuera de catálogo (OC y OP), OC sin proveedor,
OC sin partidas, producto sin BOM, código inválido, texto en lugar de número, forecast duplicado y
descripción duplicada. Mensaje real del motor:

```text
Document failed validation
propertyName: 'stock_fisico', operatorName: 'minimum', specifiedAs: { minimum: 0 },
reason: 'comparison failed', consideredValue: -5
```

### Neo4j: las 6 auditorías detectan su violación

Con los datos sanos del script, las auditorías devuelven 0 filas. Con 6 violaciones inyectadas a
propósito, cada consulta encuentra la suya; al borrarlas vuelven a 0 filas:

```text
"stock invalido",             "MP-90"
"cantidad o precio invalido", "OC-092"
"OC sin proveedor activo",    "OC-091"
"pago sin recepcion",         "OC-090"
"OP sin BOM vigente",         "OP-091"
"OP En Proceso sin reserva",  "OP-090"
```

El constraint de unicidad también rechaza un `id` repetido:
`Node(1) already exists with label Material and property id = 'MP-50'`.

### Capturas de pantalla

Tomadas de las herramientas visuales de cada motor (Neo4j Browser, Adminer y mongo-express) con los
scripts de esta carpeta ya ejecutados.

**Neo4j**

| | |
|---|---|
| ![Grafo de OC y OP](evidencias_183433/01_neo4j_grafo_oc_op.png) Grafo de OC y OP | ![Constraints](evidencias_183433/02_neo4j_constraints.png) Constraints de unicidad |
| ![Auditorías sin violaciones](evidencias_183433/03_neo4j_auditorias_sin_violaciones.png) Auditorías con datos sanos: 0 filas | ![Auditorías con violaciones](evidencias_183433/04_neo4j_auditorias_detectan_violaciones.png) Las 6 auditorías detectan sus violaciones |
| ![Inventario crítico](evidencias_183433/05_neo4j_inventario_critico.png) Inventario crítico | |

**PostgreSQL**

| | |
|---|---|
| ![Objetos del esquema](evidencias_183433/06_postgres_objetos_esquema.png) Tablas, vistas, procedimientos y triggers | ![Tabla ordenes_compra](evidencias_183433/07_postgres_tabla_ordenes_compra.png) Índices, FK, checks y trigger de `ordenes_compra` |
| ![Vistas para agentes](evidencias_183433/08_postgres_vistas_para_agentes.png) Las 3 vistas para los agentes | ![Pago rechazado](evidencias_183433/09_postgres_rechaza_pago_sin_recepcion.png) Pago rechazado sin recepción |
| ![Stock negativo rechazado](evidencias_183433/10_postgres_rechaza_stock_negativo.png) Stock negativo rechazado | ![Flujo de OC](evidencias_183433/11_postgres_flujo_oc_recibir_y_pagar.png) Recibir y pagar la OC |
| ![OC pagada inmutable](evidencias_183433/12_postgres_trigger_oc_pagada_inmutable.png) Trigger: OC pagada no se modifica | ![OP sin BOM](evidencias_183433/13_postgres_trigger_op_sin_bom.png) Trigger: OP sin BOM rechazada |
| ![Flujo de OP](evidencias_183433/14_postgres_flujo_op_reserva_materiales.png) Liberar OP y reservar material | |

**MongoDB**

| | |
|---|---|
| ![Colecciones y vistas](evidencias_183433/15_mongodb_colecciones_y_vistas.png) Colecciones y vistas | ![Colección materiales](evidencias_183433/16_mongodb_coleccion_materiales.png) Colección `materiales` |
| ![Definición de vistas](evidencias_183433/17_mongodb_definicion_de_vistas.png) Definición de las 2 vistas | ![Intento inválido](evidencias_183433/18a_mongodb_intento_stock_negativo.png) Intento de guardar stock negativo |
| ![Rechazo del validador](evidencias_183433/18b_mongodb_rechaza_stock_negativo.png) `Document failed validation`: el documento no se guardó | |

### Corrección encontrada durante las pruebas

La primera ejecución de `esquema_mongodb.js` falló con
`$jsonSchema keyword 'minimum' must be a present if exclusiveMinimum is present`.
MongoDB usa la sintaxis de JSON Schema draft 4, donde `exclusiveMinimum` es booleano y acompaña a
`minimum`. Se corrigió a `{ minimum: 0, exclusiveMinimum: true }`.

## Cómo ejecutarlo

```bash
psql -h localhost -U erp -d erpdb -f reglas_oc_y_op/esquemas_bd/esquema_postgresql.sql
mongosh "mongodb://localhost:27017/erp_mrp" reglas_oc_y_op/esquemas_bd/esquema_mongodb.js
cypher-shell -a bolt://localhost:7687 -u neo4j -p SuperPassword123 -f reglas_oc_y_op/esquemas_bd/esquema_neo4j.cypher
```

En GitHub, el workflow `.github/workflows/oc_op_bd_183433.yml` levanta PostgreSQL, MongoDB y Neo4j, ejecuta los tres scripts y comprueba que se rechace pagar una OC sin recepción y guardar stock negativo.
