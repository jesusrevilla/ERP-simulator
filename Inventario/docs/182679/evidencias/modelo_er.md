# Modelo ER y diccionario de datos — 182679

## Diagrama ER

```mermaid
erDiagram
    udm ||--|{ udm_conversiones : "tiene unidades"
    udm ||--o{ item : "define UoM de"
    item ||--o{ lote : "referenciado por"
    item ||--o{ serial : "referenciado por"
    item ||--o{ stock : "referenciado por"
    item ||--o{ inventory_doc_line : "referenciado por"
    item ||--o{ cost_layer : "referenciado por"
    item ||--o{ precio : "referenciado por"
    item ||--o{ discount_group_item : "referenciado por"

    udm {
        int udm_id PK
        varchar name UK
        varchar unidad_base FK "-> udm_conversiones"
    }
    udm_conversiones {
        int udm_id PK,FK
        varchar udm_codigo PK
        numeric factor_a_base "> 0"
    }
    item {
        varchar codigo PK
        varchar descripcion
        boolean es_de_venta
        boolean es_de_compra
        boolean es_inventario
        boolean es_por_lotes
        boolean es_por_serie
        metodo_contable metodo_contable
        numeric costo_estandar
        numeric costo_promedio
        int udm_id FK
        boolean activo
        timestamptz creado_en
    }
```
Las tablas `lote`, `serial`, `stock`, `inventory_doc_line`, `cost_layer`, `precio` y `discount_group_item` pertenecen a otros componentes; se muestran solo para indicar dependencia (ID01).

## Diccionario de ENUM

| Tipo | Valores | Uso |
|---|---|---|
| `warehouse_type` | FISICO, TRANSITO, RECEPCION, DROP_SHIP | Almacenes físicos, de tránsito, ubicaciones temporales de recepción y virtuales de envío directo |
| `metodo_contable` | FIFO, PROMEDIO_MOVIL, ESTANDAR | Valuación por artículo (`item.metodo_contable`) |
| `inv_doc_type` | ENTRADA, SALIDA, TRASPASO, AJUSTE, DEVOLUCION, REVERSION | Tipo de documento de inventario |
| `inv_doc_status` | CONTABILIZADO, CANCELADO | Documentos inmutables (RN03); se cancelan con REVERSION |
| `order_status` | ABIERTO, PARCIAL, CERRADO, CANCELADO | Órdenes de compra y pedidos de venta |
| `serial_status` | DISPONIBLE, EN_TRANSITO, VENDIDO, DEVUELTO, BAJA | Ciclo de vida de un número de serie |

## Diccionario de datos

### udm
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| udm_id | SERIAL | PK | Identificador del grupo |
| name | VARCHAR(80) | NOT NULL, UNIQUE | Nombre del grupo |
| unidad_base | VARCHAR(20) | NOT NULL, MAYÚSCULAS, FK diferida a `udm_conversiones` | Unidad base; inmutable |

### udm_conversiones
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| udm_id | INT | PK, FK → udm | Grupo |
| udm_codigo | VARCHAR(20) | PK, UNIQUE, MAYÚSCULAS | Código de la unidad |
| factor_a_base | NUMERIC(19,6) | NOT NULL, `> 0` | Unidades base por 1 `udm_codigo`. La base siempre vale 1 |

### item
| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| codigo | VARCHAR(50) | PK | Código del artículo (ItemCode) |
| descripcion | VARCHAR(255) | NOT NULL | Descripción |
| es_de_venta / es_de_compra / es_inventario | BOOLEAN | NOT NULL, default TRUE | Comportamiento central |
| es_por_lotes | BOOLEAN | `chk_item_tracking`, `chk_item_no_es_ambos`; bloqueado con movimientos | Gestionado por lotes (RN02) |
| es_por_serie | BOOLEAN | ídem | Gestionado por serie |
| metodo_contable | metodo_contable | NOT NULL, default ESTANDAR | Método de costeo |
| costo_estandar / costo_promedio | NUMERIC(19,6) | `>= 0` (CHECK de columna (`item_costo_*_check`)) | Costos |
| udm_id | INT | FK → udm; bloqueado con movimientos | Grupo de UoM |
| activo | BOOLEAN | default TRUE | Los artículos no se borran |
| creado_en | TIMESTAMP | default now() | Alta |

## Reglas implementadas

| Regla | Mecanismo | Error |
|---|---|---|
| Conversión exacta | `fn_convert_uom` en NUMERIC, redondeo a 6 decimales | — |
| Unidad ajena al grupo | `fn_convert_uom` y `fn_trg_validate_line_uom` | `InvalidUoM` |
| Artículo inexistente | `fn_convert_uom` | `ItemNotFound` |
| Base con factor 1, no se borra ni se renombra | `trg_udm_conversiones_guard` | `BaseUoMProtected`, `BaseUoMFactorInvalid` |
| `unidad_base` inmutable | `trg_udm_immutable` | `BaseUoMImmutable` |
| Banderas/grupo bloqueados con movimientos | `trg_item_guard` | `ItemLockedByMovements` |
| Artículos no se borran | `trg_item_guard` | `ItemNotDeletable` |
| Código inmutable | `trg_item_guard` | `ItemCodeImmutable` |
