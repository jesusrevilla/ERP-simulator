Título del Issue:

```
[Plan de Trabajo] Agente de Detección de Cuellos de Botella en Rutas - 175329
```

Cuerpo del Issue (copiar desde aquí):

---

# Información del Alumno

Matrícula: 175329
Tema Asignado: Rutas (hojas de ruta de producción)

# Nombre del Agente

Agente de Detección de Cuellos de Botella en Rutas de Producción.

# Problema que Resolverá

Cuando se liberan varias órdenes de producción en el mismo periodo, los centros de trabajo que aparecen en las hojas de ruta reciben más minutos de los que tienen disponibles. El ERP libera la orden sin avisar. El centro saturado retrasa su etapa y todas las etapas siguientes de la ruta, y además limita cuántas unidades puede terminar la planta (Teoría de Restricciones).

Los demás trabajos del módulo de Rutas cubren la validación de reglas de `Rutas.md`, el ciclo de vida de la hoja de ruta con JSON ISA-95, la carga a MongoDB y el BPMN. Ninguno revisa la capacidad de los centros de trabajo frente a la carga de las órdenes, que es lo que atiende este agente.

# Objetivo del Agente

Para un periodo de planeación, detectar qué centros de trabajo están saturados o en riesgo, identificar la etapa limitante de cada ruta y generar un plan de acciones (reasignar, reprogramar o escalar) con su nivel de aprobación. Las decisiones quedan registradas en el grafo de conocimiento.

# Entradas del Agente

- Hojas de ruta liberadas: operaciones, secuencia, tiempos de preparación y ejecución, centro principal y centros alternos con factor de tiempo
- Centros de trabajo: capacidad en horas por día, minutos de mantenimiento, costo por hora y si están activos (esquema `Rutas/Scheme.sql`)
- Órdenes de producción: ruta, cantidad, prioridad, estatus y fechas de inicio y entrega
- Periodo de planeación: fechas y días hábiles
- Parámetros: umbral de riesgo (85 %), umbral de cuello (100 %), monto de aprobación automática ($500 MXN), factor de hora extra

# Decisiones o Acciones del Agente

- Alertas: cuello de botella (≥ 100 %), riesgo de saturación (85–100 %), centro inactivo con carga y demanda mayor que la etapa limitante
- Recomendaciones: reasignar una operación a un centro alterno activo con holgura, o reprogramar al siguiente periodo una orden que tenga holgura en su fecha de entrega
- Aprobaciones: automática si el aumento de costo es ≤ $500 o la orden es de prioridad 3; si no, requiere aprobación del jefe de producción o del planeador
- Escalamiento de incidencias: cuando no hay alterno ni órdenes reprogramables, escala al jefe de producción con las horas extra y el costo estimado
- Registro: escribe cada decisión como nodo `:Decision` en Neo4j ligado al centro, la orden y el centro destino

# Tecnologías a Utilizar

- GitHub
- GitHub Actions
- Neo4j
- Cypher
- Python
- Knowledge Graphs
- Sistemas Expertos
- Planeación

# Plan de Actividades

## Fase 1. Investigación

- Revisar los requerimientos del módulo de Rutas (`Rutas.md`, `README_BPMN_hojas_de_ruta.md`, `Scheme.sql`, JSON ISA-95) y los trabajos de los compañeros, para no repetir agentes.
- Investigar capacidad contra carga de centros de trabajo y Teoría de Restricciones (etapa limitante).
- Investigar sistemas expertos de reglas de producción con encadenamiento hacia adelante y resolución de conflictos por saliencia.

## Fase 2. Diseño

- Diseñar el grafo de conocimiento: `HojaRuta`, `Operacion`, `CentroTrabajo`, `OrdenProduccion`, `Material`, `Periodo` y `Decision`, con las relaciones `TIENE_OPERACION`, `SIGUIENTE`, `SE_REALIZA_EN`, `ALTERNATIVA`, `USA_RUTA`, `SOBRE`, `AFECTA` y `MUEVE_A`.
- Definir las reglas R01–R08 y el ciclo de planeación.
- Preparar un escenario de prueba de una semana con la ruta Gaming PC del equipo.

## Fase 3. Implementación

- Consultas Cypher de carga del grafo, carga por centro, alternativas, etapa limitante y registro de decisiones.
- Agente en Python: conector a Neo4j, cálculo de referencia, sistema experto, planificador y reporte.
- Workflow de GitHub Actions con servicio Neo4j.

## Fase 4. Pruebas

- Pruebas unitarias con pytest de cada regla, del planificador y del cálculo.
- Pruebas de integración contra Neo4j: que Cypher dé lo mismo que el cálculo de referencia, que la carga sea idempotente y que las decisiones se guarden en el grafo.
- Ejecución en GitHub Actions y descarga de evidencias.

## Fase 5. Documentación

- README técnico con el modelo del grafo, las reglas, los supuestos y cómo ejecutarlo.
- Reportes de ejecución y capturas de Neo4j y de GitHub Actions.
- Pull Request final.

# Entregables

- Código fuente (`Rutas/175329-IARutas/`)
- Consultas Cypher (`Rutas/175329-IARutas/cypher/`)
- Evidencias (reportes, resultados de pruebas y capturas en `Rutas/175329-IARutas/evidencias/`)
- Documentación (`Rutas/175329-IARutas/README.md`)
- Workflow `.github/workflows/agente_rutas_175329.yml`

# Criterios de Aceptación

- Agente implementado
- Evidencias de ejecución
- Documentación completa
- Pull Request generado
