# Agente de Retrabajo y Desperdicio en Rutas (175877)

Materia: Inteligencia Artificial I. Issue: #460.

## Problema
Las piezas desechadas en una etapa pueden dejar un pedido incompleto.

## Cómo funciona
1. Guarda la ruta en un grafo de conocimiento en Neo4j (`Ruta -TIENE-> Etapa -USA-> Material`) y la lee con Cypher.
2. Planea hacia atrás: piezas de entrada = salida requerida / (1 - tasa de desecho), redondeado hacia arriba.
3. Un sistema experto aplica reglas:
   - Desecho mayor a 5 %: alerta e inspección.
   - Retrabajo mayor a 10 %: revisar el método.
   - Inventario insuficiente: escalar.
   - Sin problemas: aprobar.

Supuestos: las piezas retrabajadas se recuperan y cada pieza usa una unidad del material de su etapa.
Los datos de `datos.json` son ficticios.

## Ejecución
    python agente.py
    NEO4J_PASSWORD=<clave> python agente.py --neo4j   # requiere pip install neo4j
    pytest tests
