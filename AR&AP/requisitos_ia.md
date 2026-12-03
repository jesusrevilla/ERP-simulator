# Requisitos para IA: Cuentas por Cobrar (A/R)

Matrícula: 182028

Este documento le dice al equipo de Inteligencia Artificial qué decisiones y tareas del proceso de cuentas por cobrar puede hacer el agente, con qué información, qué debe entregar y cuándo debe esperar a una persona.

## 1. Niveles de autonomía


| Nivel      | Significado                                                           |
| ---------- | --------------------------------------------------------------------- |
| Automático | El agente lo hace solo y deja registro                                |
| Propone    | El agente prepara una propuesta y una persona la confirma o la ajusta |
| Solo avisa | El agente notifica y la persona decide qué hacer                      |


## 2. Tareas que puede hacer el agente


| \#    | Tarea                                                  | Cuándo se dispara                                   | Información que usa                                                    | Resultado                                                            | Nivel                       | Regla           |
| ----- | ------------------------------------------------------ | --------------------------------------------------- | ---------------------------------------------------------------------- | -------------------------------------------------------------------- | --------------------------- | --------------- |
| IA-01 | Proponer a qué facturas aplicar un cobro               | Al registrarse un cobro                             | Monto del cobro, facturas abiertas del cliente con vencimiento y saldo | Lista de facturas y montos a aplicar, empezando por las más antiguas | Propone (confirma Cobranza) | RN-09, RN-10    |
| IA-02 | Armar la agenda diaria de cobranza                     | Cada día hábil                                      | Facturas vencidas, saldo, días de atraso, promesas de pago             | Lista de clientes y facturas ordenada por monto y días de atraso     | Automático                  | RN-19           |
| IA-03 | Enviar recordatorios preventivos                       | Cuando una factura está por vencer                  | Facturas por vencer, contacto del cliente                              | Mensaje al cliente con plantilla aprobada                            | Automático                  | RN-20           |
| IA-04 | Enviar recordatorios de cobro                          | Cuando una factura lleva 1, 7, 15 y 30 días vencida | Facturas vencidas, contacto del cliente                                | Mensaje al cliente y registro como gestión                           | Automático                  | RN-20           |
| IA-05 | Alertar pedidos retenidos sin atender                  | Cuando un pedido lleva más de 24 horas retenido     | Pedidos retenidos y su fecha de retención                              | Aviso a Crédito. A las 48 horas, aviso a Finanzas                    | Solo avisa                  | RN-08           |
| IA-06 | Detectar promesas de pago incumplidas                  | Cada día                                            | Promesas de pago y cobros recibidos                                    | La factura vuelve a la agenda con prioridad alta                     | Automático                  | RN-22           |
| IA-07 | Recomendar evaluar el bloqueo de un cliente            | Cuando un cliente incumple dos promesas seguidas    | Historial de promesas del cliente                                      | Aviso a Crédito con el historial                                     | Solo avisa                  | RN-22           |
| IA-08 | Avisar de cobros sin aplicar                           | Al cierre del día                                   | Cobros con monto pendiente de aplicar                                  | Lista para Cobranza                                                  | Solo avisa                  | RN-15           |
| IA-09 | Preparar el resumen de un pedido retenido para Crédito | Cuando un pedido pasa a Retenido                    | Exposición del cliente, facturas vencidas, historial de pago           | Resumen con el motivo de la retención y los datos del cliente        | Solo avisa                  | RN-06           |
| IA-10 | Vigilar los indicadores                                | Semanal y mensual                                   | KPIs                                                                   | Aviso al responsable cuando un indicador se sale de su meta          | Solo avisa                  | KPI-01 a KPI-07 |


## 3. Reglas en formato Si / Entonces

### Aplicación de cobros (IA-01)

* Si hay un cobro con monto sin aplicar y el cliente tiene facturas con saldo
* Entonces el agente propone aplicarlo a las facturas más antiguas primero, sin exceder el saldo de cada factura ni el monto del cobro.
* Si sobra monto después de cubrir todas las facturas, el agente indica que el excedente quedará como saldo a favor.
* Si el cliente no tiene facturas con saldo, el agente indica que todo el cobro sería saldo a favor.

