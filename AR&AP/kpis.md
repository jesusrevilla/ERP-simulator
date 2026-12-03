# KPIs: Cuentas por Cobrar (A/R)

Matrícula: 182028

Este documento define los indicadores para medir si el proceso del pedido al cobro mejora. Cada uno explica qué mide, cómo se calcula, un ejemplo, quién lo revisa y qué información necesita el ERP.

## 1. Resumen


| ID     | Indicador                           | Qué mide                                             | Frecuencia | Responsable        | Meta propuesta                                     |
| ------ | ----------------------------------- | ---------------------------------------------------- | ---------- | ------------------ | -------------------------------------------------- |
| KPI-01 | Días promedio de cobro              | Qué tan rápido pagan los clientes                    | Mensual    | Cobranza           | Los días de la condición de pago más 5 como máximo |
| KPI-02 | Cobros aplicados el mismo día       | Qué tan rápido se aplica el dinero recibido          | Semanal    | Cobranza           | 90 % o más                                         |
| KPI-03 | Pedidos retenidos resueltos en 24 h | Qué tan rápido atiende Crédito los pedidos detenidos | Semanal    | Crédito            | 95 % o más                                         |
| KPI-04 | Efectividad de cobranza             | Qué parte de lo cobrable se cobró en el mes          | Mensual    | Finanzas           | Por definir con Finanzas                           |
| KPI-05 | Notas de crédito sobre ventas       | Cuánto de lo vendido se devuelve o se descuenta      | Mensual    | Crédito y Finanzas | Menos del 3 %                                      |
| KPI-06 | Cartera vencida (opcional)          | Qué parte de lo que nos deben ya venció              | Semanal    | Crédito y Cobranza | Por definir                                        |
| KPI-07 | Antigüedad de saldos (opcional)     | Cuánto se debe según los días de atraso              | Semanal    | Cobranza           | Menos saldo en los rangos de mayor atraso          |


Las metas son propuestas. Hay que validarlas con Crédito, Cobranza y Finanzas antes de usarlas.

## 2. Detalle de cada KPI

### KPI-01 Días promedio de cobro

* Qué mide: cuántos días pasan, en promedio, desde que se emite una factura hasta que el cliente la paga.
* Fórmula: para cada pago aplicado se cuentan los días entre la fecha de la factura y la fecha del cobro. Se promedian dando más peso a los montos grandes.
* Ejemplo: un cliente paga $1,000 a los 30 días y $1,500 a los 17 días. El promedio ponderado es (1,000 × 30 + 1,500 × 17) ÷ 2,500 = 22.2 días.
* Cómo interpretarlo: si baja mes con mes, el cobro es más rápido. Se compara contra los días de la condición de pago del cliente.
* Información necesaria: fecha de cada factura, fecha de cada cobro y monto aplicado a cada factura.

### KPI-02 Cobros aplicados el mismo día que llegan

* Qué mide: qué tan rápido Cobranza aplica el dinero que recibe.
* Fórmula: cobros que se aplican el mismo día en que se reciben ÷ cobros recibidos en el periodo × 100.
* Un cobro que todavía no se ha aplicado cuenta como no cumplido.
* Ejemplo: llegaron 10 cobros en la semana y 9 se aplicaron el mismo día. El indicador es 90 %.
* Cómo interpretarlo: un valor bajo indica cobros sin aplicar, saldos incorrectos en los clientes y más riesgo de cobrar de más.
* Información necesaria: fecha del cobro y fecha y hora en que se aplicó. Hoy el ERP no guarda la fecha y hora de la aplicación (ver sección 3).

### KPI-03 Pedidos retenidos liberados o cancelados en 24 h

* Qué mide: si Crédito atiende rápido los pedidos que quedaron detenidos por el crédito.
* Fórmula: pedidos retenidos que se liberaron o cancelaron en 24 horas o menos ÷ pedidos retenidos en el periodo × 100.
* Un pedido que sigue retenido cuenta como no cumplido.
* Ejemplo: se retuvieron 20 pedidos y 19 se resolvieron en un día. El indicador es 95 %.
* Cómo interpretarlo: un valor bajo significa clientes esperando y ventas que se retrasan.
* Información necesaria: fecha y hora de cada retención y de cada liberación o cancelación.

### KPI-04 Efectividad de cobranza

* Qué mide: qué parte de lo que se podía cobrar en el mes se cobró realmente.
* Fórmula: cobrado en el mes ÷ (saldo al inicio del mes + facturado en el mes) × 100.
* Saldo al inicio del mes: lo que los clientes debían el primer día, es decir, lo facturado antes del mes menos lo cobrado y menos las notas de crédito. Las facturas canceladas no cuentan.
* Ejemplo: al inicio del mes se debían $1,000, se facturaron $5,000 y se cobraron $2,500. El indicador es 2,500 ÷ 6,000 = 41.7 %.
* Cómo interpretarlo: entre más alto, mejor. Una baja sostenida indica que la cartera crece más rápido de lo que se cobra.
* Información necesaria: saldo de los clientes al inicio de cada mes, facturado del mes y cobrado del mes.

### KPI-05 Notas de crédito sobre ventas

* Qué mide: cuánto de lo vendido termina en devoluciones o descuentos.
* Fórmula: total de notas de crédito del mes ÷ total facturado del mes × 100.
* Ejemplo: se emitieron $100 en notas de crédito sobre $5,000 facturados. El indicador es 2 %.
* Cómo interpretarlo: un valor alto puede indicar errores al facturar o problemas con el producto o el servicio.
* Información necesaria: total y fecha de cada nota de crédito, y total facturado.

### KPI-06 Porcentaje de cartera vencida (opcional)

* Qué mide: qué parte del dinero que nos deben ya pasó de su fecha de vencimiento.
* Fórmula: saldo de facturas vencidas ÷ saldo total de facturas abiertas × 100.
* Ejemplo: los clientes deben $3,500 en total y $3,000 ya vencieron. El indicador es 85.7 %.
* Información necesaria: saldo y fecha de vencimiento de cada factura abierta.

### KPI-07 Antigüedad de saldos (opcional)

* Qué mide: cuánto se debe, repartido por rangos de días de atraso.
* Rangos propuestos: por vencer, de 1 a 30 días, de 31 a 60, de 61 a 90 y más de 90 días.
* Cómo interpretarlo: cuanto más saldo hay en los rangos altos, más difícil es cobrarlo. Es la base de la agenda de cobranza (RN-19) y del estado de cuenta (RN-23).
* Información necesaria: saldo y fecha de vencimiento de cada factura abierta.


## 3. Uso de los KPIs por el agente

El agente puede vigilar estos valores y avisar a la persona responsable:

* Si la cartera vencida (KPI-06) sube dos semanas seguidas, avisa a Crédito y a Cobranza.
* Si hay cobros sin aplicar al cierre del día (KPI-02), avisa a Cobranza.
* Si un pedido retenido pasa de 24 horas (KPI-03), avisa a Crédito y, a las 48 horas, a Finanzas.
* Si las notas de crédito del mes superan la meta (KPI-05), avisa a Finanzas.

