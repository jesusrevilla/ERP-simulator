# Diagramas de Flujo Operativos

## 1. Flujo de Consumo de Pronósticos (Forecast Consumption) y Demanda Neta
Evita la sobreproducción al tomar el valor máximo entre el pronóstico y los pedidos reales del mismo periodo (`YYYY-MM`).

```mermaid
flowchart TD
    A([Inicio: Periodo YYYY-MM]) --> B[Cargar Forecast de Ventas del Producto]
    B --> C[Consultar Pedidos Reales Confirmados del Periodo]
    C --> D{¿Pedidos Reales > Forecast?}
    D -- Sí --> E[Demanda Bruta = Pedidos Reales]
    D -- No --> F[Demanda Bruta = Forecast]
    E --> G[Calcular Disponible: stock_fisico - stock_reservado + stock_transito]
    F --> G
    G --> H[Demanda Neta = Demanda Bruta - Disponible]
    H --> I{¿Demanda Neta > 0?}
    I -- No --> J([Fin: Sin requerimiento de producción])
    I -- Sí --> K[Generar Propuesta de OP y Explosión BOM]
    K --> L([Fin: Requerimientos enviados a MRP])
```

## 2. Flujo de Validación de Recepción y Autorización de Pago de OC
Garantiza el control interno impidiendo pagos sin confirmación física en almacén.

```mermaid
flowchart TD
    A([Inicio: Solicitud de Pago de OC]) --> B{¿Usuario tiene rol Finanzas?}
    B -- No --> C[Rechazar operación y registrar alerta RBAC]
    B -- Sí --> D{¿Estado OC es Recibida completa?}
    D -- No --> E[Bloquear pago: Mercancía pendiente de recepción]
    D -- Sí --> F[Iniciar transacción atómica]
    F --> G[Actualizar estado OC a Pagada y bloquear edición]
    G --> H([Fin: Pago autorizado e inmutable])
    C --> I([Fin: Operación denegada])
    E --> I
```
