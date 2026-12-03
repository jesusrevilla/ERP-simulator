# Relación con Inteligencia Artificial y Bases de Datos

## Agente de validación de movimientos

El agente apoya la operación de Recibos y Entregas automatizando la decisión previa de **permitir, permitir parcialmente con incidencia o rechazar** un movimiento. Para proteger inventario y cumplimiento, esa decisión se toma con reglas de negocio explícitas y datos transaccionales; no se delega a una respuesta generativa probabilística.

### Decisiones automatizadas

| Operación | Decisión del agente | Reglas que evalúa |
| --- | --- | --- |
| Recibo | `ACEPTAR` si la OC está aprobada, el proveedor activo y no se excede el saldo. | RN-REC-01 a RN-REC-03. |
| Recibo con diferencias | `ACEPTAR_PARCIAL_CON_INCIDENCIA`: suma al stock solo la cantidad útil dentro del tope y registra daño, faltante y/o excedente. | RN-REC-03 y RN-REC-04. |
| Recibo no elegible | `RECHAZAR` con código y explicación si falta la OC aprobada o el proveedor está inactivo. Si todo lo útil excede el saldo, registra la incidencia de excedente sin movimiento de stock. | RN-REC-01 a RN-REC-03. |
| Entrega | `AUTORIZAR` únicamente si el pedido está aprobado o pagado y hay stock suficiente en todas sus líneas. | RN-ENT-01 y RN-ENT-02. |
| Entrega no elegible | `RECHAZAR` con la regla incumplida y, si falta stock, la cantidad disponible y la solicitada. | RN-ENT-01 y RN-ENT-02. |

La respuesta del agente debe incluir `decision`, `codigo_regla`, `motivo`, `cantidades_aceptadas` e `incidencias`. El agente no cuenta mercancía, no activa proveedores, no modifica órdenes ni elimina registros. Almacén captura y confirma el conteo físico; Compras resuelve excedentes; Finanzas mantiene el estado de pago/aprobación. El ERP ejecuta la escritura y el cambio de stock en una transacción atómica después de la validación. Un fallo de base de datos cancela la operación aunque el agente haya recomendado autorizarla.

### Ciclo de interacción

1. El ERP reúne datos de la orden, proveedor o cliente, líneas del pedido, incidencias y stock actual.
2. El agente evalúa las reglas deterministas y devuelve una decisión con motivo.
3. La interfaz presenta el resultado para que Almacén complete o corrija el registro.
4. El ERP vuelve a validar los datos bajo bloqueo transaccional y confirma o revierte todo.
5. Se guardan resultado, regla aplicada, hora y referencia del movimiento para auditoría y métricas.

## Datos que debe guardar la base de datos

El esquema de partida en [schema.sql](../esquemas_bd/schema.sql) tiene `productos`, `ordenes` y `movimientos_almacen`, además de un trigger que suma recibos y valida/resta entregas. Es una base didáctica; **no contiene aún todos los datos necesarios** para las reglas de proveedor activo, detalle de OC, estados de pago, incidencias, inmutabilidad y respaldo. La siguiente estructura describe los datos requeridos, no afirma que todas esas tablas/columnas ya estén implementadas.

| Entidad lógica | Datos relevantes | Relación y uso |
| --- | --- | --- |
| `proveedores` | Identificador, nombre, estatus/activo | Una OC de compra referencia al proveedor; bloquea recibos inactivos. |
| `productos` | Identificador, SKU/nombre, unidad, stock actual | Catálogo de artículos y saldo disponible. |
| `ordenes` | Identificador, tipo, código, estado, proveedor o cliente, fechas | Distingue compra de venta; el estado gobierna la elegibilidad. |
| `ordenes_detalle` | Orden, producto, cantidad solicitada | Define el tope por producto y la cantidad por surtir. |
| `recibos` / `entregas` | Folio, orden, estado, usuario, fechas, comprobante | Cabecera del documento; estados de borrador, confirmado/cerrado o cancelado. |
| `movimientos_almacen` | Documento, orden, producto, tipo, cantidad, fecha | Kardex de entradas y salidas; fuente de trazabilidad. |
| `recibos_detalle` / `incidencias` | Cantidad física, útil física, útil aceptada, dañada, faltante, excedente, motivo | Explica diferencias; solo lo útil autorizado afecta stock disponible. |
| `auditoria_operaciones` | Actor, acción, documento, fecha, regla/motivo, referencia compensatoria | Conserva intentos y correcciones sin alterar documentos cerrados. |
| `inventario` (si se separa de `productos`) | Producto, almacén, stock actual, actualizado en | Saldo por ubicación; permite bloquear y actualizar por almacén. |
| Registro de respaldos | Identificador, fecha, ubicación lógica, resultado y restauración probada | Evidencia operativa de respaldo y recuperación; las credenciales se gestionan fuera de los documentos. |

Las claves foráneas deben ligar cada movimiento y detalle a su orden, documento y producto; las restricciones deben impedir cantidades negativas y folios duplicados. Para varias ubicaciones, el cuadre se calcula por producto y almacén. Los registros cerrados y el kardex no se actualizan ni borran: se preservan mediante acciones compensatorias auditadas.

## Consultas necesarias

1. **Elegibilidad de recibo:** consultar OC, estado, proveedor activo, productos, cantidades solicitadas y cantidades útiles ya aceptadas por línea.
2. **Saldo de OC:** calcular `cantidad_solicitada - cantidad_util_aceptada_acumulada` para limitar el nuevo recibo y detectar el excedente.
3. **Elegibilidad de entrega:** comprobar que el pedido esté aprobado o pagado y obtener stock de cada producto solicitado.
4. **Confirmación concurrente:** volver a validar y bloquear las filas de orden/inventario durante la transacción; registrar comprobante, incidencias, movimiento y saldo conjuntamente.
5. **Kardex por producto:** listar entradas útiles y salidas confirmadas por periodo, almacén y documento.
6. **Cuadre:** comparar entradas útiles menos salidas confirmadas contra el stock actual; devolver solo productos cuya diferencia no sea cero.
7. **Auditoría/inmutabilidad:** consultar quién confirmó, rechazó o compensó un registro y detectar intentos de cambio a documentos cerrados.
8. **Respaldo:** registrar la ejecución y consultar el resultado de restauración y su cuadre.

Consulta conceptual de conciliación (adaptar nombres al esquema físico):

```sql
SELECT
    p.id_producto,
    COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'RECIBO' THEN m.cantidad ELSE 0 END), 0)
      - COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'ENTREGA' THEN m.cantidad ELSE 0 END), 0)
      AS stock_calculado,
    p.stock_actual,
    COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'RECIBO' THEN m.cantidad ELSE 0 END), 0)
      - COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'ENTREGA' THEN m.cantidad ELSE 0 END), 0)
      - p.stock_actual AS diferencia
FROM productos p
LEFT JOIN movimientos_almacen m
  ON m.id_producto = p.id_producto
GROUP BY p.id_producto, p.stock_actual
HAVING COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'RECIBO' THEN m.cantidad ELSE 0 END), 0)
      - COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'ENTREGA' THEN m.cantidad ELSE 0 END), 0)
      <> p.stock_actual;
```

La consulta ilustra el control, pero el esquema actual no distingue recibos cerrados de borradores ni cantidades útiles de dañadas. Debe ajustarse a las tablas/estados definitivos antes de usarla como conciliación productiva.
