### A/R&A/P - 181585

- Matrícula: 181585
- Módulo: A/R y A/P (carpeta AR&AP)
- Proceso: cuentas por pagar, desde que llega la factura del proveedor hasta que se paga y se cierra

#### 1. Descripción del proceso
Cuando Compras recibe mercancía, el proveedor manda su factura. Cuentas por pagar la compara contra la orden de compra (OC) y la recepción, y si coincide la registra como deuda con su fecha de vencimiento. Después se programa el pago, Tesorería lo aprueba y se aplica. La factura se cierra cuando su saldo llega a 0.

El módulo ya tiene las funciones registrar_recepcion, registrar_factura_proveedor y aplicar_pago_proveedor en funciones.sql, pero les falta revisar duplicados, generar asientos y programar los pagos, así que aquí se propone completar eso y dejar a un agente las decisiones que se repiten cada semana.

#### 2. Diagrama BPMN

```mermaid
flowchart TB
    subgraph PRV["Pool: Proveedor"]
        direction LR
        V1("Envía mercancía<br/>y factura")
        V2(("✉ Recibe<br/>pago"))
    end

    subgraph ERP["Pool: ERP - Cuentas por pagar"]
        direction TB
        subgraph COM["Lane: Compras / Almacén"]
            direction LR
            C1(("Mercancía<br/>recibida")) --> C2("Registrar recepción<br/>desde la OC")
            C3("Aclarar diferencia<br/>con el proveedor")
        end
        subgraph AG["Lane: Agente"]
            direction LR
            A1{"¿Factura<br/>duplicada?"}
            PX((("Factura<br/>rechazada")))
            A2{"3-way match:<br/>¿OC, recepción y<br/>factura coinciden?"}
            A3("Clasificar diferencia:<br/>precio o cantidad")
            P1("Registrar factura (Abierta)<br/>y su asiento")
            A4(("⏱ Corte<br/>semanal"))
            A5("Proponer lote de pagos<br/>por fecha de vencimiento")
        end
        subgraph CXP["Lane: Tesorería / Cuentas por pagar"]
            direction LR
            T1{"¿Tesorería<br/>aprueba el lote?"}
            P2("Aplicar pago<br/>y su asiento")
            P3{"¿Saldo = 0?"}
            P4("Cerrar factura")
            PE((("Factura<br/>pagada")))
        end
        COM ~~~ AG ~~~ CXP
    end

    V1 -.->|"✉ mercancía"| C1
    V1 -.->|"✉ factura"| A1
    C2 --> A1
    A1 -->|Sí| PX
    A1 -->|No| A2
    A2 -->|No| A3 --> C3
    C3 -.->|"✉ aclaración"| V1
    A2 -->|Sí| P1 --> A4 --> A5 --> T1
    T1 -->|No| A4
    T1 -->|Sí| P2 --> P3
    P2 -.->|"✉ pago"| V2
    P3 -->|No| A4
    P3 -->|Sí| P4 --> PE

    classDef start fill:#D7F5DD,stroke:#1E8E3E,stroke-width:2px,color:#0B3D1A;
    classDef inter fill:#FFF4CE,stroke:#C69500,stroke-width:2px,color:#3D2E00;
    classDef finish fill:#FADBD8,stroke:#C5221F,stroke-width:3px,color:#5A0E0B;
    classDef task fill:#E8F0FE,stroke:#1A73E8,color:#0B1F3A;
    classDef gate fill:#FFF9E6,stroke:#B06000,color:#3D2E00;
    class C1 start;
    class V2,A4 inter;
    class PE,PX finish;
    class V1,C2,C3,A3,A5,P1,P2,P4 task;
    class A1,A2,P3,T1 gate;
```

#### 3. Diagrama de flujo: validación de la factura
Es el orden en que registrar_factura_proveedor revisa la factura, con una revisión de duplicados al inicio que hoy no existe.

```mermaid
flowchart TD
    I(["Llega factura del proveedor"]) --> D{"¿Ya existe una factura<br/>del mismo proveedor<br/>con el mismo folio?"}
    D -->|Sí| R0["Rechazar: factura duplicada"]
    D -->|No| PR{"¿Precio = precio de la OC?"}
    PR -->|No| R1["Rechazar: precio no coincide"]
    PR -->|Sí| PE{"¿Cantidad ≤ pendiente<br/>de facturar en la OC?"}
    PE -->|No| R2["Rechazar: excede lo pendiente"]
    PE -->|Sí| RC{"¿Cantidad ≤ recibido?"}
    RC -->|No| R3["Rechazar: excede lo recibido"]
    RC -->|Sí| OK["Registrar factura Abierta<br/>saldo = total<br/>vencimiento = fecha + días de crédito"]
    R0 & R1 & R2 & R3 --> B["Guardar el rechazo en bitácora"]
    OK --> F(["Fin"])
    B --> F
```

