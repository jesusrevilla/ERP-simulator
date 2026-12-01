# Casos de uso – Generación y aprobación de órdenes de compra

**Matrícula:** 181779

## 1. Diagrama de casos de uso

```mermaid
flowchart LR
  MRP([Planeación MRP])
  AGE([Agente inteligente])
  COM([Comprador])
  APR([Aprobador de compras])
  PRO([Proveedor])
  ALM([Almacén])
  CXP([Cuentas por pagar])
  TES([Tesorería])

  subgraph ERP["ERP – Módulo de Compras y A/P"]
    UC1((UC-01<br/>Generar borrador<br/>de OC))
    UC2((UC-02<br/>Revisar borrador))
    UC3((UC-03<br/>Enviar a aprobación))
    UC4((UC-04<br/>Aprobar OC))
    UC5((UC-05<br/>Rechazar OC))
    UC6((UC-06<br/>Enviar OC al<br/>proveedor))
    UC7((UC-07<br/>Registrar compromiso<br/>de pago))
    UC8((UC-08<br/>Consultar compromisos<br/>de pago))
    UC9((UC-09<br/>Registrar recepción))
    UC10((UC-10<br/>Registrar factura y<br/>variación de precio))
    UC11((UC-11<br/>Mantener condiciones<br/>de compra))
    UC12((UC-12<br/>Cancelar OC))
    UC13((UC-13<br/>Registrar pago))
  end

  MRP --- UC1
  AGE --- UC1
  COM --- UC2
  COM --- UC3
  COM --- UC6
  COM --- UC11
  COM --- UC12
  APR --- UC4
  APR --- UC5
  PRO --- UC6
  ALM --- UC9
  CXP --- UC10
  CXP --- UC8
  TES --- UC8
  TES --- UC13
  UC4 -. incluye .-> UC7
```

## 2. Resumen

| ID | Caso de uso | Actor principal | Actores secundarios | Reglas |
|---|---|---|---|---|
| UC-01 | Generar borrador de OC desde el MRP | Agente inteligente | Planeación (MRP) | RN-01 a RN-07, RN-20 |
| UC-02 | Revisar borrador | Comprador | – | RN-04, RN-19 |
| UC-03 | Enviar a aprobación | Comprador | – | RN-10 |
| UC-04 | Aprobar OC | Aprobador | Sistema (A/P) | RN-08, RN-09, RN-10 |
| UC-05 | Rechazar OC | Aprobador | Planeación (MRP) | RN-08, RN-11 |
| UC-06 | Enviar OC al proveedor | Comprador | Proveedor | RN-12 |
| UC-07 | Registrar compromiso de pago | Sistema (automático al aprobar) | Cuentas por pagar | RN-13 |
| UC-08 | Consultar compromisos de pago | Tesorería | Cuentas por pagar | RN-13 |
| UC-09 | Registrar recepción | Almacén | – | RN-14 |
| UC-10 | Registrar factura y variación de precio | Cuentas por pagar | Proveedor | RN-15 |
| UC-11 | Mantener condiciones de compra | Comprador | – | RN-03 |
| UC-12 | Cancelar OC | Comprador | Aprobador | RN-17 |
| UC-13 | Registrar pago | Tesorería | Cuentas por pagar | RN-16 |

## 3. Especificación de los casos principales

### UC-01 Generar borrador de OC desde el MRP

| Campo | Descripción |
|---|---|
| Actor principal | Agente inteligente |
| Disparador | El MRP emite una recomendación con estatus `pendiente` |
| Precondiciones | Existe al menos una condición de compra vigente para el artículo |
| Flujo principal | 1. El agente lee la recomendación.<br>2. Busca condiciones vigentes de proveedores activos y aprobados que lleguen antes de la fecha requerida.<br>3. Elige la de menor precio pactado (desempate: menor lead time).<br>4. Toma el precio pactado.<br>5. Redondea la cantidad a lote mínimo y múltiplo.<br>6. Crea la OC en `borrador` ligada a la recomendación.<br>7. Marca la recomendación como `en_oc` y registra en bitácora. |
| Flujo alterno A | No hay proveedor elegible: no se crea OC y se notifica al comprador (RN-06). |
| Flujo alterno B | La recomendación ya tiene OC activa: se rechaza el intento (RN-20). |
| Postcondiciones | OC en `borrador`; recomendación `en_oc` |

### UC-04 Aprobar OC

| Campo | Descripción |
|---|---|
| Actor principal | Aprobador de compras |
| Precondiciones | OC en `pendiente_aprobacion`; el usuario tiene rol `APROBADOR` |
| Flujo principal | 1. El aprobador abre la OC pendiente.<br>2. Revisa proveedor, precio, cantidad y monto.<br>3. Aprueba.<br>4. El sistema guarda `aprobada_por` y `aprobada_en`.<br>5. Calcula fecha de entrega y fecha estimada de pago.<br>6. Incluye UC-07 (crea el compromiso de pago). |
| Flujo alterno A | El aprobador es quien creó la OC: se bloquea (RN-08), a nivel de función y de restricción en base de datos. |
| Flujo alterno B | El usuario no tiene rol de aprobador: se bloquea (RN-09). |
| Postcondiciones | OC `aprobada`; compromiso de pago `comprometido` |

### UC-05 Rechazar OC

| Campo | Descripción |
|---|---|
| Actor principal | Aprobador de compras |
| Precondiciones | OC en `pendiente_aprobacion` |
| Flujo principal | 1. El aprobador indica el motivo.<br>2. El sistema marca la OC como `rechazada`.<br>3. La recomendación regresa a `pendiente` para que el MRP/agente la reevalúe. |
| Flujo alterno | Sin motivo: error (RN-11). |

### UC-07 Registrar compromiso de pago

| Campo | Descripción |
|---|---|
| Actor principal | Sistema (automático) |
| Disparador | Aprobación de la OC (UC-04) |
| Flujo principal | 1. Suma `cantidad × precio pactado` de las líneas.<br>2. Calcula `fecha_entrega = aprobación + lead time`.<br>3. Calcula `fecha_estimada_pago = fecha_entrega + días de crédito`.<br>4. Inserta el registro en `compromisos_pago`. |
| Postcondiciones | Tesorería ve monto y fecha en `v_compromisos_pago` desde la aprobación, no desde la factura |
