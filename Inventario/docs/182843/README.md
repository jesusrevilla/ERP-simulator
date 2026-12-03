# Integrante 182843 — Pricing y costeo

Este componente adicional cubre listas de precios derivadas, descuentos por articulo/socio, cascada de factores, proteccion de precios manuales, prevencion de ciclos y metodos FIFO, promedio movil y estandar.

## Importante: alcance duplicado en el repo
En development ya existen Inventario/182843.md y Inventario/182843.sql, pero documentan y definen el componente ATP (stock, OC, PV y backorder). Se conservan sin modificarlos. Este entregable nuevo queda separado con sufijo pricing_182843.

## Dependencias
El modulo de pricing necesita erp.item(item_code) y erp.business_partner(partner_code). Costing necesita erp.item(item_id,item_code,costing_method,avg_cost,standard_cost) y erp.warehouse(warehouse_id,warehouse_code). El repositorio tiene varios esquemas historicos/alternativos con nombres y columnas diferentes; antes de ejecutar, el equipo debe definir un DDL canonico. Estos scripts no crean de nuevo tablas maestras de los demas integrantes.

## Validaciones requeridas
- Precio base 100 con factor 0.90 => derivada 90.
- El precio con is_manual=true no se sobrescribe.
- Jerarquia A->B->A rechazada.
- FIFO: 10 a $5 + 10 a $7, salida 15 => $85.
- Promedio movil: mismas entradas => promedio $6 y salida 15 => $90.

## Ejecucion
Aplicar pricing_182843.sql y costing_182843.sql despues del DDL canonico; cargar datos compatibles y despues ejecutar seeds_pricing_182843.sql y queries_pricing_182843.sql.

## Integracion con movimiento
El issue de pricing referencia sp_post_inventory_movement(182134), pero no se dispone de su firma en el DDL visible. Debe acordarse la llamada con el integrante responsable para evitar duplicar asientos o movimientos.
