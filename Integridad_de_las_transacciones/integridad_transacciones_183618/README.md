# Capa de Integridad Transaccional Avanzada y Control MRP (183618)

**Alumno:** Leonardo Javier Martínez Medina  
**Matrícula:** 183618  
**Materia:** Bases de Datos — Proyecto Integrador ERP Inteligente  

## Modelo Entidad-Relación

```mermaid
erDiagram
    SAGA_TRANSACTIONS ||--o{ OUTBOX_EVENTS : genera
    SAGA_TRANSACTIONS ||--o{ AUDITORIA_TRANSACCIONES : registra
    IDEMPOTENCY_KEYS ||--|| SAGA_TRANSACTIONS : valida
    INVENTORY_MRP ||--o{ BILL_OF_MATERIALS_MRP : compone

    SAGA_TRANSACTIONS {
        varchar saga_id PK
        varchar invoice_id
        varchar batch_id
        numeric monto
        varchar fase_actual
        varchar nivel_aislamiento
    }
    OUTBOX_EVENTS {
        varchar outbox_message_id PK
        varchar saga_id FK
        varchar event_code
        varchar estatus
        jsonb payload
    }
    IDEMPOTENCY_KEYS {
        varchar idempotency_key PK
        varchar modulo
        timestamp fecha_registro
    }
    AUDITORIA_TRANSACCIONES {
        serial audit_id PK
        varchar saga_id
        varchar operacion
        varchar fase_anterior
        varchar fase_nueva
    }