# Business Partners · Esquema relacional y reglas de abastecimiento para agentes (182735)

**Autor:** Diego (INFERNUSRT23) · Matrícula **182735**
**Materia:** Bases de Datos · **Tema:** Business Partners (Socios de Negocio)
**Rama:** `feature/182735`

Este componente es la **base de datos del módulo Business Partners** del ERP inteligente. Es el rediseño de `Business-Partners/sql/supplier_rules.sql`, que hice como primera versión, y atiende la retroalimentación del profesor ([`sql/retroalimentacion_BP.md`](../sql/retroalimentacion_BP.md) y [`sql/recomendaciones.md`](../sql/recomendaciones.md)):

| Retroalimentación | Cómo se atendió |
|---|---|
| *"El script está enfocado en Materiales (MRP) y no en el socio"* | El centro del modelo es el dato maestro `bp.business_partners` (CardCode, tipo C/V/L, RFC, grupo, moneda, crédito, estatus y bloqueos). Las reglas de compra ahora cuelgan del socio con una **llave foránea real** al CardCode. |
| *"Proveedores: LeadTimeDays, MOQ, OrderMultiple, PreferredVendorFlag, CoA"* | `bp.supplier_item_rules` (lead time, MOQ, múltiplo, preferente único por artículo) y `bp.supplier_certificates` (CoA por lote con revisor). |
| *"Clientes: CustomerOrderID, DeliveryWindow, OrderStatus"* | `bp.customer_orders` + `bp.customer_order_lines` (ventana de entrega validada y estatus) y `bp.customer_packaging_specs`. |
| *"Socio inactivo/bloqueado y trazabilidad documental"* | Triggers que bloquean documentos para socios inactivos o bloqueados, bitácora `bp.document_attempts` y auditoría `bp.audit_log` con valor anterior y nuevo. |
| *"Tomar en cuenta el documento de requerimientos de Business Partners"* | Implementa las reglas y pruebas de `BusinessPartner.md` y el flujo MRP–Socios de `business-partners.md` (socios bloqueados excluidos, proveedor preferente, lead time, MOQ, múltiplos y OC con precios del acuerdo). |
| Pendiente en `business-partners.md`: *"vincular supplier_code con CardCode antes de convertir la recomendación"* | `05_integracion_mrp.sql`: vista y función que validan cada fila de `mrp_recommendations` contra el CardCode antes de crear la orden de compra. |

> **Componente autónomo.** Todo lo que necesita está dentro de esta carpeta y del workflow `bp_postgres_neo4j_182735.yml`: no lee ni modifica archivos de otras carpetas. Las tablas externas con las que se integra (`public.materials` y `public.mrp_recommendations`) se crean en `00_prerequisitos_integracion.sql` con `CREATE TABLE IF NOT EXISTS` y la misma estructura que tienen en el proyecto, así que en una base compartida se respetan las existentes. Los paquetes de Python están en el `requirements.txt` propio de la carpeta.

---

## Estructura

```
Business-Partners/182735/
├── README.md                     ← este documento
├── docker-compose.yml            ← PostgreSQL 16 + Neo4j 5 locales
├── requirements.txt              ← paquetes de Python del componente
├── ejecutar_todo.sh              ← corre todo y guarda evidencias
├── sql/
│   ├── 00_prerequisitos_integracion.sql  materials + mrp_recommendations (IF NOT EXISTS)
│   ├── 01_esquema.sql                15 tablas, PK/FK/UNIQUE/CHECK
│   ├── 02_funciones_triggers.sql     reglas de negocio (14 funciones, 1 procedimiento, 14 triggers)
│   ├── 03_indices_vistas.sql         12 índices (parciales y de cobertura) + 6 vistas
│   ├── 04_datos_prueba.sql           datos simulados de TechAssembly
│   ├── 05_integracion_mrp.sql        validación CardCode ↔ mrp_recommendations
│   ├── 06_consultas_agentes.sql      12 consultas para los agentes + EXPLAIN
│   └── 07_pruebas.sql                44 pruebas automáticas (terminan en ROLLBACK)
├── neo4j/
│   ├── bp_graph_182735.py            sincronización PostgreSQL → Neo4j
│   └── consultas_182735.cypher       8 consultas del Knowledge Graph
├── tests/
│   ├── test_bp_graph_182735.py       12 pruebas pytest (sin servidores)
│   └── snapshot_bp_182735.json       foto de los datos para las pruebas
└── docs/
    ├── diagrama_er.png / .mmd        modelo entidad-relación
    └── evidencias/                   salidas reales de ejecución
```

El workflow `.github/workflows/bp_postgres_neo4j_182735.yml` ejecuta todo en GitHub Actions con PostgreSQL y Neo4j reales.

---

## Modelo entidad-relación

![Diagrama ER](docs/diagrama_er.png)

<details><summary>Versión Mermaid (GitHub la dibuja)</summary>

