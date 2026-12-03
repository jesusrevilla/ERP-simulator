# Casos de uso y flujos reales — Recibos y Entregas

## Alcance y actores

El sistema registra movimientos de almacén originados por órdenes de compra y pedidos de venta. El proceso comienza con la llegada física de mercancía o con un pedido listo para surtir; termina con un registro cerrado, una salida rechazada o una incidencia pendiente de resolución.

| Actor | Responsabilidad |
| --- | --- |
| Almacén | Identificar la orden, contar y clasificar la mercancía, preparar pedidos y confirmar movimientos. |
| Compras | Mantener la OC y resolver diferencias de cantidad con el proveedor. |
| Proveedor | Entregar mercancía conforme a la OC y aclarar faltantes, daños o excedentes. |
| Finanzas | Confirmar pago o aprobación del pedido antes de surtir. |
| ERP | Validar reglas, registrar comprobantes e incidencias, actualizar stock y conservar la auditoría. |

## Diagrama de casos de uso

```mermaid
flowchart LR
    almacen[Almacén]
    compras[Compras]
    proveedor[Proveedor]
    finanzas[Finanzas]
    erp((ERP: Recibos y Entregas))

    ucRecibo([Registrar recibo])
    ucIncidencia([Registrar daño, faltante o excedente])
    ucEntrega([Confirmar entrega])
    ucRechazo([Consultar motivo de rechazo])
    ucCompensar([Registrar movimiento compensatorio])
    ucCuadre([Consultar cuadre de inventario])
    ucRespaldo([Respaldar y restaurar])

    almacen --> ucRecibo
    almacen --> ucIncidencia
    proveedor --> ucRecibo
    proveedor --> ucIncidencia
    compras --> ucRecibo
    compras --> ucIncidencia
    almacen --> ucEntrega
    finanzas --> ucEntrega
    almacen --> ucRechazo
    compras --> ucCompensar
    finanzas --> ucCompensar
    almacen --> ucCuadre
    erp --- ucRecibo
    erp --- ucIncidencia
    erp --- ucEntrega
    erp --- ucRechazo
    erp --- ucCompensar
    erp --- ucCuadre
    erp --- ucRespaldo
```

## Especificación de casos

### CU-01 — Registrar recibo dentro del tope

- **Actor principal:** Almacén.
- **Precondiciones:** Existe una OC de compra aprobada, su proveedor está activo y la línea tiene saldo pendiente.
- **Flujo principal:** Almacén selecciona la OC, captura el conteo físico y separa unidades útiles y dañadas. El ERP valida proveedor, estado y saldo de la línea; crea el recibo y comprobante, registra las incidencias, suma únicamente las unidades útiles aceptadas y verifica el cuadre dentro de una transacción.
- **Postcondición:** Recibo cerrado e inmutable; la OC refleja lo recibido y el stock disponible solo aumenta por la cantidad útil aceptada.
- **Ejemplo funcional:** OC aprobada por 10 lápices; llegan 10 útiles. El recibo agrega 10 al stock.

### CU-02 — Registrar daño o faltante

- **Actor principal:** Almacén.
- **Precondiciones:** Se cumplen las precondiciones de CU-01.
- **Flujo principal:** Almacén reporta el conteo real. Para una OC de 10 unidades que recibe 7 útiles y 1 dañada, el ERP suma 7 al stock, registra 1 dañada y calcula 2 faltantes respecto de la OC.
- **Postcondición:** El recibo conserva las cantidades por categoría; el daño y el faltante quedan vinculados a la línea y disponibles para seguimiento, sin aumentar el stock útil.

### CU-03 — Recibir cantidad superior al saldo de la OC

- **Actor principal:** Almacén; Compras resuelve la diferencia.
- **Precondiciones:** OC aprobada y proveedor activo.
- **Flujo principal:** El ERP compara la cantidad útil reportada con el saldo pendiente. Acepta como útil solo la cantidad que cabe en el tope, registra el resto como incidencia de excedente y notifica a Compras para su resolución.
- **Postcondición:** La cantidad útil acumulada no supera la OC; el excedente no aumenta el stock y no se modifica la OC para encubrirlo.
- **Ejemplo:** Si quedan 2 unidades autorizadas y se reciben 4 útiles, se aceptan 2; las otras 2 quedan como excedente pendiente de resolución.

### CU-04 — Rechazar recibo por proveedor inactivo o OC no aprobada

