# Documentación Funcional — Gestión de Despacho y Picking

Proyecto Integrador ERP Inteligente · Issue #220 · Matrícula 181662
Repositorio: `jesusrevilla/ERP-simulator` (rama de trabajo `feature/181662`, fork `tacodepastor25/ERP-simulator`)

## 1. Objetivo y alcance

Optimizar el flujo de despacho mediante la automatización de listas de surtido (picking), la consolidación de inventario disponible en tiempo real y el apoyo de IA para la generación de rutas inteligentes de recolección, reduciendo los tiempos de ciclo y garantizando la precisión en las entregas a clientes.

**Alcance:** desde la confirmación del pedido de venta hasta la entrega de la mercancía consolidada a Transporte / Logística, incluyendo generación de la lista de picking, recolección con ruta optimizada, verificación, embalaje, rebaja de existencias y generación de documentos de salida.

**Fuera de alcance:** compras y aprovisionamiento, facturación y cuentas por cobrar, y la operación de los vehículos de guiado automático (AGV) más allá de su supervisión.

## 2. Actores

- **Ventas / Atención a Clientes:** genera o confirma el pedido.
- **Encargado de Almacén / Supervisor:** asigna las olas de picking y supervisa el despacho.
- **Operador de Almacén / Surtidor:** ejecuta la recolección física.
- **Despachador / Verificador:** revisa, empaca y libera la mercancía.
- **Transporte / Logística:** recibe la mercancía consolidada.
- **Agente de IA / ERP:** agrupa pedidos, optimiza rutas y rebaja existencias.

## 3. Proceso TO-BE

El proceso optimizado sustituye el flujo manual actual (listas impresas, recorridos sin ruta y verificación visual) por un flujo automatizado. El diagrama formal está en `diagrama-bpmn-to-be.bpmn`; el diagrama AS-IS está en `diagrama-bpmn-as-is.bpmn`.

```mermaid
graph TD
    Inicio((Pedido de venta confirmado)) --> ATP[Calcular disponibilidad ATP - RN01]
    ATP --> GW_ATP{¿ATP positivo?}
    GW_ATP -->|No| Backorder[Emitir advertencia de backorder y bloquear salida]
    Backorder --> FinNo((Operación detenida))
    GW_ATP -->|Sí| Reserva[Reservar stock por ubicación: pasillo, rack, nivel - RN04]
    Reserva --> Ruta[Agrupar pedidos por zonas y trazar ruta óptima - Agente IA - RN05]
    Ruta --> Recolectar[Ejecutar recolección con ruta optimizada - Surtidor - RN08]
    Recolectar --> Validar[Validar surtido con lectura RFID y lote/serie - RN02]
    Validar --> GW_Val{¿Surtido validado?}
    GW_Val -->|No| Corregir[Corregir surtido]
    Corregir --> Recolectar
    GW_Val -->|Sí| Rebajar[Rebajar existencias en tiempo real y generar documentos de salida - RN09]
    Rebajar --> FinSi((Pedido despachado))
```

## 4. Requerimientos funcionales

- **RF01 — Confirmación y ATP:** Al confirmar un pedido de venta, el ERP calcula la disponibilidad ATP de cada artículo (RN01). Si el ATP es insuficiente, el pedido queda en backorder y no se genera lista de picking (RN10).
- **RF02 — Reserva por ubicación:** El ERP reserva el stock por ubicación física (pasillo, rack, nivel y posición) y lo marca como comprometido (RN04).
- **RF03 — Wave picking con IA:** El Agente de IA agrupa los pedidos pendientes por zonas cercanas y genera olas de picking con una ruta optimizada por ola (RN05).
- **RF04 — Lista de picking:** El ERP genera la lista de surtido de cada ola con artículos, cantidades, lotes y la ruta optimizada, y permite asignarla a un Surtidor (UC-01).
- **RF05 — Recolección con registro:** El Surtidor ejecuta la recolección siguiendo la ruta y registra cada toma con lectura RFID o escaneo; los artículos por lote exigen número de lote y caducidad (RN02, RN06, RN08).
- **RF06 — Verificación:** El Despachador verifica el surtido contra la lista del sistema. Sin verificación correcta no hay despacho (RN07).
- **RF07 — Rebaja y documentos:** Tras la validación, el ERP rebaja las existencias en tiempo real y genera la nota de envío o remisión de salida (RN09).
- **RF08 — Inmutabilidad:** Todo movimiento genera un documento inmutable, cancelable solo con documento de reversión (RN03).
- **RF09 — Trazabilidad:** Cada toma y cada movimiento quedan registrados con lote/serie cuando aplica (RN02), y la asignación de ruta queda registrada como evento `EVT-L3-8823 Asignacion_Ruta_Picking`.
- **RF10 — Consulta de KPIs:** El ERP reporta los KPIs de la matriz (`kpis-despacho-picking.md`) por ola, turno y semana.