```mermaid
erDiagram
    partner_groups ||--o{ business_partners : agrupa
    currencies ||--o{ business_partners : moneda
    payment_terms ||--o{ business_partners : condiciones
    currencies ||--o{ exchange_rates : tipo_cambio
    business_partners ||--o{ partner_addresses : tiene
    business_partners ||--o{ partner_contacts : tiene
    business_partners ||--o{ supplier_item_rules : "surte (V)"
    supplier_item_rules ||--o{ supplier_certificates : "CoA por lote"
    supplier_item_rules ||--o{ purchase_orders : condiciona
    business_partners ||--o{ purchase_orders : recibe
    business_partners ||--o{ customer_packaging_specs : "especifica (C)"
    business_partners ||--o{ customer_orders : "coloca (C)"
    partner_addresses ||--o{ customer_orders : ship_to
    customer_orders ||--|{ customer_order_lines : contiene
    business_partners ||--o{ document_attempts : bitacora
```
</details>

### Entidades

| Tabla | Propósito |
|---|---|
| `currencies`, `exchange_rates`, `payment_terms`, `partner_groups` | Catálogos maestros |
| `business_partners` | Dato maestro del socio (equivalente a OCRD de SAP B1) |
| `partner_addresses`, `partner_contacts` | Direcciones fiscales y de entrega, contactos |
| `supplier_item_rules` | Condiciones de compra por proveedor y artículo (rediseño de `supplier_rules`) |
| `supplier_certificates` | Certificados de análisis (CoA) por lote |
| `purchase_orders` | Órdenes de compra (manuales o generadas por MRP) |
| `customer_packaging_specs` | Especificaciones de empaque del cliente |
| `customer_orders`, `customer_order_lines` | Pedidos de cliente con ventana de entrega |
| `document_attempts` | Bitácora de decisiones (permitido o rechazado y motivo) |
| `audit_log` | Auditoría de cambios en JSONB (antes y después) |

Todo vive en el esquema **`bp`** para no chocar con las tablas de otros componentes del esquema `public`.

### Restricciones y reglas de integridad

**Declarativas (01_esquema.sql):** RFC con expresión regular, formato de CardCode, un Lead no puede tener crédito, todo bloqueo requiere motivo, vigencia `valid_to ≥ valid_from`, un solo preferente por artículo (índice único parcial), una sola dirección predeterminada por tipo, CP mexicano de 5 dígitos, correo válido, CoA aprobado o rechazado exige revisor y fecha, ventana `fin ≥ inicio ≥ fecha del pedido`, dirección de entrega del mismo cliente (FK compuesta), CoA y OC solo de artículos que el proveedor surte (FK compuesta a la regla), `ON DELETE RESTRICT` para no borrar socios con historial y total de línea como columna generada.

**Procedimentales (02_funciones_triggers.sql):**

| Regla | Implementación |
|---|---|
| R1 Socio inactivo, bloqueado o fuera de vigencia no genera documentos | `fn_check_partner_eligibility` + triggers `trg_so_guard`, `trg_po_guard` |
| R2 Ventas solo a C, compras solo a V | misma función + `fn_require_partner_type` |
| R3 Moneda del documento = moneda del socio | misma función |
| R4 Límite de crédito: saldo + pedidos abiertos + nuevo importe | `trg_sol_guard` en cada línea |
| R5 MOQ, múltiplo y lead time | `trg_po_guard`, `fn_suggest_purchase` |
| R6 Solo Lead → Cliente, conservando historial | `trg_bp_guard_type`, `sp_convert_lead` |
| R7 Lote sin CoA aprobado no se libera | `fn_is_lot_released` |
| R8 Trazabilidad | `fn_audit` (5 tablas), `fn_attempt_document` |

---

## Relación con los agentes inteligentes

| Agente | Consulta o función | Decisión soportada |
|---|---|---|
| Ventas / Validador | `fn_check_partner_eligibility('BP-C-001','SALES_ORDER',2500,'MXN')` | Aceptar el pedido o pedir autorización de crédito |
| MRP / Compras | `fn_suggest_purchase('SSD-1TB', 23, CURRENT_DATE+30)` | **Generar orden de compra automática** con el proveedor elegible, cantidad ajustada y fecha de liberación |
| MRP | `fn_create_po_from_mrp(...)`, `fn_approve_mrp_recommendation(id)` | Convertir la necesidad o recomendación en OC vinculada al CardCode |
| Planeación | `vw_item_sourcing` | Dar de alta proveedores alternos para artículos de fuente única |
| Compras | `vw_supplier_scorecard` | Cambiar el proveedor preferente o renegociar |
| Finanzas | `vw_customer_credit_exposure` | Bloquear ventas, pedir anticipo o ampliar el límite |
| Logística | `vw_open_orders_delivery` | Priorizar pedidos vencidos o en riesgo |
| Calidad / Almacén | `vw_lots_on_hold`, `fn_is_lot_released` | Retener lotes sin CoA |
| Producción | consulta Q8 (empaque) | Heredar el empaque del cliente a la orden |
| Auditoría | `audit_log`, `document_attempts` | Explicar cada decisión |

Ejemplo, en el formato de las instrucciones:

