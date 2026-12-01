# Diagramas BPMN y de flujo

**Matrícula:** 181779 · Proceso: generación y aprobación de órdenes de compra

## 1. BPMN por carriles

```mermaid
flowchart TB
  subgraph MRP["Planeación (MRP)"]
    S((Inicio:<br/>Necesidad neta)) --> T1[Emitir recomendación<br/>de compra]
  end

  subgraph AG["Agente inteligente"]
    T2[Buscar condiciones de compra<br/>vigentes del artículo]
    G1{¿Hay proveedor<br/>activo y aprobado<br/>que llegue a tiempo?}
    T3[Elegir proveedor:<br/>menor precio, luego<br/>menor lead time]
    T4[Usar precio pactado y redondear<br/>a lote mínimo y múltiplo]
    T5[Crear OC en borrador]
    E1((Fin:<br/>Sin proveedor<br/>elegible))
  end

  subgraph CO["Comprador"]
    T6[Revisar borrador]
    T7[Enviar a aprobación]
    T12[Enviar OC al proveedor]
    N1[/Notificar sin<br/>proveedor elegible/]
  end

  subgraph AP["Aprobador de compras"]
    G2{¿Aprobador distinto<br/>al creador?}
    G3{¿Aprueba?}
    T8[Aprobar OC]
    T9[Rechazar con motivo]
    X1[Bloquear:<br/>segregación de funciones]
  end

  subgraph SI["Sistema ERP"]
    T10[Calcular fecha de entrega<br/>y fecha estimada de pago]
    T11[Registrar compromiso<br/>de pago en A/P]
    T9b[Regresar recomendación<br/>al MRP]
  end

  subgraph PR["Proveedor"]
    T13[Recibir OC<br/>y entregar]
  end

  subgraph AL["Almacén"]
    T14[Registrar recepción<br/>registrar_recepcion]
  end

  subgraph CP["Cuentas por pagar / Tesorería"]
    T15[Consultar compromisos<br/>de pago]
    T16[Registrar factura]
    G4{¿Precio facturado<br/>= precio pactado?}
    T17[Registrar variación y ajustar<br/>costo de inventario]
    T18[Pagar<br/>otra persona que creó/aprobó]
    E2((Fin:<br/>OC pagada))
  end

  T1 --> T2 --> G1
  G1 -- Sí --> T3 --> T4 --> T5 --> T6 --> T7 --> G2
  G1 -- No --> N1 --> E1
  G2 -- No --> X1 --> T6
  G2 -- Sí --> G3
  G3 -- Sí --> T8 --> T10 --> T11 --> T12
  G3 -- No --> T9 --> T9b --> T1
  T11 -.-> T15
  T12 --> T13 --> T14 --> T16 --> G4
  G4 -- Sí --> T18
  G4 -- No --> T17 --> T18
  T15 -.-> T18
  T18 --> E2
```

### Compuertas

| ID | Pregunta | Salidas |
|---|---|---|
| G1 | ¿Existe proveedor activo, aprobado, con condición vigente y que llegue a tiempo? | Sí → T3 · No → N1 |
| G2 | ¿El aprobador es distinto al creador? | Sí → G3 · No → X1 (bloqueo) |
| G3 | ¿Se aprueba la OC? | Sí → T8 · No → T9 |
| G4 | ¿Precio facturado = precio pactado? | Sí → T18 · No → T17 |

### Reglas de negocio por elemento

| Elemento | Reglas |
|---|---|
| T1–T5 | RN-01, RN-02, RN-03, RN-04, RN-05, RN-06, RN-07, RN-20 |
| G2, T8, T9 | RN-08, RN-09, RN-10, RN-11 |
| T10, T11 | RN-13 |
| T12 | RN-12 |
| T14 | RN-14 |
| G4, T17 | RN-15 |
| T18 | RN-16 |

## 2. Flujo: generación del borrador (Agente)

```mermaid
flowchart TD
  A([Inicio: recomendación MRP]) --> B{"¿La recomendación existe,<br/>está pendiente y<br/>no tiene OC activa?<br/>RN-01 / RN-20"}
  B -- No --> X1[/Error: recomendación no disponible/]
  B -- Sí --> C[Buscar condiciones del artículo]
  C --> D{"¿Condición activa y vigente?<br/>RN-03"}
  D -- No --> X2[/Error: sin proveedor elegible<br/>notificar al comprador/]
  D -- Sí --> E{"¿Proveedor activo<br/>y aprobado?<br/>RN-02"}
  E -- No --> X2
  E -- Sí --> F{"¿Hoy + lead time<br/><= fecha requerida?<br/>RN-06"}
  F -- No --> X2
  F -- Sí --> G["Elegir la de menor precio pactado<br/>desempate: menor lead time<br/>RN-06"]
  G --> H["Precio = precio pactado<br/>RN-04"]
  H --> I["Cantidad = redondeo a lote mínimo y múltiplo<br/>RN-05"]
  I --> J[Crear OC en borrador<br/>ligada a la recomendación]
  J --> K[Marcar recomendación como en_oc<br/>y registrar en bitácora]
  K --> L([Fin: borrador creado])
```

## 3. Flujo: aprobación y envío

```mermaid
flowchart TD
  A([Borrador revisado por el comprador]) --> B{"¿Estatus = borrador?<br/>RN-10"}
  B -- No --> X1[/Error de estado/]
  B -- Sí --> C[Enviar a aprobación<br/>guardar fecha y hora]
  C --> D{"¿Usuario con rol APROBADOR?<br/>RN-09"}
  D -- No --> X2[/Bloquear/]
  D -- Sí --> E{"¿Aprobador = creador?<br/>RN-08"}
  E -- Sí --> X3[/Bloquear: segregación de funciones/]
  E -- No --> F{¿Aprueba?}
  F -- No --> G{"¿Indicó motivo?<br/>RN-11"}
  G -- No --> X4[/Error: motivo obligatorio/]
  G -- Sí --> H[Estatus = rechazada<br/>recomendación regresa a pendiente]
  H --> Z1([Fin: rechazada])
  F -- Sí --> I[Estatus = aprobada<br/>guardar aprobada_por y fecha]
  I --> J["Monto = suma cantidad x precio pactado<br/>Fecha entrega = hoy + lead time<br/>Fecha pago = entrega + días de crédito<br/>RN-13"]
  J --> K[Crear compromiso de pago]
  K --> L{"¿Estatus = aprobada?<br/>RN-12"}
  L -- No --> X5[/No se puede enviar/]
  L -- Sí --> M[Enviar OC al proveedor<br/>estatus = enviada]
  M --> Z2([Fin: OC aprobada, enviada<br/>y comprometida en A/P])
```

## 4. Flujo: factura y pago

```mermaid
flowchart TD
  A([Llega la factura]) --> B{"¿Precio facturado<br/>= precio pactado?<br/>RN-15"}
  B -- Sí --> E[Compromiso pasa a facturado]
  B -- No --> C[Registrar variación en variaciones_precio<br/>y ajustar costo de inventario]
  C --> D{"¿Variación > tolerancia (5 %)?"}
  D -- Sí --> D1[Marcar para revisión de A/P]
  D -- No --> E
  D1 --> E
  E --> F{"¿Usuario con rol TESORERO?<br/>RN-16"}
  F -- No --> X1[/Bloquear pago/]
  F -- Sí --> G{"¿Pagador distinto al creador<br/>y al aprobador?"}
  G -- No --> X2[/Bloquear: segregación de funciones/]
  G -- Sí --> H[Registrar pago real<br/>compromiso = pagado]
  H --> Z([Fin])
```
