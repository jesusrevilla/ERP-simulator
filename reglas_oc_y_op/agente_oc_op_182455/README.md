# Agente de Validación y Planeación de Reglas OC y OP (Matrícula: 182455)

## Descripción
Agente en Python dentro del módulo `reglas_oc_y_op` para evaluar reglas de Órdenes de Compra (OC) y Órdenes de Producción (OP), cálculo de reorden, consumo de Forecast, explosión BOM, validación de pago tras recepción y reserva/bloqueo de materiales.

## Archivos
- `agente_oc_op_182455.py`: lógica del agente y conexión opcional a Neo4j.
- `consultas_oc_op.cypher`: consultas Cypher para OC, OP, proveedores y reorden sobre el grafo.
- `test_agente_oc_op_182455.py`: pruebas unitarias y funcionales con `pytest`.

## Cómo ejecutar las pruebas
Desde la raíz del repositorio en la rama `feature/182455`:

```bash
pytest reglas_oc_y_op/agente_oc_op_182455/test_agente_oc_op_182455.py