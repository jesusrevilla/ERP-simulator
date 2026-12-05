Diagrama de Flujo: Ejecución de Transacción Atómica

```mermaid
flowchart TD
    Inicio([Inicio de Transacción]) --> ValToken[Validar Token o ID de Mensaje]
    ValToken --> VerifDuplicado{¿Mensaje Válido y Único?}
    VerifDuplicado -- No --> RechazarDup[Rechazar por Doble Procesamiento] --> Fin([Fin])
    VerifDuplicado -- Sí --> BloqueoReg[Aplicar Mecanismo de Bloqueo Transaccional / Filas]
    BloqueoReg --> ValidarInventario{¿Validar Inventario Físico, Comprometido y Lotes?}
    ValidarInventario -- Stock Insuficiente o Lote Inválido --> AlertaStock[Lanzar Excepción y Retener Orden] --> Fin
    ValidarInventario -- Stock Suficiente y Válido --> OperacionAtomica[Ejecutar Transacción Atómica: Descontar Insumos según BOM + Registrar Costo]
    OperacionAtomica --> FalloSistema{¿Ocurre Fallo Técnico o Interrupción?}
    FalloSistema -- Sí --> RollbackDB[Revertir Cambios Automáticamente / Rollback] --> Fin
    FalloSistema -- No --> GuardarAudit[Registrar en Historial Detallado e Inmutable / Audit Log]
    GuardarAudit --> ActualizarOrden[Actualizar Estado de Orden a Cerrada] --> Fin

    style Inicio fill:#d4edda,stroke:#28a745,stroke-width:2px
    style Fin fill:#f8d7da,stroke:#dc3545,stroke-width:2px
    style OperacionAtomica fill:#cce5ff,stroke:#004085,stroke-width:2px
    style RollbackDB fill:#fff3cd,stroke:#856404,stroke-width:2px
```
Este diagrama muestra el flujo operativo de una transacción desde su recepción hasta su cierre o rechazo en el simulador ERP. Primero valida la unicidad del token o mensaje para evitar duplicados y aplica bloqueos a nivel de fila o transacción. Luego verifica inventario, lotes y disponibilidad antes de descontar insumos según el BOM activo y registrar costos de forma atómica. Si ocurre un fallo o interrupción, revierte todo mediante Rollback sin dejar cambios parciales. Finalmente, si tiene éxito, guarda el evento en el Audit Log inmutable y cierra la orden.

Diagrama de Secuencia: Cierre Atómico, Concurrencia y Recuperación ante Caídas
```mermaid
sequenceDiagram
    autonumber
    participant Op as Operario / Escáner / API
    participant ERP as Motor Transaccional ERP
    participant DB as Base de Datos (Stock, OT, BOM, Audit Log)

    Op->>ERP: Enviar operación + Token único
    ERP->>DB: Verificar Token y bloquear filas (OT, Insumos, Lote)
    alt Token duplicado o falta lote/stock
        DB-->>ERP: Rechazo / Stock insuficiente
        ERP-->>Op: Bloquear operación y mostrar alerta
    else Validaciones correctas
        ERP->>DB: Descontar insumos (BOM activo) e ingresar producto terminado
        alt Caída del servidor o error a mitad de proceso
            DB--xERP: Interrupción / Error técnico
            ERP->>DB: Al reiniciar, detectar transacción inconclusa y hacer Rollback
            ERP-->>Op: Estado revertido sin cambios parciales
        else Ejecución completa
            DB->>DB: Actualizar estado de OT, costos y guardar Audit Log (solo lectura/inserción)
            DB-->>ERP: Commit exitoso
            ERP-->>Op: Confirmación de transacción completada
        end
    end
```