#### 4. Casos de uso

```mermaid
flowchart LR
    PRO(("Proveedor"))
    COMP(("Compras /<br/>Almacén"))
    CXPA(("Cuentas<br/>por pagar"))
    TESO(("Tesorería"))
    FIN(("Finanzas"))
    AGE(("Agente"))

    subgraph SIS["ERP - Cuentas por pagar"]
        U1(["CU-01 Registrar recepción"])
        U2(["CU-02 Registrar factura con 3-way match"])
        U3(["CU-03 Resolver diferencia"])
        U4(["CU-04 Proponer lote de pagos"])
        U5(["CU-05 Aprobar y aplicar pagos"])
        U6(["CU-06 Consultar antigüedad de saldos"])
    end

    COMP --- U1
    CXPA --- U2
    AGE --- U2
    COMP --- U3
    PRO --- U3
    AGE --- U4
    TESO --- U5
    CXPA --- U5
    FIN --- U6
    AGE --- U6
```

| ID | Caso de uso | Actor | Precondición | Resultado |
| :--- | :--- | :--- | :--- | :--- |
| CU-01 | Registrar recepción | Compras / Almacén | OC Abierta | Se suma lo recibido a la línea de la OC |
| CU-02 | Registrar factura con 3-way match | Cuentas por pagar, Agente | Recepción registrada | Factura Abierta con saldo y vencimiento, o rechazo con su motivo |
| CU-03 | Resolver diferencia | Compras, Proveedor | Factura rechazada por precio o cantidad | Factura corregida o nota de crédito |
| CU-04 | Proponer lote de pagos | Agente | Facturas Abiertas | Lista de facturas a pagar en la semana, ordenada por vencimiento |
| CU-05 | Aprobar y aplicar pagos | Tesorería, Cuentas por pagar | Lote propuesto | Pagos aplicados; la factura se cierra al llegar a saldo 0 |
| CU-06 | Consultar antigüedad de saldos | Finanzas, Agente | Facturas Abiertas | Saldos vencidos por rango (1–30, 31–60, 61–90 y más de 90 días) |

#### 5. Reglas de negocio

Las que ya cumple el módulo en funciones.sql:

1. El precio de la factura debe ser igual al de la OC.
2. No se puede facturar más de lo pendiente en la OC ni más de lo recibido.
3. Vencimiento = fecha de la factura + días de la condición de pago.
4. Un pago no puede ser mayor al saldo de la factura.
5. Saldo = total − pagos aplicados. Con saldo 0 la factura pasa a Cerrada (C).

Las que se proponen:

6. No se acepta una factura con el mismo folio del proveedor que otra ya registrada para ese proveedor.
7. Todo rechazo de factura se guarda en la bitácora con su motivo.
8. Cada factura y cada pago generan su asiento. La factura carga Inventario e IVA acreditable y abona Proveedores, y el pago carga Proveedores y abona Bancos.
9. Ningún pago se aplica sin aprobación de Tesorería.
10. Un proveedor inactivo no puede recibir nuevas facturas ni pagos.

#### 6. KPIs

| KPI | Fórmula | Meta | Fuente |
| :--- | :--- | :--- | :--- |
| Facturas aceptadas a la primera | Facturas aceptadas ÷ (aceptadas + rechazadas) × 100 | ≥ 95 % | facturas_proveedor, bitacora |
| Pagos a tiempo | Facturas cerradas con último pago ≤ vencimiento ÷ facturas cerradas × 100 | ≥ 95 % | facturas_proveedor, pagos, pago_aplicacion |
| Días promedio de pago | Promedio de (fecha del último pago − fecha de la factura) | Igual a la condición de pago ± 2 días | facturas_proveedor, pagos |
| Días de recepción a factura | Promedio de (fecha de la factura − fecha de la recepción) | ≤ 3 días | facturas_proveedor, recepciones |
| Saldo vencido | Saldo con más de 30 días vencido ÷ saldo total por pagar × 100 | ≤ 5 % | facturas_proveedor |
| Facturas duplicadas pagadas | Número de facturas pagadas dos veces | 0 | facturas_proveedor |

#### 7. Relación con Inteligencia Artificial
Estas son las decisiones que puede tomar el agente. En los pagos solo propone, la aprobación siempre la da Tesorería.

