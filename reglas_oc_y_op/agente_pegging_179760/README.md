# Agente de Order Pegging y Reasignación Dinámica de Reservas por Prioridad (179760)

- **Matrícula:** 179760
- **Módulo:** Reglas de Órdenes de Compra (OC) y Órdenes de Producción (OP)
- **Rama de entrega:** `feature/179760`

## Descripción
Agente inteligente en Python conectado en modo lectura al Knowledge Graph en Neo4j (`esquema_neo4j.cypher`). Analiza las dependencias entre Órdenes de Compra en tránsito, stock reservado y Órdenes de Producción (*Order Pegging*) para reasignar reservas desde OPs de menor prioridad en estado `Planeada`, calcular división de lotes (*Order Splitting*) y recomendar aceleración de compras (*Expediting*).

## Reglas de Negocio Implementadas
1. **Integridad de inventario:** Bloquea operaciones si `stock_fisico < 0`, `stock_reservado < 0` o `stock_reservado > stock_fisico`.
2. **Protección de manufactura activa:** Nunca retira reservas de OPs en estado `En Proceso`.
3. **Jerarquía de prioridad:** Reasigna únicamente desde OPs en estado `Planeada` con menor prioridad (número mayor), iniciando por la fecha compromiso más lejana.
4. **Order Splitting:** Si el stock libre más lo reasignado cubre parcialmente la OP crítica, propone un lote inmediato y un lote pendiente.
5. **Order Pegging y Expediting:** Vincula el faltante a la OC más próxima en tránsito y recomienda aceleración si la fecha estimada de llegada supera la fecha compromiso de la OP.

## Ejecución
- **Pruebas unitarias:** `python -m pytest -v`
- **Modo local (sin Neo4j):** `python -m src.pegging_agent --local`
- **Conectado a Neo4j:** Configurar `.env` (basado en `.env.example`) con `esquema_neo4j.cypher` cargado y ejecutar `python -m src.pegging_agent`.
