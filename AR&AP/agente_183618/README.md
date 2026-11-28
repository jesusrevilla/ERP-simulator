# FinControl AI - Agente de Conciliación y Control Financiero AR&AP (183618)

**Alumno:** Leonardo Javier Martínez Medina  
**Matrícula:** 183618  
**Módulo:** AR&AP (Accounts Receivable & Accounts Payable)  
**Propuesta base:** `../propuestasAgentes/propuesta_agente_ar_ap_183618.md`

## Descripción
Agente inteligente basado en un Grafo de Conocimiento en **Neo4j** y un motor de reglas en **Python** para auditar transacciones financieras del módulo AR&AP:
- **Frente A/P:** Validación de proveedor activo, integridad aritmética (`Total = Subtotal + IVA`), regla **RN-04** (`Cantidad_Facturada <= Cantidad_Recibida`) y **3-Way Match** con margen de tolerancia del 2% (**PU-04 / PU-05**).
- **Frente A/R:** Control dinámico de límites de crédito (**RN-05**), detección de cartera vencida y planeación priorizada para aplicación de pagos (**RN-07**).

## Archivos
- `agente_fincontrol.py`: Código principal del agente y motor de reglas (uso estricto de `Decimal` para montos).
- `consultas_fincontrol.cypher`: Script Cypher con el modelo del grafo y consultas de auditoría.
- `evidencia_183618.txt`: Salida real de la ejecución de pruebas contra Neo4j Aura.

## Ejecución
1. Asegurar que el archivo `.env` contenga `NEO4J_URI`, `NEO4J_USERNAME` y `NEO4J_PASSWORD`.
2. Ejecutar desde la raíz del repositorio:
   ```bash
   python "AR&AP/agente_183618/agente_fincontrol.py"