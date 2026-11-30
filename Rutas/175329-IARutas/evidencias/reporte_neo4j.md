# Reporte del Agente de Detección de Cuellos de Botella en Rutas (175329)

- Modo de ejecución: **neo4j**
- Ejecutado: 2026-11-30T06:28:55+00:00
- Periodo: SEM-2026-50 (2026-12-07 a 2026-12-11, 5 días hábiles)
- Umbrales: riesgo 85%, cuello 100%, aprobación automática hasta $500 MXN

## Verificación de las consultas Cypher

Las tablas de Cypher **coinciden** con el cálculo de referencia en Python.

## Grafo cargado en Neo4j

| Etiqueta | Nodos |
|---|---|
| CentroTrabajo | 5 |
| HojaRuta | 2 |
| Material | 2 |
| Operacion | 6 |
| OrdenProduccion | 6 |
| Periodo | 1 |

| Relación | Total |
|---|---|
| ALTERNATIVA | 4 |
| PRODUCE | 2 |
| SE_REALIZA_EN | 6 |
| SIGUIENTE | 4 |
| TIENE_OPERACION | 6 |
| USA_RUTA | 6 |

## Carga por centro de trabajo

| Centro | Nombre | Capacidad (min) | Carga inicial (min) | Utilización inicial | Carga final (min) | Utilización final |
|---|---|---|---|---|---|---|
| CT-GRA-01 | Graficos y pruebas | 1800 | 2580 | 143.3% | 1895 | 105.3% |
| CT-ENS-01 | Ensamble base - Linea 1 | 1920 | 2475 | 128.9% | 1095 | 57.0% |
| CT-ELE-01 | Energia y cableado | 1680 | 2120 | 126.2% | 1620 | 96.4% |
| CT-ENS-02 | Ensamble base - Linea 2 | 2400 | 1030 | 42.9% | 1620 | 67.5% |
| CT-GRA-02 | Banco de pruebas alterno (inactivo) | 0 | 0 | — | 0 | — |

## Etapa limitante por ruta (Teoría de Restricciones)

| Ruta | Etapas | Flujo unitario (min) | Etapa limitante | Centro | Unidades máx. en el periodo |
|---|---|---|---|---|---|
| RUTA-GAMING-PC | Etapa_1_Base → Etapa_2_Energia → Etapa_3_Graficos | 210 | Etapa_1_Base | CT-ENS-01 | 21 |
| RUTA-WORKSTATION-PC | Etapa_1_Base → Etapa_2_Energia → Etapa_3_Pruebas | 235 | Etapa_3_Pruebas | CT-GRA-01 | 19 |

## Alertas iniciales (diagnóstico)

| ID | Regla | Severidad | Centro | Detalle |
|---|---|---|---|---|
| D-01 | R01 | CRITICA | CT-GRA-01 | Cuello de botella: CT-GRA-01 al 143.3% (2580 de 1800 min) |
| D-02 | R01 | CRITICA | CT-ENS-01 | Cuello de botella: CT-ENS-01 al 128.9% (2475 de 1920 min) |
| D-03 | R01 | CRITICA | CT-ELE-01 | Cuello de botella: CT-ELE-01 al 126.2% (2120 de 1680 min) |
| D-04 | R08 | ALTA | CT-ENS-01 | RUTA-GAMING-PC: se piden 27 unidades y su etapa limitante Etapa_1_Base (CT-ENS-01) solo permite 21 en el periodo |

## Plan de acciones del agente

| ID | Regla | Acción | Centro | Orden | Destino | Estado (R07) | Aprobador | Detalle |
|---|---|---|---|---|---|---|---|---|
| D-05 | R05 | REPROGRAMACION | CT-GRA-01 | OP-104 | — | APROBADA_AUTOMATICA | — | Reprogramar OP-104 (prioridad 3, entrega 2026-12-23) al siguiente periodo; CT-GRA-01 pasa de 143.3% a 122.5% |
| D-06 | R04 | REASIGNACION | CT-ENS-01 | OP-102 | CT-ENS-02 | REQUIERE_APROBACION | JEFE_PRODUCCION | Mover Etapa_1_Base de OP-102 de CT-ENS-01 a CT-ENS-02 (factor de tiempo 1.1); CT-ENS-01 pasa de 128.9% a 81.2% |
| D-07 | R05 | REPROGRAMACION | CT-GRA-01 | OP-105 | — | REQUIERE_APROBACION | PLANEADOR_PRODUCCION | Reprogramar OP-105 (prioridad 2, entrega 2026-12-18) al siguiente periodo; CT-GRA-01 pasa de 122.5% a 105.3% |
| D-08 | R06 | ESCALAMIENTO | CT-GRA-01 | — | — | ESCALADA | JEFE_PRODUCCION | CT-GRA-01 sigue al 105.3% sin alterno activo ni órdenes reprogramables: se requieren 1.58 h extra (≈ $522.50 MXN) o subcontratar. Órdenes: OP-101, OP-102, OP-103 |

## Traza del motor de inferencia

| Ciclo | Agenda (regla@centro) | Elegida |
|---|---|---|
| 1 | R04@CT-ENS-01, R05@CT-GRA-01, R05@CT-ENS-01, R05@CT-ELE-01 | R05@CT-GRA-01 |
| 2 | R04@CT-ENS-01, R05@CT-GRA-01, R05@CT-ENS-01, R05@CT-ELE-01 | R04@CT-ENS-01 |
| 3 | R05@CT-GRA-01, R05@CT-ELE-01 | R05@CT-GRA-01 |
| 4 | R06@CT-GRA-01 | R06@CT-GRA-01 |

## Alertas finales (después del plan)

| ID | Regla | Severidad | Centro | Detalle |
|---|---|---|---|---|
| D-09 | R01 | CRITICA | CT-GRA-01 | Cuello de botella: CT-GRA-01 al 105.3% (1895 de 1800 min) |
| D-10 | R02 | MEDIA | CT-ELE-01 | Riesgo de saturación: CT-ELE-01 al 96.4% |

## Decisiones guardadas en Neo4j (consulta 09c)

Se crearon 10 nodos `:Decision` ligados con `[:SOBRE]`, `[:AFECTA]` y `[:MUEVE_A]`.

| ID | Regla | Tipo | Estado | Centro | Orden | Destino |
|---|---|---|---|---|---|---|
| D-01 | R01 | ALERTA | INFORMADA | CT-GRA-01 | — | — |
| D-02 | R01 | ALERTA | INFORMADA | CT-ENS-01 | — | — |
| D-03 | R01 | ALERTA | INFORMADA | CT-ELE-01 | — | — |
| D-04 | R08 | ALERTA | INFORMADA | CT-ENS-01 | — | — |
| D-05 | R05 | REPROGRAMACION | APROBADA_AUTOMATICA | CT-GRA-01 | OP-104 | — |
| D-06 | R04 | REASIGNACION | REQUIERE_APROBACION | CT-ENS-01 | OP-102 | CT-ENS-02 |
| D-07 | R05 | REPROGRAMACION | REQUIERE_APROBACION | CT-GRA-01 | OP-105 | — |
| D-08 | R06 | ESCALAMIENTO | ESCALADA | CT-GRA-01 | — | — |
| D-09 | R01 | ALERTA | INFORMADA | CT-GRA-01 | — | — |
| D-10 | R02 | ALERTA | INFORMADA | CT-ELE-01 | — | — |
