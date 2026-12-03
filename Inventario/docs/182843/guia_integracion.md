# Guia de integracion

1. Homologar el DDL canonico de erp.item, erp.warehouse y erp.business_partner con los integrantes que mantienen esas entidades.
2. Aplicar pricing_182843.sql.
3. Aplicar costing_182843.sql con las columnas confirmadas.
4. Cargar articulos de prueba; despues ejecutar seeds_pricing_182843.sql.
5. Ejecutar queries_pricing_182843.sql desde psql.
6. Validar cascada, manual override, ciclo, FIFO y promedio movil.
7. Integrar con la funcion de movimiento del integrante 182134 cuando se confirme su firma.

No se reemplazan Inventario/182843.md ni Inventario/182843.sql del componente ATP que ya existe en development.
