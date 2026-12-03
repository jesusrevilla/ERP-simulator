# Reglas de Negocio: Cuentas por Cobrar (A/R)

Matrícula: 182028 Proceso: Del pedido de venta al cobro Ubicación sugerida en el repo: `docs/182028-cuentas-por-cobrar/reglas_negocio.md`

## 1. Alcance

Este documento define las reglas que el ERP y el agente inteligente deben cumplir en tres bloques del proceso:

* Revisión de crédito y retención de pedidos.
* Aplicación de cobros y control del saldo.
* Seguimiento de cobranza y cartera vencida.

Tablas existentes que se usan: `clientes`, `condiciones_pago`, `pedidos_venta`, `pedido_linea`, `facturas_cliente`, `cobros`, `cobro_aplicacion`, `notas_credito_cliente`, `usuarios` y `bitacora`.

Elementos nuevos que se proponen: estatus `R` (Retenido) en `pedidos_venta`, rol `credito` en `usuarios` y la tabla `gestiones_cobranza`.

## 2. Supuestos


| \#  | Supuesto                                                                                         | Impacto                                                                |
| --- | ------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| S1  | El crédito comprometido incluye los pedidos abiertos que aún no se facturan.                     | Evita que un cliente capture muchos pedidos y rebase su límite.        |
| S2  | Si un cobro es mayor a las facturas que cubre, el excedente queda como anticipo o saldo a favor. | Requiere calcular el monto sin aplicar de cada cobro.                  |
| S3  | Tolerancia de atraso de 0 días: cualquier factura vencida con saldo bloquea nuevos pedidos.      | Se maneja como parámetro `tolerancia_dias`.                            |
| S4  | Todo el IVA es 16 % (`impuestos.tasa`).                                                          | Se usa para convertir pedidos sin facturar a monto con IVA.            |
| S5  | El rol `credito` puede liberar cualquier monto.                                                  | Si hay un monto máximo, se agrega un parámetro `monto_max_liberacion`. |


## 3. Definiciones y cálculos

Estas fórmulas se usan en varias reglas.

* `saldo_facturas`: suma de `facturas_cliente.saldo` del cliente con `estatus = 'A'`.
* `pedidos_sin_facturar`: suma de `(cantidad - cantidad_facturada) * precio_unitario * 1.16` de las líneas de pedidos del cliente con `estatus = 'A'`.
* `exposicion`: `saldo_facturas + pedidos_sin_facturar`.
* `credito_disponible`: `clientes.limite_credito - exposicion`.
* Factura vencida: `estatus = 'A'`, `saldo > 0` y `fecha_vencimiento + tolerancia_dias < fecha actual`.
* Días de atraso: fecha actual menos `fecha_vencimiento`.

Estatus de `pedidos_venta`: `A` Abierto, `C` Cerrado, `X` Cancelado y `R` Retenido (nuevo).

## 4. Reglas de crédito y retención

### RN-01 Revisión de crédito al capturar el pedido

* Ejecuta: sistema, al guardar el pedido.
* Si `exposicion + total del nuevo pedido` es mayor que `limite_credito`
* Entonces el pedido se guarda con estatus `R`, se notifica a Crédito y se registra en `bitacora`.
* Si no, el pedido queda en estatus `A`.

### RN-02 Bloqueo por facturas vencidas

* Ejecuta: sistema, al guardar el pedido.
* Si el cliente tiene al menos una factura vencida (según la definición de la sección 3)
* Entonces el pedido queda en estatus `R`, aunque tenga crédito disponible. El motivo registrado es "Facturas vencidas".

### RN-03 Cliente no activo

* Ejecuta: sistema, al capturar el pedido.
* Si `clientes.estatus` es distinto de `A`
* Entonces no se permite capturar el pedido y se muestra el mensaje correspondiente.

### RN-04 Revisión de crédito al facturar

