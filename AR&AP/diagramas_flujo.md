# Diagramas de Flujo: Cuentas por Cobrar (A/R)

Matrícula: 182028

## 1. Revisión de crédito al capturar el pedido

```mermaid
flowchart TD
    A([Inicio: el vendedor captura el pedido]) --> B{"¿Cliente activo?<br/>clientes.estatus = A"}
    B -- No --> C[Rechazar el pedido<br/>y mostrar mensaje]
    C --> Z1([Fin])
    B -- Sí --> D["Calcular exposición:<br/>saldo de facturas +<br/>pedidos abiertos sin facturar"]
    D --> E{"¿El cliente tiene<br/>facturas vencidas?"}
    E -- Sí --> F[Motivo: facturas vencidas]
    E -- No --> G{"¿Exposición + nuevo pedido<br/>supera el límite de crédito?"}
    G -- No --> I[Guardar pedido<br/>con estatus A Abierto]
    I --> Z2([Fin: pedido listo para facturar])
    G -- Sí --> H[Motivo: excede el límite de crédito]
    F --> J[Guardar pedido<br/>con estatus R Retenido]
    H --> J
    J --> K[Registrar en bitácora<br/>y notificar a Crédito]
    K --> L{"Decisión de Crédito"}
    L -- "Pasan 24 h sin respuesta" --> M[El agente alerta a Crédito<br/>y escala a Finanzas a las 48 h]
    M --> L
    L -- Liberar --> N[Capturar motivo de liberación<br/>Pedido pasa a A<br/>Registrar en bitácora]
    N --> Z3([Fin: pedido liberado])
    L -- Cancelar --> O[Capturar motivo de cancelación<br/>Pedido pasa a X<br/>Registrar en bitácora]
    O --> Z4([Fin: pedido cancelado])
```

## 2. Revisión de crédito al facturar

```mermaid
flowchart TD
    A([Inicio: se solicita facturar el pedido]) --> B["Recalcular la exposición<br/>sin contar dos veces<br/>el pedido que se factura"]
    B --> C{"¿Hay facturas vencidas o<br/>exposición + factura supera el límite?"}
    C -- Sí --> D[No emitir la factura<br/>El pedido pasa a R Retenido<br/>Notificar a Crédito y registrar en bitácora]
    D --> Z1([Fin: factura no emitida])
    C -- No --> E["Calcular fecha de vencimiento:<br/>fecha + días de la condición de pago"]
    E --> F[Emitir la factura<br/>con saldo igual al total]
    F --> G[Actualizar cantidad_facturada<br/>en las líneas del pedido]
    G --> Z2([Fin: factura emitida])
```

## 3. Aplicación de un cobro a facturas

Reglas: RN-09 a RN-14.

```mermaid
flowchart TD
    A([Inicio: Cobranza registra un cobro]) --> B[El agente busca las facturas<br/>con saldo del mismo cliente]
    B --> C["El agente propone aplicar el cobro<br/>a las facturas más antiguas primero"]
    C --> D{"¿Cobranza confirma<br/>la propuesta?"}
    D -- "Sí" --> F
    D -- "No, la ajusta" --> E[Cobranza cambia facturas y montos<br/>Registrar el motivo en bitácora]
    E --> F[Iniciar transacción<br/>Bloquear el cobro y las facturas]
    F --> G{"¿Pasan las validaciones?<br/>Mismo cliente<br/>Monto no mayor al saldo<br/>Total no mayor al cobro<br/>Factura no cancelada"}
    G -- No --> H[Deshacer todo<br/>y mostrar el motivo]
    H --> Z1([Fin: no se aplicó])
    G -- Sí --> I[Guardar en cobro_aplicacion]
    I --> J[Restar el monto aplicado<br/>al saldo de cada factura]
    J --> K{"¿El saldo de la factura<br/>llegó a 0?"}
    K -- Sí --> L[La factura pasa a C Cerrada]
    K -- No --> M[La factura sigue en A Abierta]
    L --> N{"¿Sobró monto del cobro?"}
    M --> N
    N -- Sí --> O[El excedente queda<br/>como saldo a favor del cliente]
    N -- No --> P([Fin: cobro aplicado por completo])
    O --> P
```


## 4. Seguimiento de cartera vencida

Reglas: RN-19 a RN-22.

```mermaid
flowchart TD
    A([Inicio: cada día hábil]) --> B[El agente busca facturas vencidas con saldo]
    B --> C["Armar la agenda de cobranza<br/>ordenada por monto y días de atraso"]
    C --> D[Enviar recordatorios<br/>antes y después del vencimiento]
    D --> E[Cobranza contacta al cliente]
    E --> F[Registrar la gestión:<br/>fecha, contacto, medio,<br/>resultado y promesa de pago]
    F --> G{"¿El cliente prometió pagar?"}
    G -- No --> H[La factura sigue en la agenda]
    G -- Sí --> I{"¿Llegó la fecha de la promesa<br/>y ya hay un cobro?"}
    I -- Sí --> J([Fin: cobro registrado<br/>pasa al flujo de aplicación])
    I -- No --> K[La factura vuelve a la agenda<br/>con prioridad alta]
    K --> L{"¿Es la segunda promesa<br/>incumplida seguida?"}
    L -- Sí --> M[El agente avisa a Crédito<br/>para evaluar el bloqueo del cliente]
    L -- No --> H
    M --> H
    H --> Z([Fin del día])
```

