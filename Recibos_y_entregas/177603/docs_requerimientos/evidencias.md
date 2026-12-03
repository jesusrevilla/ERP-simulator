# Evidencias y resultados esperados — Recibos y Entregas

Este documento define cómo demostrar los criterios del módulo y qué evidencia adjuntar al PR. No se declaran como ejecutadas pruebas para las que todavía no existe una salida, captura o registro verificable.

## Evidencia disponible en el repositorio

| Artefacto | Qué demuestra | Límite actual |
| --- | --- | --- |
| [schema.sql](../esquemas_bd/schema.sql) | El prototipo crea productos, órdenes y movimientos; suma recibos, rechaza entregas sin stock y resta las autorizadas. | No implementa todas las reglas del issue: proveedor activo, tope por línea, incidencias, estado pagado/aprobado, bloqueo de documentos cerrados, conciliación y respaldo verificable. |
| [requerimientos_y_diagrama_bpmn.md](./requerimientos_y_diagrama_bpmn.md) | Requerimientos y diagramas de recibo, entrega, transacción y cuadre. | Evidencia documental; no demuestra por sí sola el comportamiento ejecutado. |
| [reglas_de_negocio.md](./reglas_de_negocio.md) | Condiciones, efectos y KPIs acordados para las reglas. | Evidencia de especificación; requiere pruebas funcionales y de base de datos. |

## Matriz de pruebas y evidencia por capturar

Estado de esta matriz: **pendiente de ejecución/adjunto**. Al completar una prueba, registrar fecha, versión/commit, entorno, comando o pasos, resultado observado y ruta de la salida/captura.

| ID | Tipo | Escenario | Resultado esperado | Evidencia a adjuntar |
| --- | --- | --- | --- | --- |
| EV-01 | Unitaria | Recibo de cantidad útil bajo el tope | Stock aumenta exactamente por la cantidad útil confirmada; OC refleja la recepción. | Salida del test y consulta de stock antes/después. |
| EV-02 | Unitaria | Recibo con proveedor inactivo o sin OC aprobada | Operación rechazada; movimiento y stock no cambian. | Salida del test con código de regla y consulta posterior. |
| EV-03 | Unitaria | Cantidad recibida por encima del saldo de OC | Solo se acepta como útil el saldo disponible; excedente queda como incidencia y no suma stock. | Salida del test y detalle de cantidades aceptadas/excedentes. |
| EV-04 | Unitaria | Producto dañado y/o faltante | Incidencia queda ligada al recibo; solo cantidad útil aceptada entra al stock. | Salida del test y consulta del recibo/incidencias/stock. |
| EV-05 | Unitaria | Pedido no aprobado ni pagado | Entrega rechazada y stock sin cambios. | Salida del test y consulta de stock antes/después. |
| EV-06 | Unitaria | Pedido elegible con stock insuficiente | Entrega rechazada; se informa disponible/solicitado y no se descuenta stock. | Salida del test con ambos valores. |
| EV-07 | Unitaria | Pedido elegible y con stock suficiente | Entrega confirmada; se descuenta la cantidad y se genera comprobante. | Salida del test y consulta de movimiento/comprobante/stock. |
| EV-08 | Integridad | Forzar error después de iniciar confirmación | Rollback completo; no queda comprobante, movimiento o cambio parcial de stock. | Log de la excepción y consultas antes/después que acrediten reversión. |
| EV-09 | Integridad | Intentar editar o borrar recibo/entrega cerrados | Cambio denegado; documento original y kardex permanecen iguales. | Salida del test y registro de auditoría del intento. |
| EV-10 | Conciliación | Ejecutar `Entradas útiles - Salidas confirmadas = Stock actual` | Diferencia cero para todos los productos. | Resultado completo de consulta, con fecha y entorno. |
| EV-11 | Funcional | Recibir 10 lápices contra OC aprobada | Recibo cerrado; stock incrementa en 10. | Pasos, captura de orden/recibo y stock resultante. |
| EV-12 | Funcional | Entregar 50 unidades con solo 5 disponibles | Operación bloqueada; stock queda en 5. | Mensaje/captura de rechazo y consulta de stock posterior. |
| EV-13 | Recuperación | Restaurar un respaldo de prueba | Documentos y stock restaurados; diferencia del cuadre sigue en cero. | Identificador/fecha del respaldo, log de restauración y reporte de conciliación. |

## Formato mínimo para una evidencia

Por cada ejecución, incluir:

1. ID de evidencia y regla/caso de uso relacionado.
2. Fecha, versión del código y tipo de entorno (local o prueba).
3. Datos de entrada necesarios para reproducirla, sin credenciales ni datos personales reales.
4. Comando o pasos ejecutados y resultado esperado/observado.
5. Salida de pruebas, consulta SQL o captura que demuestre el resultado.
6. Para operaciones rechazadas o revertidas, stock y movimientos antes/después.
7. Para respaldo, verificación de restauración y diferencia de cuadre posterior.

Las capturas deben ocultar secretos y datos sensibles. Las evidencias deben acompañar la implementación y las pruebas; este documento no sustituye los artefactos generados por su ejecución.
