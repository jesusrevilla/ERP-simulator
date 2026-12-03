# Modelo ER

```mermaid
erDiagram
 PRICE_LIST ||--o{ PRICE_LIST : jerarquia
 PRICE_LIST ||--o{ ITEM_PRICE : contiene
 ITEM ||--o{ ITEM_PRICE : precio
 DISCOUNT_GROUP ||--o{ DISCOUNT_GROUP_ITEM : aplica
 ITEM ||--o{ DISCOUNT_GROUP_ITEM : elegible
 DISCOUNT_GROUP ||--o{ DISCOUNT_GROUP_PARTNER : aplica
 BUSINESS_PARTNER ||--o{ DISCOUNT_GROUP_PARTNER : recibe
 ITEM ||--o{ COST_LAYER : acumula
 WAREHOUSE ||--o{ COST_LAYER : almacena
```

Las listas derivadas dependen de una lista base. item_price une listas y articulos. discount_group_item y discount_group_partner delimitan los articulos y socios beneficiarios. cost_layer registra las entradas valuadas por articulo y almacen.