* Ejecuta: sistema, al generar la factura.
* Si, al volver a calcular, `exposicion` (sin contar dos veces el pedido que se factura) más la factura supera `limite_credito`, o el cliente tiene facturas vencidas
* Entonces no se emite la factura, el pedido pasa a `R` y se notifica a Crédito.
* La revisión se repite porque entre la captura y la facturación pueden cambiar el saldo o los vencimientos.

### RN-05 Fecha de vencimiento

* Ejecuta: sistema, al emitir la factura.
* La fecha de vencimiento es `fecha + condiciones_pago.dias`, tomando la condición del cliente.
* No puede ser anterior a la fecha de la factura (ya lo valida el `CHECK` de la tabla).

### RN-06 Liberación de un pedido retenido

* Ejecuta: persona con rol `credito` (o `administrador`).
* Si el pedido está en `R` y el usuario captura un motivo de liberación
* Entonces el pedido pasa a `A` y se registra en `bitacora`: usuario, fecha, estatus anterior, estatus nuevo y motivo.
* Ningún otro rol puede liberar. El agente tampoco.

### RN-07 Cancelación de un pedido retenido

* Ejecuta: persona con rol `credito` o `ventas`.
* Si se cancela un pedido en `R` o `A`, el motivo es obligatorio.
* Entonces el pedido pasa a `X` y se registra en `bitacora`.
* Un pedido con líneas ya facturadas no se puede cancelar. Se maneja con nota de crédito.

### RN-08 Tiempo máximo de un pedido retenido

* Ejecuta: agente.
* Si un pedido lleva más de 24 horas en `R`
* Entonces el agente envía una alerta a Crédito. Si pasan 48 horas, la alerta se escala a Finanzas.
* El agente solo alerta. No libera ni cancela.

## 5. Reglas de aplicación de cobros

### RN-09 Propuesta de aplicación (agente)

* Ejecuta: agente, cuando se registra un cobro.
* Si hay un cobro con monto sin aplicar y el cliente tiene facturas con saldo
* Entonces el agente propone aplicar el cobro a las facturas más antiguas primero, ordenadas por `fecha_vencimiento` ascendente, hasta agotar el monto del cobro o el saldo de cada factura.
* La propuesta no modifica ningún saldo hasta que Cobranza la confirme o la ajuste.

### RN-10 Confirmación humana

* Ejecuta: persona con rol `cobranza`.
* Si el agente genera una propuesta
* Entonces solo se guarda en `cobro_aplicacion` cuando Cobranza la confirma. Cobranza puede cambiar las facturas y los montos antes de confirmar.
* Si hay cambios sobre la propuesta del agente, se registra el motivo en `bitacora`.

### RN-11 Validaciones al aplicar

Antes de guardar en `cobro_aplicacion`, el sistema verifica:

* El cobro y la factura son del mismo cliente.
* `monto_aplicado` es menor o igual al saldo de la factura.
* La suma de lo aplicado al cobro (incluyendo esta aplicación) es menor o igual a `cobros.monto`.
* La factura no está cancelada (`estatus` distinto de `X`).
* Si alguna validación falla, no se guarda nada y se informa el motivo.

### RN-12 Bloqueo contra aplicación simultánea

* Ejecuta: sistema, dentro de una sola transacción.
* Si dos usuarios intentan aplicar al mismo tiempo
* Entonces el sistema bloquea la fila del cobro y las filas de las facturas involucradas (por ejemplo con `SELECT ... FOR UPDATE`), siempre en el mismo orden (por `factura_id`) para evitar bloqueos cruzados.
* El segundo usuario ve el saldo ya actualizado o un aviso de que el registro está en uso.
* Es el mismo patrón que ya usa la función `aplicar_pago_proveedor`, pero bloquea además el cobro.

### RN-13 Actualización del saldo

* Ejecuta: sistema, al confirmar la aplicación.
* El saldo de la factura se reduce en `monto_aplicado`.
* Si el saldo llega a 0, la factura pasa a `C` (Cerrada). Si no, sigue en `A`.

### RN-14 Excedente del cobro

* Ejecuta: sistema.
* Si el monto del cobro es mayor al total aplicado
* Entonces el excedente queda como saldo a favor del cliente. Se muestra en el estado de cuenta y se puede aplicar a futuras facturas.
* El saldo a favor no se descuenta de `saldo_facturas`, pero se informa a Crédito.