### Agenda de cobranza (IA-02)

* Si hay facturas vencidas con saldo
* Entonces el agente las lista ordenadas por monto, de mayor a menor, y después por días de atraso, de mayor a menor.
* Si una factura tiene una promesa de pago vigente, el agente la marca para no insistir antes de la fecha prometida.

### Recordatorios (IA-03 e IA-04)

* Si una factura vence en 3 días
* Entonces el agente envía un recordatorio preventivo.
* Si una factura lleva 1, 7, 15 o 30 días vencida y no tiene promesa de pago vigente
* Entonces el agente envía un recordatorio de cobro y lo registra como gestión.
* Los días de aviso son configurables.

### Pedidos retenidos (IA-05 e IA-09)

* Si un pedido pasa a Retenido
* Entonces el agente prepara el resumen para Crédito con el motivo, el crédito disponible, las facturas vencidas y el historial de pago.
* Si el pedido lleva más de 24 horas retenido
* Entonces el agente avisa a Crédito. Si llega a 48 horas, avisa también a Finanzas.

### Promesas incumplidas (IA-06 e IA-07)

* Si la fecha de una promesa de pago ya pasó y no hay cobro del cliente
* Entonces el agente regresa la factura a la agenda con prioridad alta.
* Si el cliente incumple dos promesas seguidas
* Entonces el agente avisa a Crédito para que evalúe bloquearlo.

## 4. Lo que el agente nunca hace

* Aplicar un cobro sin la confirmación de Cobranza.
* Liberar o cancelar un pedido retenido.
* Cancelar facturas o emitir notas de crédito.
* Cambiar el límite de crédito de un cliente.
* Bloquear o desbloquear a un cliente.
* Cambiar sus propias reglas o los valores configurables.

## 5. Ejemplo de una propuesta de aplicación

Un cliente paga $2,500. Tiene tres facturas abiertas:


| Factura | Vence           | Saldo  |
| ------- | --------------- | ------ |
| F-001   | 5 de noviembre  | $1,000 |
| F-002   | 20 de noviembre | $1,200 |
| F-003   | 10 de diciembre | $800   |


Propuesta del agente:

* $1,000 a F-001, que queda saldada.
* $1,200 a F-002, que queda saldada.
* $300 a F-003, que queda con saldo de $500.
* Total aplicado: $2,500. No sobra nada.

Cobranza puede confirmarla tal cual o cambiarla. Si la cambia, registra el motivo.

## 6. Requisitos de calidad del agente

* Explicable: cada propuesta o aviso debe decir por qué se generó, con los datos usados.
* Trazable: toda propuesta, aviso y mensaje enviado queda registrado con fecha y hora.
* Ajustes visibles: cuando una persona cambia una propuesta, se registra qué cambió y el motivo.
* Sin datos inventados: si falta información, el agente avisa y no propone.
* Mensajes controlados: los recordatorios usan plantillas aprobadas por Cobranza.
* Medible: se puede revisar cuántas propuestas fueron aceptadas tal cual y cuántas se corrigieron.

## 7. Información que necesita el agente

El detalle está en `requisitos_bd.md`. En resumen:

* Clientes, con su límite de crédito, contacto y condición de pago.
* Facturas con saldo, fecha de vencimiento y estatus.
* Cobros y su monto pendiente de aplicar.
* Pedidos retenidos, con fecha y hora de retención.
* Historial de gestiones de cobranza y promesas de pago.
* Valores configurables: días de recordatorio, horas de alerta y tolerancia de atraso.

## 8. Pendientes por confirmar

* Por qué medio se envían los recordatorios y avisos: correo, mensaje dentro del ERP u otro.
* Los textos de las plantillas de recordatorio y quién las aprueba.
* El horario de envío de los recordatorios.
* Si IA-09 (resumen para Crédito) se incluye en la primera versión.
* Qué hacer cuando el cliente tiene varias promesas de pago a la vez.