## 5. Reglas de negocio

Ver `reglas-de-negocio-despacho-picking.md` (RN01–RN03 del módulo de Inventario y RN04–RN10 de despacho y picking).

## 6. Casos de uso

Ver `casos-de-uso-despacho-picking.md`: UC-01 Generar lista de picking, UC-02 Ejecutar surtido y UC-03 Verificar y despachar pedido.

## 7. KPIs

Ver `kpis-despacho-picking.md`: KPI-01 tiempo de ciclo de picking, KPI-02 tasa de precisión del surtido, KPI-03 pedidos preparados por hora por operador y KPI-04 tiempo de permanencia en rampa.

## 8. Datos — tablas y campos clave

| Tabla | Campos clave |
|---|---|
| Pedidos | IdPedido, IdCliente, FechaConfirmacion, Estado (Confirmado / En surtido / Despachado / Backorder) |
| Detalle de Pedido | IdPedido, ItemCode, Cantidad, CantidadReservada, Lote, FechaCaducidad |
| Ubicaciones | IdUbicacion, Pasillo, Rack, Nivel, Posición, IdAlmacen |
| Guías de Salida | IdGuia, IdPedido, FechaSalida, IdTransporte, Documento (nota de envío / remisión) |

Las tablas del módulo de Inventario (Maestro de Artículos, movimientos, asientos contables) se describen en `Inventario/inventario_requerimientos.md` (integridad ID01–ID03).

## 9. Eventos de integración (ANSI/ISA-95)

El registro de eventos del dominio "Gestión de Almacenes y Logística (WMS/ERP)" está en `Inventario/181662`. Los eventos relevantes para este proceso son:

- **EVT-L4-9901 Orquestacion_Aprovisionamiento:** solicitud de pedido a nivel corporativo (Nivel 4, ERP).
- **EVT-L3-8823 Asignacion_Ruta_Picking:** asignación de ruta optimizada de recolección (Nivel 3, WMS); se genera en UC-01.
- **EVT-L2-7745 Supervision_Trafico_AGV:** supervisión del tráfico de AGV (Nivel 2, SCADA).
- **EVT-L1-6650 Lectura_Identificacion_Fisica:** lectura RFID de identificación física (Nivel 1, PLC); se genera en UC-02.
- **EVT-L0-5512 Transicion_Estado_Sensor:** cambio de estado de sensor fotoeléctrico (Nivel 0).

## 10. Pruebas

Pruebas existentes del módulo de Inventario (`inventario_requerimientos.md`): PU01 (ATP = 12 con stock 10, compras 5 y ventas 3), PU02 (lote inexistente → HTTP 400 `InvalidBatchNumber`), PU03 (conversión UoM 1 caja = 50 piezas), PF01 (pedido con ATP positivo y stock 0 → se guarda con advertencia de backorder), PF02 (artículo seriado sin número de serie → la interfaz detiene la acción).

Pruebas nuevas de despacho y picking:

- **PF03 — Wave picking:** Crear 3 pedidos en zonas cercanas y 1 en zona lejana. Validar que el Agente de IA agrupa los 3 cercanos en una ola y deja fuera el lejano, y que la ola tiene una sola ruta optimizada.
- **PF04 — Verificación bloquea el despacho:** Surtir un pedido con una cantidad incorrecta a propósito. Validar que la verificación lo detecta, el pedido no se despacha y el sistema exige corregir el surtido (RN07).

## 11. Criterios de aceptación

- Documentación completa según la plantilla oficial del proyecto integrador.
- Flujo de surtido y despacho modelado formalmente en BPMN (`diagrama-bpmn-as-is.bpmn` y `diagrama-bpmn-to-be.bpmn`).
- Reglas de negocio e integración funcional con IA y Base de Datos bien estructuradas.
- KPIs operativos definidos puntualmente.
- Pull Request generado correctamente en GitHub desde la rama `feature/181662` y vinculado al issue #220.
