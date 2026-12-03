# Casos de Uso: Cuentas por Cobrar (A/R)

Matrícula: 182028

Este documento describe qué hace cada actor con el ERP en el proceso del pedido al cobro. Las reglas (RN) se detallan en `reglas_negocio.md`.

## 1. Actores


| Actor              | Tipo    | Qué hace en el proceso                                                          |
| ------------------ | ------- | ------------------------------------------------------------------------------- |
| Cliente            | Externo | Compra a crédito, recibe facturas y paga.                                       |
| Vendedor           | Persona | Captura pedidos y solicita la facturación.                                      |
| Crédito            | Persona | Libera o cancela pedidos retenidos y autoriza cancelaciones y notas de crédito. |
| Cobranza           | Persona | Registra cobros, confirma su aplicación y da seguimiento a la cartera vencida.  |
| Finanzas           | Persona | Consulta la cartera, los indicadores y recibe las escalaciones.                 |
| Contabilidad       | Persona | Concilia y registra contablemente los cobros.                                   |
| Agente inteligente | Sistema | Propone, alerta y recuerda. No libera, cancela ni aplica por sí solo.           |
| ERP                | Sistema | Valida, bloquea, calcula y guarda la información.                               |


## 2. Diagrama de casos de uso

```mermaid
flowchart LR
    V((Vendedor))
    K((Crédito))
    B((Cobranza))
    F((Finanzas))
    T((Contabilidad))
    A((Agente inteligente))
    C((Cliente))

    subgraph ERP["Sistema ERP: Cuentas por Cobrar"]
        UC01([UC-01 Capturar pedido])
        UC02([UC-02 Revisar crédito del cliente])
        UC03([UC-03 Liberar pedido retenido])
        UC04([UC-04 Cancelar pedido])
        UC05([UC-05 Facturar pedido])
        UC06([UC-06 Registrar cobro])
        UC07([UC-07 Proponer aplicación del cobro])
        UC08([UC-08 Confirmar o ajustar aplicación])
        UC09([UC-09 Emitir nota de crédito])
        UC10([UC-10 Consultar agenda de cobranza])
        UC11([UC-11 Registrar gestión de cobranza])
        UC12([UC-12 Enviar recordatorios y alertas])
        UC13([UC-13 Consultar estado de cuenta])
        UC14([UC-14 Conciliar cobros])
        UC15([UC-15 Consultar cartera vencida y KPIs])
    end

    V --- UC01
    V --- UC05
    V --- UC04
    K --- UC03
    K --- UC04
    K --- UC09
    B --- UC06
    B --- UC08
    B --- UC10
    B --- UC11
    B --- UC13
    F --- UC15
    T --- UC14
    A --- UC07
    A --- UC10
    A --- UC12
    C --- UC13

    UC01 -. "incluye" .-> UC02
    UC05 -. "incluye" .-> UC02
    UC08 -. "extiende a" .-> UC07
    UC06 -. "dispara" .-> UC07
```

Cómo leerlo:

* Las líneas continuas unen a cada actor con lo que puede hacer.
* "Incluye" significa que un caso de uso siempre llama a otro (capturar y facturar siempre revisan el crédito).
* El agente participa en las propuestas, la agenda y los avisos. Las decisiones finales las toma una persona.

## 3. Resumen de casos de uso


| ID    | Caso de uso                      | Actor principal    | Reglas              |
| ----- | -------------------------------- | ------------------ | ------------------- |
| UC-01 | Capturar pedido                  | Vendedor           | RN-01, RN-02, RN-03 |
| UC-02 | Revisar crédito del cliente      | ERP                | RN-01 a RN-04       |
| UC-03 | Liberar pedido retenido          | Crédito            | RN-06, RN-18        |
| UC-04 | Cancelar pedido                  | Crédito, Vendedor  | RN-07, RN-18        |
| UC-05 | Facturar pedido                  | Vendedor           | RN-04, RN-05        |
| UC-06 | Registrar cobro                  | Cobranza           | RN-14, RN-15        |
| UC-07 | Proponer aplicación del cobro    | Agente inteligente | RN-09               |
| UC-08 | Confirmar o ajustar aplicación   | Cobranza           | RN-10 a RN-13       |
| UC-09 | Emitir nota de crédito           | Crédito            | RN-16, RN-18        |
| UC-10 | Consultar agenda de cobranza     | Cobranza           | RN-19               |
| UC-11 | Registrar gestión de cobranza    | Cobranza           | RN-21, RN-22        |
| UC-12 | Enviar recordatorios y alertas   | Agente inteligente | RN-08, RN-20        |
| UC-13 | Consultar estado de cuenta       | Cobranza, Cliente  | RN-23               |
| UC-14 | Conciliar cobros                 | Contabilidad       | RN-13               |
| UC-15 | Consultar cartera vencida y KPIs | Finanzas           | RN-19, KPIs         |


