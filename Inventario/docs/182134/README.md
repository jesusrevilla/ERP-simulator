# Documentos Inmutables, Contabilización Atómica y Auditoría — 182134

- **Alumno:** Ian Arturo Cruz López
- **Matrícula:** 182134
- **Módulo:** Inventario (Secciones 7 y 8 del esquema `erp`, triggers RN03/ID03, procedimientos de contabilización/reversión y bitácora)

## Qué incluye esta parte

- `Inventario/Documentos_Contabilidad_182134.sql`: Tablas de las secciones 7 y 8 (`gl_account`, `journal_entry`, `journal_entry_line`, `inventory_doc`, `inventory_doc_line`, `inventory_doc_line_serial`, `cost_layer`) más los triggers de inmutabilidad (**RN03**) y validación diferida al commit (**ID03**).
- `Inventario/posting_procedures_182134.sql`:
  - `erp.inventory_account_map`: guarda qué cuenta se carga y cuál se abona según el `inv_doc_type`.
  - `erp.inventory_audit_log` y su trigger `trg_inventory_doc_audit`: registra en automático cada documento publicado, revertido o cancelado (con `detail` en JSONB incluyendo si fue fuera de horario).
  - `erp.sp_post_inventory_movement`: bloquea las filas de `item_stock` y `batch_stock` con `SELECT ... FOR UPDATE` (**ID02**), valida stock solo en salidas, crea el asiento cuadrado, el documento y sus líneas, actualiza stock y llama la valuación de costos. Si algo falla se hace rollback de toda la transacción.
  - `erp.sp_reverse_inventory_doc`: genera el documento `REVERSION` con cantidades invertidas, crea el asiento espejo, regresa el stock a como estaba y marca el documento original como `CANCELADO`.
- `Inventario/consultas_182134.sql`: Las 5 consultas pedidas (kardex con saldo acumulado, documentos cancelados con su reversión, conciliación de `item_stock` contra la cuenta `1150`, movimientos por usuario/día para auditoría y verificación de integridad).
- `tests/test_inventory_182134.py`: Pruebas en `pytest` + `psycopg2` para RN03, entrada de 10 piezas, concurrencia ID02 con dos conexiones, rollback ID03, reversión e integridad.

## Notas para juntar en `00_run_all.sql`

1. Primero corren las secciones 0 a 6 (catálogos, almacenes, lotes/series, stock y órdenes).
2. Luego corre `Inventario/Documentos_Contabilidad_182134.sql`.
3. Después pueden correr precios/costeo del Integrante 5 y `Inventario/posting_procedures_182134.sql`.
4. `sp_post_inventory_movement` revisa si ya existen `erp.fn_convert_uom` (182679) y `erp.fn_issue_cost` / `erp.fn_receipt_cost` (Integrante 5). Si ya están creadas las manda llamar directo; si todavía no se cargan, usa el cálculo directo sobre `uom_conversion`, `cost_layer` e `item.avg_cost` para que no truene al probarlo por separado.

## Diagramas

### Modelo Entidad-Relación (Secciones 7 y 8)
![Diagrama ER](diagrama_er_182134.png)

### Secuencia de `sp_post_inventory_movement`
![Diagrama de Secuencia](diagrama_secuencia_182134.png)
