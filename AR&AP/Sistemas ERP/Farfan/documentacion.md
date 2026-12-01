# Documentación del proceso: generación y aprobación de órdenes de compra desde el MRP

| Campo | Valor |
|---|---|
| Matrícula | 181779 |
| Módulo | A/R y A/P (carpeta `AR&AP`) |
| Proceso ERP | Generación y aprobación de órdenes de compra a partir de las necesidades netas del MRP |
| Issue | #235 – `[Plan de Trabajo] A/R&A/P - 181779` |
| Rama | `feature/181779` |

---

## 1. Alcance

**Inicia** cuando el MRP recomienda comprar un artículo.
**Termina** cuando la orden de compra (OC) está **aprobada**, **enviada al proveedor** y **registrada en A/P como compromiso de pago**.

Incluye también, como eventos posteriores que cierran el ciclo de control: la recepción en almacén, la llegada de la factura (con su posible variación de precio) y el pago.

**Fuera de alcance:** cálculo del MRP, cobranza (A/R), conciliación bancaria, impuestos, compras en moneda extranjera y niveles de aprobación por monto.

## 2. Problema de negocio

Hoy las OC se capturan a mano en `ordenes_compra` y `oc_linea`, sin una función que las valide:

- No existe un registro de las condiciones de compra por proveedor y artículo (precio pactado, lote mínimo, múltiplo, tiempo de entrega); el comprador escribe precio y cantidad.
- Nada impide emitir una OC a un proveedor inactivo.
- `ordenes_compra` guarda quién creó la OC, pero no quién la aprobó; la misma persona puede crearla, aprobarla y pagarla.
- A/P y Tesorería se enteran del dinero comprometido hasta que llega la factura.

**Consecuencia:** compras por debajo del lote mínimo, precios distintos a los pactados y sorpresas en el flujo de efectivo.

## 3. Objetivo

Que cada OC salga de una necesidad real del MRP, vaya a un proveedor aprobado, con el precio pactado y una cantidad que respete lote mínimo y múltiplo, y que la apruebe alguien distinto a quien la crea. Desde que se aprueba, Tesorería debe ver **cuánto** y **cuándo** se va a pagar.

## 4. Actores

| Actor | Responsabilidad en el proceso |
|---|---|
| Planeación (MRP) | Calcula las necesidades netas y emite la recomendación de compra |
| Agente inteligente | Convierte la recomendación en un borrador de OC (no aprueba, no envía, no paga) |
| Comprador | Revisa el borrador, lo envía a aprobación, lo envía al proveedor y mantiene las condiciones de compra |
| Aprobador de compras | Aprueba o rechaza la OC; debe ser distinto de quien la creó |
| Proveedor | Recibe la OC, entrega y factura |
| Almacén | Registra la recepción con `registrar_recepcion` |
| Cuentas por pagar (A/P) | Registra la factura y la variación de precio; administra el compromiso de pago |
| Tesorería | Consulta los compromisos de pago y ejecuta el pago |

## 5. Flujo actual (AS-IS)

1. El MRP calcula las necesidades netas.
2. El comprador revisa la recomendación y captura la OC a mano, con precio y cantidad.
3. La OC se manda al proveedor sin una aprobación registrada en el sistema.
4. Almacén registra la recepción con `registrar_recepcion`.
5. A/P se entera de la deuda hasta que el proveedor manda su factura.

### Problemas identificados

| # | Problema | Impacto |
|---|---|---|
| P1 | Cada recomendación del MRP se vuelve a capturar como OC | Retrabajo y errores de captura |
| P2 | Precios distintos al pactado y cantidades por debajo del lote mínimo | Sobrecosto y rechazo del proveedor |
| P3 | No hay datos de compra por proveedor y artículo | No se puede validar nada |
| P4 | Los compromisos de pago no se ven | Sorpresas en el flujo de efectivo |
| P5 | La misma persona puede crear, aprobar y pagar | Riesgo de fraude y de control interno |
| P6 | Aprobaciones fuera del sistema | Nadie sabe cuánto tardan |

## 6. Flujo propuesto (TO-BE)

| Paso | Actor | Actividad | Resultado en el sistema |
|---|---|---|---|
| 1 | MRP | Calcula necesidades netas y emite recomendación | `recomendaciones_mrp.estatus = 'pendiente'` |
| 2 | Agente | Elige proveedor elegible, usa precio pactado y redondea cantidad a lote mínimo y múltiplo | OC en `borrador`, ligada a la recomendación |
| 3 | Comprador | Revisa el borrador (no puede cambiar el precio pactado) y lo envía a aprobación | OC en `pendiente_aprobacion` y se registra la hora |
| 4 | Aprobador | Aprueba o rechaza; el sistema bloquea si es quien creó la OC | OC `aprobada` + `aprobada_por` / o `rechazada` con motivo |
| 5 | Sistema | Al aprobar calcula la fecha de entrega y crea el compromiso de pago | Fila en `compromisos_pago` (monto y fecha estimada) |
| 6 | Comprador | Envía la OC al proveedor (solo si está aprobada) | OC `enviada` |
| 7 | Tesorería / A/P | Consultan `v_compromisos_pago` | Visibilidad del flujo de efectivo comprometido |
| 8 | Almacén | Registra la recepción con `registrar_recepcion` | Inventario actualizado |
| 9 | A/P | Registra la factura; si el precio difiere del pactado, se guarda la variación y se ajusta el costo del inventario | Fila en `variaciones_precio` |
| 10 | Tesorería | Paga (distinta persona a quien creó y aprobó) | Compromiso en `pagado` |

### Cálculos clave

**Cantidad a ordenar**

