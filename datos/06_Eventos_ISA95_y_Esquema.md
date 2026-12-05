# Catálogo de eventos del proceso MRP (enfoque ISA-95)

**Issue:** #230  
**Matrícula:** 181591  
**Versión del catálogo:** 1.0.0  

> Contrato propuesto inspirado en ISA-95 para documentar eventos de integración. Debe alinearse con los nombres, productores y consumidores reales de la implementación antes de conectarse a servicios productivos.

## Envolvente común

Cada evento deberá transportar `eventId`, `eventType`, `occurredAt`, `source`, `correlationId`, actor, planta y `payload`. El `eventId` debe ser único; `correlationId` permite seguir una operación de extremo a extremo.

## Eventos propuestos

| Código | Tipo | Disparador | Consumidor principal |
|---|---|---|---|
| EVT-MRP-001 | `MRP_CALCULATION_STARTED` | Inicia una corrida y obtiene candado. | Servicio MRP / auditoría |
| EVT-OC-001 | `PURCHASE_ORDER_PROPOSED` | MRP detecta compra necesaria y valida proveedor/condiciones. | Compras / IA de alertas |
| EVT-ALM-001 | `MATERIAL_RECEIVED` | Almacén registra recepción parcial o total. | Inventario / trazabilidad |
| EVT-OP-001 | `PRODUCTION_ORDER_CLOSED` | OP termina ruta, Backflush y cierre ACID. | Producción / analítica / auditoría |

## Catálogo completo (JSON)

```json
{
  "schemaVersion": "1.0.0",
  "standard": "ISA-95-inspired",
  "note": "Catalogo propuesto para intercambio de eventos del proceso. Ajustar nombres y contratos a la implementacion del proyecto.",
  "commonEnvelope": {
    "eventId": "UUID",
    "eventType": "string",
    "occurredAt": "ISO-8601 UTC timestamp",
    "source": "erp-simulator",
    "correlationId": "UUID or trace identifier",
    "actor": {
      "actorId": "string",
      "role": "string"
    },
    "plantCode": "string",
    "payload": "event-specific object"
  },
  "events": [
    {
      "eventCode": "EVT-MRP-001",
      "eventType": "MRP_CALCULATION_STARTED",
      "trigger": "El planeador inicia un calculo MRP y obtiene el candado de ejecucion.",
      "payload": {
        "runId": "UUID",
        "planningHorizon": {
          "from": "YYYY-MM-DD",
          "to": "YYYY-MM-DD"
        },
        "demandSource": "string",
        "idempotencyKey": "string"
      },
      "consumer": "Servicio MRP / auditoria"
    },
    {
      "eventCode": "EVT-OC-001",
      "eventType": "PURCHASE_ORDER_PROPOSED",
      "trigger": "El calculo MRP determina necesidad de compra y valida proveedor y terminos.",
      "payload": {
        "purchaseOrderId": "UUID",
        "supplierCode": "string",
        "status": "DRAFT|PENDING_APPROVAL|SENT",
        "currency": "string",
        "items": [
          {
            "materialCode": "string",
            "netRequirement": "decimal",
            "moq": "decimal",
            "mpq": "decimal",
            "orderQuantity": "decimal",
            "leadTimeWorkingDays": "integer",
            "promisedDate": "YYYY-MM-DD"
          }
        ],
        "fixedHorizonUntil": "YYYY-MM-DD"
      },
      "consumer": "Compras / agente IA de alertas"
    },
    {
      "eventCode": "EVT-ALM-001",
      "eventType": "MATERIAL_RECEIVED",
      "trigger": "Almacen valida una recepcion parcial o total contra una OC.",
      "payload": {
        "receiptId": "UUID",
        "purchaseOrderId": "UUID",
        "supplierCode": "string",
        "warehouseCode": "string",
        "items": [
          {
            "materialCode": "string",
            "orderedQuantity": "decimal",
            "previouslyReceived": "decimal",
            "receivedNow": "decimal",
            "remainingQuantity": "decimal"
          }
        ],
        "kardexMovementIds": [
          "UUID"
        ]
      },
      "consumer": "Inventario / trazabilidad"
    },
    {
      "eventCode": "EVT-OP-001",
      "eventType": "PRODUCTION_ORDER_CLOSED",
      "trigger": "La OP completa su ruta, Backflush y cierre transaccional ACID.",
      "payload": {
        "productionOrderId": "UUID",
        "bomSnapshotId": "UUID",
        "routeSnapshotId": "UUID",
        "producedQuantity": "decimal",
        "scrapQuantity": "decimal",
        "operationsCompleted": "integer",
        "consumedMaterials": [
          {
            "materialCode": "string",
            "quantity": "decimal"
          }
        ],
        "kardexMovementIds": [
          "UUID"
        ],
        "auditRecordId": "UUID"
      },
      "consumer": "Produccion / IA analitica / auditoria"
    }
  ]
}
```

## Esquema de la envolvente (JSON Schema)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/erp-mrp/event-envelope.schema.json",
  "title": "ERP MRP Event Envelope",
  "type": "object",
  "required": [
    "schemaVersion",
    "eventId",
    "eventType",
    "occurredAt",
    "source",
    "correlationId",
    "actor",
    "plantCode",
    "payload"
  ],
  "properties": {
    "schemaVersion": {
      "type": "string",
      "const": "1.0.0"
    },
    "eventId": {
      "type": "string",
      "format": "uuid"
    },
    "eventType": {
      "type": "string",
      "enum": [
        "MRP_CALCULATION_STARTED",
        "PURCHASE_ORDER_PROPOSED",
        "MATERIAL_RECEIVED",
        "PRODUCTION_ORDER_CLOSED"
      ]
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "source": {
      "type": "string",
      "const": "erp-simulator"
    },
    "correlationId": {
      "type": "string",
      "minLength": 1
    },
    "actor": {
      "type": "object",
      "required": [
        "actorId",
        "role"
      ],
      "properties": {
        "actorId": {
          "type": "string"
        },
        "role": {
          "type": "string"
        }
      },
      "additionalProperties": false
    },
    "plantCode": {
      "type": "string",
      "minLength": 1
    },
    "payload": {
      "type": "object"
    }
  },
  "additionalProperties": false
}
```

## Reglas de publicación y consumo

1. Publicar eventos de integración después de confirmar el `COMMIT` transaccional, preferentemente mediante patrón Outbox.
2. Consumidores idempotentes: registrar `eventId` procesado y no repetir efectos ante reintentos.
3. Mantener orden lógico mediante `occurredAt`, `correlationId` y referencias de negocio; no asumir entrega exactamente una vez.
4. No incluir credenciales ni datos personales innecesarios en `payload`.
5. Versionar el contrato cuando cambien campos obligatorios o semántica de eventos.
