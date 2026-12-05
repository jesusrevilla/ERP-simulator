# Modelado de Procesos BPMN y Flujos Operativos — Warehouses (179862)
* **Empresa:** TechAssembly S.A. (Ensamble de Gaming PC)
* **Procesos Modelados:** Kitting (Wave Picking), Conteo Cíclico y Gestión de Devoluciones (RMA).

---

## 1. Diagrama BPMN: Preparación de Kits (Wave Picking) y Auditoría por Conteo Cíclico

Este diagrama modela el flujo operativo desde que el MRP libera una orden de ensamble de *Gaming PC*, validando que las ubicaciones no estén congeladas por conteo cíclico y asegurando la integridad atómica de los 6 componentes antes de liberar el kit a producción.

```mermaid
flowchart TD
    Start([Inicio: Orden de Ensamble Gaming PC]) --> CheckAudit{¿Ubicación en<br/>Conteo Cíclico?}
    
    CheckAudit -- Sí (RN-02) --> BlockPick[Bloquear Surtido<br/>Notificar Supervisor]
    BlockPick --> WaitAudit[Esperar Cierre de Auditoría]
    WaitAudit --> CheckAudit
    
    CheckAudit -- No (Activa) --> AgentWave[Agente IA: Generar Oleada<br/>Wave Picking y Orden FIFO]
    AgentWave --> PickItems[Operador: Recolectar 6 Componentes<br/>CPU, MB, RAM, SSD, PSU, RTX]
    
    PickItems --> CheckKit{¿Kit Completo<br/>6/6 Piezas? RN-01}
    
    CheckKit -- No --> HoldKit[Mantener Kit en Estado RESERVADO<br/>Sin descontar inventario]
    HoldKit --> AlertMRP[Notificar Faltante a MRP]
    AlertMRP --> EndHold([Fin: Kit en Espera])
    
    CheckKit -- Sí --> PackKit[Consolidar Contenedor Kit-ID<br/>Descontar Stock en PostgreSQL]
    PackKit --> LogMongo[(MongoDB: Registrar Evento<br/>ISA-95 KIT_READY)]
    LogMongo --> TransferLine[Entregar Kit a Línea de Ensamble]
    TransferLine --> EndOK([Fin: Kit Entregado])