```
cantidad = lote_minimo + CEIL( (MAX(necesidad_neta, lote_minimo) - lote_minimo) / multiplo ) * multiplo
```

| Necesidad neta | Lote mín. | Múltiplo | Cantidad a ordenar |
|---:|---:|---:|---:|
| 13 | 10 | 5 | 15 |
| 30 | 50 | 25 | 50 |
| 100 | 100 | 50 | 100 |
| 101 | 100 | 50 | 150 |

**Compromiso de pago**

```
monto               = SUM(cantidad * precio_pactado)
fecha_entrega       = fecha_aprobacion + lead_time_dias
fecha_estimada_pago = fecha_entrega + dias_credito_del_proveedor
```

Ejemplo: 15 CPU × $5,000 = **$75,000**; aprobada el 30-nov con lead time de 7 días y 30 días de crédito → pago estimado el **06-ene**.

## 7. Estados de la orden de compra

```mermaid
stateDiagram-v2
    [*] --> borrador: Agente genera desde MRP
    borrador --> pendiente_aprobacion: Comprador envía a aprobación
    pendiente_aprobacion --> aprobada: Aprobador (distinto al creador)
    pendiente_aprobacion --> rechazada: Aprobador con motivo
    rechazada --> [*]
    aprobada --> enviada: Comprador envía al proveedor
    aprobada --> cancelada: Con motivo
    enviada --> cancelada: Con motivo
    enviada --> recibida_parcial: Almacén recibe parte
    enviada --> cerrada: Almacén recibe todo
    recibida_parcial --> cerrada
    cancelada --> [*]
    cerrada --> [*]
```

## 8. Relación con Base de Datos

### Información que debe almacenarse

| Dato | Uso | Tabla |
|---|---|---|
| Recomendación del MRP (artículo, cantidad neta, fecha requerida, estatus) | Origen de toda OC | `recomendaciones_mrp` |
| Precio pactado, lote mínimo, múltiplo, lead time y vigencia por proveedor y artículo | Elegir proveedor, fijar precio y redondear cantidad | `condiciones_compra` (nueva) |
| Estatus de aprobación y días de crédito del proveedor | Elegibilidad y fecha de pago | `proveedores` (campos nuevos) |
| Estatus, origen, aprobador y fechas de la OC | Flujo de aprobación y segregación de funciones | `ordenes_compra` (campos nuevos) |
| Condición usada, cantidad del MRP y precio pactado por línea | Trazabilidad | `oc_linea` (campos nuevos) |
| Monto y fecha estimada de pago | Flujo de efectivo comprometido | `compromisos_pago` (nueva) |
| Variación entre precio facturado y pactado | Ajuste de costo | `variaciones_precio` (nueva) |
| Acciones sobre la OC (usuario, acción, fecha) | Auditoría y tiempo de aprobación | `oc_bitacora` (nueva) |

### Restricciones de integridad

- El aprobador de una OC no puede ser quien la creó.
- Una OC aprobada, enviada, recibida o cerrada siempre tiene aprobador.
- Una recomendación del MRP tiene como máximo una OC activa.
- Precio pactado, lote mínimo y múltiplo deben ser mayores que cero.
- Cada OC tiene un solo compromiso de pago.

### Consultas requeridas

| Consulta | Usuario |
|---|---|
| Recomendaciones pendientes sin proveedor elegible | Comprador y agente |
| OC pendientes de aprobación y tiempo de espera | Aprobador |
| Flujo de efectivo comprometido por semana y proveedor | Tesorería |
| Variaciones de precio que requieren revisión | Cuentas por pagar |
| Condiciones de compra que vencen en los próximos 30 días | Comprador |
| Historial completo de acciones de una OC | Auditoría |

También se requiere una vista de compromisos de pago (OC, proveedor, monto, fecha estimada, estatus y semana de pago).

## 9. Relación con Inteligencia Artificial

### Decisiones que automatiza el agente

| Decisión | Entradas | Salida | Reglas |
|---|---|---|---|
| Elegir proveedor | Condiciones vigentes, estatus del proveedor, fecha requerida, lead time | Proveedor y condición, o "sin proveedor elegible" | RN-02, RN-03, RN-06 |
| Calcular la cantidad | Necesidad neta, lote mínimo, múltiplo | Cantidad redondeada | RN-05 |
| Fijar el precio | Condición elegida | Precio pactado | RN-04 |
| Crear el borrador de OC | Resultado de las tres anteriores | OC en `borrador` | RN-01, RN-20 |
| Avisar al comprador cuando no hay proveedor elegible | Resultado de la elección | Notificación | RN-06 |
| Alertar variaciones de precio | Factura y precio pactado | Alerta a cuentas por pagar | RN-15 |

### Decisiones que el agente no toma

| Decisión | Responsable |
|---|---|
| Aprobar, rechazar o cancelar una OC | Aprobador de compras |
| Enviar la OC al proveedor | Comprador |
| Cambiar un precio pactado | Comprador, mediante una nueva condición de compra |
| Registrar un pago | Tesorería |

### Reglas del agente (Si / Entonces)

```text
SI    hay una recomendación MRP pendiente
Y     existe una condición vigente de un proveedor activo y aprobado
Y     hoy + lead_time <= fecha_requerida
ENTONCES  elegir la de menor precio pactado (desempate: menor lead time),
          calcular la cantidad con lote mínimo y múltiplo y crear la OC en borrador

SI    ninguna condición cumple
ENTONCES  no crear OC y notificar al comprador

SI    el precio facturado es distinto al pactado y la variación supera la tolerancia (5 %)
ENTONCES  alertar a cuentas por pagar
```