### RN-15 Cobros aplicados el mismo día

* Ejecuta: agente.
* Si al cierre del día hay cobros con monto sin aplicar
* Entonces el agente avisa a Cobranza con la lista pendiente. Esto alimenta el KPI de cobros aplicados el mismo día.

## 6. Reglas de notas de crédito y cancelaciones

### RN-16 Notas de crédito

* El motivo es obligatorio (`motivo` ya es `NOT NULL`).
* El total no puede exceder el saldo de la factura a la que se aplica.
* Al emitirla, el saldo de la factura baja por el total de la nota. Si llega a 0, la factura pasa a `C`.
* Se registra en `bitacora`.

### RN-17 Cancelación de facturas

* Ejecuta: persona con rol `administrador` o `credito`.
* Si una factura no tiene cobros aplicados y se captura un motivo
* Entonces la factura pasa a `X`, las líneas del pedido recuperan su `cantidad_facturada` y se registra en `bitacora`.
* Si la factura ya tiene cobros aplicados, no se cancela. Se corrige con una nota de crédito.

### RN-18 Bitácora obligatoria

Toda acción siguiente deja un registro en `bitacora` con usuario, fecha y hora, objeto afectado, valor anterior, valor nuevo y motivo:

* Retención, liberación o cancelación de un pedido.
* Cancelación de una factura.
* Emisión de una nota de crédito.
* Cambios de Cobranza sobre una propuesta del agente.

## 7. Reglas de seguimiento de cobranza

### RN-19 Agenda diaria de cobranza

* Ejecuta: agente, cada día hábil.
* Si hay facturas vencidas con saldo
* Entonces el agente arma una lista con cliente, factura, saldo y días de atraso, ordenada por monto descendente y después por días de atraso descendente.
* La ponderación entre monto y atraso se puede ajustar con el equipo de Crédito y Cobranza.

### RN-20 Recordatorios

* Ejecuta: agente.
* Si una factura vence en 3 días (valor configurable)
* Entonces envía un recordatorio preventivo al contacto del cliente (`clientes.contacto`).
* Si una factura está vencida a 1, 7, 15 y 30 días (valores configurables)
* Entonces envía un recordatorio de cobro y lo registra como gestión.

### RN-21 Registro de gestiones de cobranza

Cada contacto con el cliente se registra en `gestiones_cobranza` con:

* Fecha y hora, usuario que gestiona y cliente.
* Facturas involucradas.
* Persona contactada y medio (llamada, correo, visita u otro).
* Resultado (por ejemplo: promesa de pago, no contestó, disputa, pagó).
* Fecha y monto de la promesa de pago, si existe.
* Comentarios.

No se puede cerrar una gestión sin resultado.

### RN-22 Promesas de pago incumplidas

* Ejecuta: agente.
* Si la fecha de una promesa de pago ya pasó y no se registró un cobro del cliente
* Entonces la factura vuelve a la agenda con prioridad alta.
* Si el cliente incumple dos promesas seguidas, el agente avisa a Crédito para que evalúe bloquear al cliente.

### RN-23 Estado de cuenta

* Ejecuta: sistema, bajo demanda o en envío mensual.
* El estado de cuenta de un cliente muestra facturas, cobros, notas de crédito, saldo a favor y saldo total.
* Incluye antigüedad de saldos: por vencer, 1 a 30 días, 31 a 60, 61 a 90 y más de 90.

## 8. Límites del agente inteligente


| El agente puede                    | El agente no puede                            |
| ---------------------------------- | --------------------------------------------- |
| Proponer la aplicación de un cobro | Aplicar un cobro sin confirmación de Cobranza |
| Armar la agenda de cobranza        | Liberar o cancelar pedidos retenidos          |
| Enviar recordatorios y alertas     | Cancelar facturas o emitir notas de crédito   |
| Avisar de promesas incumplidas     | Cambiar el límite de crédito de un cliente    |