- **Actor principal:** ERP, a solicitud de Almacén.
- **Flujo alternativo:** Si la OC no está aprobada, no existe o su proveedor está inactivo, el ERP rechaza la operación e informa la regla incumplida.
- **Postcondición:** No se crea recibo confirmado ni movimiento de inventario; el stock permanece sin cambios.

### CU-05 — Confirmar entrega elegible

- **Actor principal:** Almacén.
- **Precondiciones:** Existe un pedido asociado a una orden de venta; está aprobado o pagado; hay stock suficiente para todas las líneas.
- **Flujo principal:** Almacén prepara el pedido. Finanzas aporta o confirma su estado. El ERP vuelve a consultar el stock, registra el comprobante y la salida, descuenta las cantidades y comprueba el cuadre en una transacción.
- **Postcondición:** Entrega cerrada e inmutable, con el stock descontado y la auditoría asociada.

### CU-06 — Rechazar entrega no elegible

- **Actor principal:** ERP, a solicitud de Almacén.
- **Flujos alternativos:** (a) El pedido no está aprobado ni pagado; (b) el stock de al menos una línea es menor que lo solicitado.
- **Postcondición:** No se confirma la entrega ni se modifica el stock. El ERP devuelve el motivo y las cantidades disponible/solicitada cuando la causa es falta de stock.

### CU-07 — Corregir un registro cerrado

- **Actor principal:** Almacén; Compras o Finanzas autoriza según el tipo de operación.
- **Flujo principal:** El actor solicita una corrección. El ERP bloquea la edición o eliminación directa y registra una cancelación, nota de crédito o movimiento compensatorio con referencia al documento original, motivo, usuario y fecha.
- **Postcondición:** Se preserva el documento original y la auditoría; el movimiento compensatorio actualiza el stock bajo las mismas reglas transaccionales.

## Diagramas de flujo del proceso real

### Flujo de recibo

```mermaid
flowchart TD
    inicio([Mercancía llega al almacén])
    rechazo([Rechazar; no modificar stock])
    fin([Recibo cerrado; stock conciliado])
    rollback([Revertir recibo, movimiento y stock])

    subgraph Almacen["Almacén"]
        capturar[Identificar OC y capturar conteo físico]
        clasificar[Separar útiles, dañadas y faltantes]
    end
    subgraph Compras["Compras"]
        obtenerOC[Consultar OC y proveedor]
        seguimiento[Resolver diferencia con proveedor]
    end
    subgraph ERP["ERP"]
        validaOC{OC aprobada y existente}
        validaProv{Proveedor activo}
        calcula[Calcular saldo, faltantes y excedente]
        incidencias[Guardar incidencias de daño, faltante y exceso]
        confirma[Registrar comprobante, movimiento y stock útil]
        transaccion{¿Transacción y cuadre correctos?}
    end

    inicio --> capturar --> obtenerOC --> validaOC
    validaOC -- No --> rechazo
    validaOC -- Sí --> validaProv
    validaProv -- No --> rechazo
    validaProv -- Sí --> clasificar --> calcula --> incidencias --> confirma --> transaccion
    transaccion -- No --> rollback
    transaccion -- Sí --> fin
    incidencias -. Si hay exceso .-> seguimiento
```

### Flujo de entrega

```mermaid
flowchart TD
    inicio([Pedido listo para surtir])
    rechazo([Rechazar; stock sin cambios])
    fin([Entrega cerrada e inmutable])
    rollback([Revertir comprobante, movimiento y stock])

    subgraph Almacen["Almacén"]
        preparar[Preparar productos del pedido]
        entregar[Entregar productos y comprobante]
        solicitar[Solicitar corrección del documento]
    end
    subgraph Finanzas["Finanzas"]
        revisar[Verificar aprobación o pago]
        elegible{¿Pedido aprobado o pagado?}
    end
    subgraph ERP["ERP"]
        disponibilidad[Consultar y reservar stock para la transacción]
        suficiente{¿Stock suficiente en todas las líneas?}
        confirma[Registrar comprobante y descontar stock]
        transaccion{¿Transacción y cuadre correctos?}
        compensar[Registrar cancelación o movimiento compensatorio]
    end

    inicio --> preparar --> revisar --> elegible
    elegible -- No --> rechazo
    elegible -- Sí --> disponibilidad --> suficiente
    suficiente -- No --> rechazo
    suficiente -- Sí --> confirma --> transaccion
    transaccion -- No --> rollback
    transaccion -- Sí --> entregar --> fin
    fin -. Corrección autorizada .-> solicitar --> compensar
```
