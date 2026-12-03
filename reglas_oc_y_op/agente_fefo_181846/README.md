# Agente de Control FEFO, Cuarentena y Merma (Matrícula: 181846)

## Descripción
Agente inteligente desarrollado en Python y conectado a Neo4j AuraDB para el módulo de Reglas de Órdenes de Compra (OC) y Órdenes de Producción (OP) del Simulador ERP (TechAssembly S.A.).

## Funcionalidades
- Selección automática de lotes bajo criterio FEFO (First Expired, First Out).
- Bloqueo preventivo de materiales con estado de calidad `CUARENTENA`.
- Auditoría de porcentaje de merma (scrap) en Órdenes de Producción con escalamiento de incidencias cuando supera el 5%.
- Procesamiento de eventos JSON bajo el estándar ISA-95.

## Estructura de Archivos
- `agente_fefo.py`: Lógica principal del agente y conexión a Neo4j.
- `consultas_fefo.cypher`: Consultas Cypher de selección FEFO, auditoría de cuarentena y actualización de merma.
- `requirements.txt`: Dependencias del proyecto (`neo4j`, `python-dotenv`).
- `.env.example`: Plantilla de variables de entorno para conexión a Neo4j.

## Ejecución
1. Configurar el archivo `.env` tomando como base `.env.example`.
2. Instalar dependencias:
   ```bash
   pip install -r requirements.txt
