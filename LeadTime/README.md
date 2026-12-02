# Paquete local de entrega — matrícula 175454

Este paquete completa el diseño funcional solicitado para la Issue #283: optimización del Lead Time de fabricación mediante dependencias operativas y disponibilidad por operación.

## Archivos

- `175454_entrega_funcional.md`: investigación, alcance, requisitos, reglas, casos de uso, KPIs, BD e IA.
- `175454_matriz_pruebas.md`: escenarios y criterios de aceptación.
- `175454_schema_extension.sql`: diseño lógico de persistencia propuesto.
- `lead_time_planner.py`: motor determinista local.
- `test_lead_time_planner.py`: pruebas automatizadas.
- `Diagrama_LeadTime_175454 (1).mmd`: modelo de proceso original ya existente.
- `AACG_LeadTime_TechAssembly_ISA95_175454.json`: eventos ISA-95 originales ya existentes.

## Verificación

El JSON se valida con `ConvertFrom-Json`. Las pruebas Python requieren una instalación local de Python; no se ejecutaron en el entorno porque no estaba disponible.

## Control de publicación

Se conservaron los archivos ISA-95 y BPMN originales; no se agregan copias equivalentes.

