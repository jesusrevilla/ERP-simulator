
# Requisitos para Bases de Datos: Cuentas por Cobrar (A/R)

Matrícula: 182028

Este documento le dice al equipo de Bases de Datos qué información necesita guardar el proceso de cuentas por cobrar y qué consultas o reportes debe poder generar. Describe necesidades de negocio. La forma de construirlo la decide el equipo de Bases de Datos.

## 1. Información que ya existe y se usa

| Información | Para qué se usa en este proceso |
|---|---|
| Clientes (con límite de crédito, condición de pago y estatus) | Revisar el crédito y calcular vencimientos |
| Condiciones de pago | Calcular la fecha de vencimiento de cada factura |
| Pedidos de venta y sus líneas | Capturar ventas y saber qué falta por facturar |
| Facturas de cliente y sus líneas | Conocer el saldo, el vencimiento y el estatus de cada factura |
| Cobros | Registrar el dinero recibido |
| Aplicación de cobros | Saber a qué facturas se aplicó cada cobro |
| Notas de crédito de cliente | Registrar devoluciones y descuentos con su motivo |
| Usuarios y roles | Controlar quién puede hacer cada acción |
| Bitácora | Dejar rastro de las acciones importantes |

## 2. Información nueva o cambios necesarios

| # | Necesidad | Para qué sirve | Reglas y KPIs |
|---|---|---|---|
| R-01 | Un nuevo estatus de pedido llamado "Retenido" | Detener pedidos que no pasan la revisión de crédito | RN-01, RN-02, RN-04 |
| R-02 | Un nuevo rol de usuario "Crédito" | Que solo Crédito pueda liberar pedidos retenidos | RN-06 |
| R-03 | Fecha y hora en que se aplica cada cobro, y quién lo aplicó | Medir qué tan rápido se aplican los cobros | RN-10, KPI-02 |
| R-04 | Historial de gestiones de cobranza (ver sección 3) | Saber a quién se llamó, qué respondió y qué prometió | RN-21, RN-22 |
| R-05 | Motivo en cada cancelación, liberación y ajuste, con usuario, fecha y hora | Trazabilidad y medición del tiempo de respuesta | RN-06, RN-07, RN-17, RN-18, KPI-03 |
| R-06 | Saldo a favor del cliente cuando un cobro es mayor a lo aplicado | No perder el dinero que sobra y mostrarlo en el estado de cuenta | RN-14 |
| R-07 | Forma de conocer el saldo de un cliente a una fecha pasada, por ejemplo al inicio de cada mes | Calcular la efectividad de cobranza | KPI-04 |
| R-08 | Forma en que las notas de crédito reducen el saldo de una factura | Que el saldo siempre sea correcto | RN-16 |
| R-09 | Valores configurables sin cambiar el sistema: días de tolerancia de atraso, horas para alertar un pedido retenido, días de los recordatorios y monto máximo que Crédito puede liberar | Ajustar las políticas sin modificar el ERP | RN-02, RN-08, RN-20 |
| R-10 | Marca de "factura en disputa" (pendiente de confirmar si se necesita) | Evitar bloquear a un cliente por una factura que está en aclaración | Pendiente |

## 3. Datos de cada gestión de cobranza

Cada contacto con un cliente debe guardar:
* Fecha y hora.
* Usuario de Cobranza que lo realizó.
* Cliente y facturas de las que se habló.
* Persona contactada.
* Medio: llamada, correo, visita u otro.
* Resultado: promesa de pago, no contestó, disputa, ya pagó, otro.
* Fecha y monto de la promesa de pago, si la hay.
* Comentarios.

## 4. Consultas y reportes requeridos