```sql
-- Componente: Reglas de abastecimiento de Business Partners
SELECT card_code, suggested_qty, release_date, selection_reason
FROM bp.fn_suggest_purchase('SSD-1TB', 23, CURRENT_DATE + 30);
--  BP-V-004 | 50 | ... | Alternativo: el preferente BP-V-003 no es elegible
--                        (Proveedor bloqueado para compras: CoA rechazado en dos lotes consecutivos)
-- Decisión soportada: generar la orden de compra automática con el proveedor alternativo.
```

### Knowledge Graph (Neo4j)

`neo4j/bp_graph_182735.py` proyecta PostgreSQL (fuente de verdad) en un grafo con nodos `DLPartner`, `DLItem`, `DLCertificate`, `DLCustomerOrder` y `DLPurchaseOrder`, y relaciones `SUPPLIES`, `ISSUED`, `CERTIFIES`, `PLACED`, `REQUESTS`, `FULFILLS` y `FOR_ITEM`. Al final compara los conteos con PostgreSQL. Las etiquetas llevan el prefijo `DL` y la propiedad `scope='182735'`, para no mezclarse con otros grafos de la misma base.

Preguntas que el grafo responde mejor que SQL (`consultas_182735.cypher`): qué **pedidos de cliente** quedan expuestos a un **proveedor bloqueado** (cliente → pedido → artículo ← proveedor), artículos de fuente única, dependencia de clientes por proveedor y la traza completa de un pedido hasta sus proveedores.

---

## Cómo ejecutarlo

### Opción A: Docker (recomendada)

```bash
cd Business-Partners/182735
docker compose up -d
bash ejecutar_todo.sh
```

### Opción B: con un PostgreSQL propio

```bash
createdb erp_bp
for f in 00_prerequisitos_integracion 01_esquema 02_funciones_triggers 03_indices_vistas 04_datos_prueba 05_integracion_mrp; do
  psql -d erp_bp -v ON_ERROR_STOP=1 -f Business-Partners/182735/sql/$f.sql
done
psql -d erp_bp -f Business-Partners/182735/sql/07_pruebas.sql          # pruebas
psql -d erp_bp -f Business-Partners/182735/sql/06_consultas_agentes.sql  # consultas
pip install -r Business-Partners/182735/requirements.txt
python -m pytest Business-Partners/182735/tests -q
python Business-Partners/182735/neo4j/bp_graph_182735.py               # requiere Neo4j
```

Los scripts son re-ejecutables: `01_esquema.sql` recrea el esquema `bp` desde cero.

---

## Pruebas y evidencias

| Evidencia | Archivo |
|---|---|
| Inventario de objetos creados (15 tablas, 6+1 vistas, 14 funciones, 14 triggers, 82 restricciones) | [`01_inventario_objetos.txt`](docs/evidencias/01_inventario_objetos.txt) |
| **44/44 pruebas SQL aprobadas** | [`02_resultado_pruebas_sql.txt`](docs/evidencias/02_resultado_pruebas_sql.txt) |
| Salida de las 12 consultas para agentes + plan EXPLAIN | [`03_resultado_consultas_agentes.txt`](docs/evidencias/03_resultado_consultas_agentes.txt) |
| 12/12 pruebas pytest | [`04_resultado_pytest.txt`](docs/evidencias/04_resultado_pytest.txt) |
| Plan de carga a Neo4j | [`05_plan_carga_neo4j.txt`](docs/evidencias/05_plan_carga_neo4j.txt) |
| Ejecución en GitHub Actions (PostgreSQL + Neo4j reales) | pestaña **Actions** → artefacto `evidencias-182735` |

Las pruebas incluyen los casos documentados en la carpeta Business-Partners:

- **BP-01** (`PruebaFuncional179019.md`): saldo $8,500 + pedido $2,500 > límite $10,000 → rechazado.
- **BP-SUPP-01** (`177301-ISA95-BP.json`): se necesitan 15 piezas y el múltiplo es 50 → se sugieren 50.
- **BP-SUPP-03**: un lote sin CoA aprobado no se libera.

| Grupo | Pruebas |
|---|---|
| Unitarias (U01–U16) | Restricciones: duplicados, nulos, RFC, FK, Lead sin crédito, bloqueo con motivo, preferente único, tipo de socio, direcciones, CP, correo, CoA, ventana, borrado restringido, cambio de tipo |
| Funcionales (F01–F20) | Crédito, bloqueo, inactivo, moneda, Lead, conversión Lead→Cliente, MOQ, múltiplo, lead time, proveedor alternativo, OC desde MRP, CoA |
| Trazabilidad (T01–T04) | Auditoría antes/después, bitácora de rechazos, riesgo de entrega, scorecard |
| Integración (I01–I04) | `public.mrp_recommendations`: válida → OC; bloqueado, debajo del MOQ y CardCode inexistente → rechazada |

## Tecnologías

PostgreSQL 16 (PL/pgSQL, JSONB, índices parciales y `INCLUDE`, columnas generadas) · SQL · Neo4j 5 · Cypher · Python 3 (psycopg2, neo4j, pytest) · Docker · GitHub · GitHub Actions
