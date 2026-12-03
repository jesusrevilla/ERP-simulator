# Issue 5: Trazabilidad de Órdenes, Snapshots Inmutables y Auditoría JSONB (`184149`)

## 1. Descripción General
Componente encargado de congelar las recetas BOM calculadas por el Motor Analítico MRP (`mrp_explosion_runs` / evento `BOM.Exploded`) al generar órdenes de producción, garantizando inmutabilidad estricta y auditoría forense en formato `JSONB`.

## 2. Objetos Implementados (`BOM/BD/05_snapshots_audit.sql`)
- **`ordenes_produccion`**: Registro de órdenes de manufactura vinculadas mediante `run_id` a la corrida MRP de origen.
- **`orden_bom_snapshots`**: Bóveda inmutable del BOM vigente al liberar la orden (`snapshot_payload` en `JSONB`), sellada con huella criptográfica SHA-256 (`pgcrypto`).
- **`auditoria_bom`**: Bitácora centralizada en `JSONB` que almacena estado anterior, estado nuevo y el objeto diferencial `delta_cambios` (`{"campo": {"antes": ..., "despues": ...}}`).
- **Índices `GIN`**: `idx_snapshots_payload_gin` e `idx_auditoria_delta_gin` para consultas rápidas sobre atributos internos de `JSONB`.

## 3. Reglas y Triggers de Integridad
1. **`fn_crear_orden_con_snapshot`**: Valida la corrida MRP, crea la orden en estado `LIBERADA`, congela el `snapshot_payload`, calcula su `hash_sha256` y emite `BOM.SnapshotFrozen`.
2. **`trg_bloquear_mutacion_snapshot`**: Disparador `BEFORE UPDATE OR DELETE` sobre `orden_bom_snapshots` que impide cualquier modificación o eliminación lanzando `BOM.SnapshotMutationRejected`.
3. **`trg_auditar_ordenes_produccion`**: Disparador `AFTER INSERT OR UPDATE OR DELETE` que registra automáticamente el diferencial `JSONB` en `auditoria_bom`.
