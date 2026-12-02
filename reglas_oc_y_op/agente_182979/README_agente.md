# Agente de Reglas de Órdenes de Compra (OC) y Órdenes de Producción (OP)

## Descripción

Agente de Inteligencia Artificial para el módulo **Reglas de Orden de Compra y Orden de Producción** del Simulador ERP (TechAssembly S.A.).

Requerimientos:
- Motor de reglas de negocio (Python)
- Eventos ISA-95
- **Neo4j + Cypher** (Knowledge Graph)
- Consultas de integridad y explosión MRP

## Características

- Validadores de reglas RN-OC-01 a RN-OC-05 y RN-OP-01 a RN-OP-06
- Procesador de eventos ISA-95
- **Consultas Cypher listas** para validar integridad en Neo4j:
  - Stock inválido
  - OC sin proveedor activo
  - OP sin BOM vigente
  - OP en proceso sin reserva
  - Sugerencia de OC por punto de reorden
  - Explosión de BOM
- Conexión opcional a Neo4j (`pip install neo4j`)
- Simulación de flujo MRP → OC

## Cómo ejecutarlo

```bash
python agente_reglas_oc_op.py