| Proceso | Regla | Entonces |
| :--- | :--- | :--- |
| Registro de factura | Si la factura coincide con la OC y la recepción en artículo, cantidad y precio, y no está duplicada | Registrarla sin intervención y avisar a Cuentas por pagar |
| Registro de factura | Si no coincide | Rechazarla, decir si la diferencia es de precio o de cantidad y mandarla a Compras |
| Duplicados | Si ya existe una factura del mismo proveedor con el mismo folio | Bloquearla y alertar a Cuentas por pagar |
| Programación de pagos | Cada semana, si una factura está Abierta y vence en 7 días o menos | Incluirla en el lote de pagos propuesto, ordenado por vencimiento |
| Cobranza del proveedor | Si una factura venció y tiene saldo | Alertar a Finanzas con los días de atraso |
| Recepciones sin factura | Si hay mercancía recibida sin facturar por más de 5 días | Recordar a Compras que pida la factura al proveedor |
| Evaluación de proveedores | Si un proveedor tiene más del 10 % de sus facturas rechazadas en 90 días | Marcarlo para revisión de Compras |

#### 8. Relación con Base de Datos

La información ya existe en tablas.sql: ordenes_compra, oc_linea, recepciones, recepcion_linea, facturas_proveedor, factura_proveedor_linea, pagos, pago_aplicacion, notas_credito_proveedor, proveedores y bitacora. Los asientos van en asientos_contables y detalle_asiento, de miriam_contabilidad.sql.

Lo que hay que cambiar:

* condiciones_pago no tiene la columna codigo que usa registrar_factura_proveedor. Hay que agregarla o cambiar la función para que busque por id_condicion.
* facturas_proveedor necesita folio_proveedor con UNIQUE (proveedor_id, folio_proveedor) para detectar duplicados, porque hoy solo guarda el folio interno (FP-000001).
* Una tabla programacion_pagos (factura, monto, fecha programada, estatus y quién aprobó) para el lote semanal.
* Que registrar_factura_proveedor y aplicar_pago_proveedor llenen asientos_contables y detalle_asiento.
* Que los rechazos se guarden en bitacora.

Para sacar los KPIs y que el agente tenga con qué decidir hacen falta cinco consultas. Todas salen de las tablas que ya existen, así que no hay que crear nada nuevo para tenerlas:

* Facturas por vencer en los próximos 7 días, porque con ella el agente arma cada semana el lote de pagos que aprueba Tesorería, ordenado por fecha de vencimiento, y así no se paga tarde ni antes de tiempo.
* Antigüedad de saldos vencidos por proveedor, separada en 1 a 30, 31 a 60, 61 a 90 y más de 90 días, porque Finanzas necesita ver a quién se le debe y desde cuándo, y de aquí sale el KPI de saldo vencido a más de 30 días.
* Mercancía recibida sin facturar, porque mientras el proveedor no mande la factura esa deuda no aparece en el saldo por pagar, y con esta consulta el agente le recuerda a Compras que la pida.
* Pagos a tiempo y días promedio de pago, porque la única forma de saber si se paga dentro de la condición de pago es comparar la fecha del último pago contra el vencimiento y contra la fecha de la factura, y de ahí salen dos de los KPIs.
* Días de recepción a factura, porque mide cuánto tarda en llegar la factura después de recibir la mercancía, y si pasa de 3 días la deuda se queda esos días sin registrar y el saldo por pagar no cuadra con lo que ya entró al almacén.

#### 9. Evidencias
* Prueba de las funciones actuales en PostgreSQL 16, con una OC de 10 SSD a $1,000 y 8 recibidos:

| Función | Datos | Resultado |
| :--- | :--- | :--- |
| registrar_recepcion | 8 SSD | Recepción REC-000001; la OC queda con 2 pendientes |
| registrar_factura_proveedor | 10 SSD a $1,000 | Rechazada: excede lo recibido (8) |
| registrar_factura_proveedor | 8 SSD a $1,050 | Rechazada: el precio no coincide con la OC |
| registrar_factura_proveedor | 8 SSD a $1,000 | Error: *column "codigo" does not exist* en condiciones_pago. Con la columna agregada: factura FP-000001 por $9,280 |
| aplicar_pago_proveedor | $5,000 | Pago PG-000001; saldo $4,280 |
| aplicar_pago_proveedor | $5,000 | Rechazado: mayor al saldo ($4,280) |
| aplicar_pago_proveedor | $4,280 | Pago PG-000002; saldo $0 y factura Cerrada |
* Eventos_ISA95.json, con los eventos del ciclo de compra (RecepcionRegistrada, ConciliacionTresViasValidada, FacturaProveedorCreada y PagoProveedorAplicado).
* Requerimientos_y_Diagramas.md, con los requerimientos y reglas del equipo de donde parte este proceso.
