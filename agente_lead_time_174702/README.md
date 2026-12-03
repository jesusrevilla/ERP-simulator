# Agente de Variabilidad de Lead Time y Fecha Segura de Pedido

Matrícula 174702 - IA 1 UPSLP - Tema: Lead Time - Issue #299

## Qué hace
1. Calcula el lead time real de cada entrega (emisión de la orden -> recepción).
2. Por proveedor y componente obtiene media, desviación estándar, percentil 95, retraso promedio contra lo prometido, % a tiempo e índice de confiabilidad.
3. Calcula la **fecha segura de pedido** = fecha requerida - P95 (redondeado hacia arriba).
4. Estima la probabilidad de retraso de cada orden abierta con el historial real.
5. Reglas de sistema experto: ALERTA, RECOMENDACIÓN, APROBACIÓN (monto alto) y ESCALAMIENTO.

No usa Ruta Crítica ni eventos ISA-95, que ya cubren otros agentes de la carpeta LeadTime.

## Archivos
- `agente_lead_time.py` agente, reglas y carga a Neo4j
- `datos_ejemplo.json` proveedores, historial, órdenes abiertas y demanda de ejemplo
- `consultas.cypher` y `consultas.sql` consultas de Neo4j y PostgreSQL
- `test_agente.py` pruebas (pytest)

## Uso
```
pip install pytest neo4j python-dotenv
python agente_lead_time.py            # reporte con datos de ejemplo
python agente_lead_time.py --json     # reporte en JSON
python agente_lead_time.py --neo4j    # además carga el historial a Neo4j (requiere .env)
pytest -v
```
Variables de Neo4j en `.env` o en GitHub Secrets: `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`.

## Reglas del sistema experto
| Regla | Condición | Acción |
|---|---|---|
| 1 | retraso promedio >= 1.5 d o desviación >= 2.5 d | ALERTA al proveedor |
| 2 | prob. de retraso de la orden >= 20% | RECOMENDAR seguimiento |
| 3 | prob. >= 50% | RECOMENDAR adelantar/duplicar la orden; APROBACIÓN si el monto >= 100,000 |
| 4 | prob. >= 50% | ESCALAR a compras |
| 5 | fecha segura < hoy | marcar VENCIDA |

## Evidencias
(Agregar aquí las capturas de la ejecución local, de Neo4j y de GitHub Actions.)