## 4. Especificación de los casos de uso principales

### UC-01 Capturar pedido

* Actor principal: Vendedor.
* Precondición: el vendedor tiene sesión iniciada con rol `ventas`.
* Flujo principal:
  
  1. El vendedor selecciona al cliente y captura las líneas del pedido.
  2. El ERP valida que el cliente esté activo (RN-03).
  3. El ERP revisa el crédito (UC-02).
  4. Si todo está en regla, el pedido se guarda con estatus A (Abierto).
* Flujo alterno A: el cliente excede su límite de crédito o tiene facturas vencidas. El pedido se guarda con estatus R (Retenido), se notifica a Crédito y se informa al vendedor.
* Flujo alterno B: el cliente no está activo. El ERP rechaza el pedido.
* Postcondición: el pedido existe con estatus A o R y la retención queda en `bitacora`.

### UC-03 Liberar pedido retenido

* Actor principal: Crédito.
* Precondición: existe un pedido con estatus R y el usuario tiene rol `credito` o `administrador`.
* Flujo principal:
  
  1. Crédito consulta los pedidos retenidos con el motivo de la retención, la exposición y los vencidos del cliente.
  2. Crédito decide liberar y captura el motivo.
  3. El pedido pasa a estatus A.
  4. El ERP registra usuario, fecha, estatus anterior, estatus nuevo y motivo en `bitacora`.
* Flujo alterno: Crédito decide no liberar y ejecuta UC-04 (cancelar).
* Postcondición: el pedido queda Abierto y listo para facturar, o Cancelado.

### UC-05 Facturar pedido

* Actor principal: Vendedor.
* Precondición: el pedido está en estatus A y tiene cantidades pendientes por facturar.
* Flujo principal:
  
  1. El vendedor selecciona el pedido y las cantidades a facturar.
  2. El ERP vuelve a revisar el crédito (UC-02, RN-04).
  3. El ERP calcula la fecha de vencimiento con la condición de pago del cliente (RN-05).
  4. El ERP emite la factura con el saldo igual al total y actualiza `cantidad_facturada`.
* Flujo alterno: el cliente ya no pasa la revisión. La factura no se emite, el pedido pasa a R y se avisa a Crédito.
* Postcondición: existe una factura con saldo, y el pedido sigue Abierto si quedan cantidades pendientes.

### UC-07 y UC-08 Aplicar un cobro

* Actores principales: Agente inteligente (propone) y Cobranza (confirma).
* Precondición: Cobranza registró un cobro (UC-06) y el cliente tiene facturas con saldo.
* Flujo principal:
  
  1. El agente propone aplicar el cobro a las facturas más antiguas primero (RN-09).
  2. Cobranza revisa la propuesta y la confirma.
  3. El ERP inicia una transacción y bloquea el cobro y las facturas (RN-12).
  4. El ERP valida mismo cliente, montos y estatus de las facturas (RN-11).
  5. El ERP guarda en `cobro_aplicacion` y reduce el saldo de cada factura (RN-13).
  6. Si el saldo de una factura llega a 0, pasa a estatus C (Cerrada).
  7. Si sobra monto del cobro, queda como saldo a favor del cliente (RN-14).
* Flujo alterno A: Cobranza cambia facturas o montos antes de confirmar. Se registra el motivo en `bitacora`.
* Flujo alterno B: otro usuario ya está aplicando el cobro o la factura. El ERP avisa y no duplica la aplicación.
* Flujo alterno C: una validación falla. Se deshace todo y se muestra el motivo.
* Postcondición: saldos correctos, cobro aplicado y rastro en `bitacora`.

### UC-11 Registrar gestión de cobranza

* Actor principal: Cobranza.
* Precondición: el cliente tiene facturas vencidas.
* Flujo principal:
  
  1. Cobranza abre la agenda del día (UC-10) y elige un cliente.
  2. Contacta al cliente (llamada, correo, visita u otro medio).
  3. Registra fecha, persona contactada, medio, resultado y comentarios.
  4. Si hay promesa de pago, captura la fecha y el monto prometido.
* Flujo alterno: la promesa no se cumple en la fecha indicada. El agente regresa la factura a la agenda con prioridad alta (RN-22).
* Postcondición: queda un registro en `gestiones_cobranza` que se consulta en el estado de cuenta.

## 5. Relación entre actores y reglas de seguridad


| Acción                        | Quién puede                                   | Quién no puede             |
| ----------------------------- | --------------------------------------------- | -------------------------- |
| Liberar pedido retenido       | Crédito, administrador                        | Vendedor, Cobranza, agente |
| Cancelar pedido               | Crédito, Vendedor (con motivo)                | Agente                     |
| Confirmar aplicación de cobro | Cobranza                                      | Agente                     |
| Cancelar factura              | Administrador, Crédito (sin cobros aplicados) | Vendedor, agente           |
| Emitir nota de crédito        | Crédito                                       | Agente                     |