| # | Consulta o reporte | Qué responde | Datos de entrada | Quién lo usa | Reglas y KPIs |
|---|---|---|---|---|---|
| C-01 | Crédito disponible de un cliente | ¿Cuánto puede comprar todavía? Es el límite menos lo que debe y lo que tiene pedido sin facturar | Cliente | Sistema, Crédito | RN-01, RN-04 |
| C-02 | Facturas vencidas de un cliente | ¿Tiene facturas vencidas y de cuánto? | Cliente | Sistema | RN-02 |
| C-03 | Pedidos retenidos | ¿Qué pedidos esperan decisión de Crédito, desde cuándo y por qué? | Ninguno | Crédito, agente | RN-06, RN-08 |
| C-04 | Facturas abiertas de un cliente | ¿Qué facturas con saldo tiene, de la más antigua a la más reciente? | Cliente | Agente, Cobranza | RN-09 |
| C-05 | Cobros sin aplicar | ¿Qué cobros tienen monto pendiente de aplicar o saldo a favor? | Fecha | Agente, Cobranza | RN-14, RN-15 |
| C-06 | Cartera vencida | ¿Qué facturas están vencidas, de qué cliente, por cuánto y con cuántos días de atraso? | Fecha | Crédito, Cobranza, Finanzas | RN-19, KPI-06 |
| C-07 | Antigüedad de saldos | ¿Cuánto se debe por rango de atraso: por vencer, 1 a 30, 31 a 60, 61 a 90 y más de 90 días? | Fecha | Cobranza, Finanzas | RN-23, KPI-07 |
| C-08 | Estado de cuenta de un cliente | Facturas, cobros, notas de crédito, saldo a favor, saldo total y antigüedad | Cliente | Cobranza, Cliente | RN-23 |
| C-09 | Agenda diaria de cobranza | Facturas a gestionar hoy, ordenadas por monto y días de atraso | Fecha | Cobranza, agente | RN-19 |
| C-10 | Facturas por vencer | ¿Qué facturas vencen en los próximos días para enviar recordatorios? | Días de anticipación | Agente | RN-20 |
| C-11 | Promesas de pago incumplidas | ¿Qué promesas ya pasaron de fecha sin que haya cobro? | Fecha | Agente, Cobranza | RN-22 |
| C-12 | Historial de gestiones de un cliente | Todos los contactos y promesas de un cliente | Cliente | Cobranza | RN-21 |
| C-13 | Historial de un pedido o una factura | Qué se hizo, quién, cuándo y por qué motivo | Pedido o factura | Crédito, Finanzas | RN-18 |
| C-14 | Datos de los KPIs | Lo necesario para calcular los siete indicadores | Mes o semana | Finanzas | KPI-01 a KPI-07 |

## 5. Condiciones que la información debe cumplir

Son reglas de calidad que el sistema debe garantizar:
* Un cobro no puede aplicarse por más de su monto, ni a una factura de otro cliente.
* El saldo de una factura nunca es negativo ni mayor a su total.
* Una factura cancelada no recibe cobros.
* Dos usuarios no pueden aplicar el mismo cobro o la misma factura al mismo tiempo. El segundo debe ver el saldo actualizado o un aviso.
* Toda cancelación, liberación, ajuste y nota de crédito exige motivo.
* Si una operación falla a la mitad, no queda guardada a medias.
* Una factura se cierra únicamente cuando su saldo llega a cero.

## 6. Quién puede ver y modificar

| Información | Ver | Modificar |
|---|---|---|
| Pedidos retenidos | Ventas, Crédito, Finanzas | Solo Crédito (liberar o cancelar) |
| Cobros y su aplicación | Cobranza, Finanzas, Contabilidad | Cobranza (confirmar o ajustar) |
| Gestiones de cobranza | Cobranza, Crédito, Finanzas | Cobranza |
| Notas de crédito | Crédito, Cobranza, Finanzas, Contabilidad | Crédito |
| Bitácora | Crédito, Finanzas, administrador | Nadie la modifica |
| Valores configurables | Finanzas, administrador | Administrador |

## 7. Pendientes por confirmar con el equipo de Bases de Datos

* Qué información guarda hoy la bitácora: acción, usuario, fecha y hora, valor anterior, valor nuevo y motivo.
* Si las notas de crédito ya reducen el saldo de la factura o hay que definirlo.
* Si habrá un cierre mensual con los saldos de cada cliente.
* Si se necesita la marca de factura en disputa.
* Cuánto tiempo se conserva el historial de gestiones de cobranza.
