# Seguimiento de órdenes de producción y alertas de Lead Time

**Matrícula 173030 · Proyecto Integrador ERP Inteligente · Issue [#292](https://github.com/jesusrevilla/ERP-simulator/issues/292)**

## Proceso y objetivo

El MRP registra la demanda, calcula los requerimientos y programa las órdenes. Durante la fabricación, Producción registra el avance y el cierre. El planificador compara la finalización real con la prevista. En el flujo descrito en el Issue, esa comparación puede ocurrir demasiado tarde para recuperar el plazo, y las interrupciones se siguen manualmente.

La propuesta incorpora seguimiento por eventos durante la ejecución. Su objetivo es detectar desviaciones antes del vencimiento, explicar su causa y dar al planificador tiempo para decidir si reprograma. El alcance comienza con una orden de fabricación liberada y termina con su cierre. La fecha compromiso original se conserva para medir el servicio aunque se apruebe una nueva programación.

## Modelo del proceso

El archivo [173030_Seguimiento_LeadTime.bpmn](173030_Seguimiento_LeadTime.bpmn) modela el flujo con carriles de Producción, ERP y Planificación.

```mermaid
flowchart LR
  A[Producción registra evento] --> B[ERP valida y guarda evento]
  B --> C[ERP actualiza avance y proyección]
  C --> D{¿Orden finalizada?}
  D -- Sí --> H[Registrar cierre e indicadores]
  D -- No --> E{¿Riesgo o datos incompletos?}
  E -- No --> A
  E -- Sí --> F[Notificar al planificador]
  F --> G[Registrar decisión y motivo]
  G --> A
```

## Casos de uso

| Caso | Actor y precondición | Flujo y resultado |
|---|---|---|
| CU-01 Registrar avance | Producción. La orden está liberada. | Registra inicio, avance, interrupción, reanudación o fin. El ERP valida el evento, conserva el historial y actualiza el estado. Un duplicado devuelve el resultado previo. |
| CU-02 Evaluar riesgo | ERP. Ocurre un evento válido o llega una revisión programada. | Calcula la proyección cuando existen datos suficientes, clasifica el riesgo y abre o actualiza la alerta. Si faltan datos, emite una alerta de calidad de datos. |
| CU-03 Atender alerta | Planificador. Existe una alerta abierta. | Consulta el impacto, valida la recomendación y registra aceptación, rechazo o solicitud de datos con su motivo. Una reprogramación aprobada actualiza el plan vigente y deja un historial. |
| CU-04 Cerrar orden | Producción. Se registra un fin válido. | El ERP guarda la fecha real, concluye el seguimiento, cierra las alertas abiertas y deja los datos disponibles para medir resultados. |

## Requerimientos y reglas de negocio

1. Cada evento lleva un identificador único, orden, operación, tipo, fecha de ocurrencia, fecha de registro, origen y usuario o servicio responsable. Las fechas usan ISO 8601 con zona horaria. Las referencias de orden, segmento y recurso se alinean conceptualmente con ISA-95.
2. Las transiciones válidas son liberada → en ejecución → interrumpida → en ejecución → finalizada. El avance parcial mantiene el estado en ejecución. Una interrupción tiene causa y se cierra con una reanudación. El ERP registra correcciones con auditoría. Si llega un evento tardío, reordena por fecha de ocurrencia y recalcula si la secuencia es válida. Si existe un conflicto de secuencia, solicita revisión.
3. El ERP estima la finalización proyectando la duración pendiente sobre el calendario operativo y considerando la primera disponibilidad conocida de los recursos. La espera por interrupción y el trabajo pendiente se computan una sola vez. Si falla una precondición de la proyección, el resultado es «sin estimación» y se indica el dato faltante.
4. La holgura es el tiempo hábil entre la finalización estimada y la fecha compromiso vigente. Con holgura superior a 4 horas hábiles, la orden está **normal**. Entre 0 y 4 horas inclusive está **en riesgo**. Si la estimación rebasa el compromiso o el plazo ya venció con la orden abierta, está **crítica**. Las 4 horas son un umbral inicial configurable para el simulador. Si falta una estimación y el plazo sigue vigente, se registra «sin estimación».
5. La primera entrada en riesgo o crítico crea una alerta operativa. El ERP actualiza una alerta abierta al cambiar la severidad y la cierra al recuperar la condición normal o cerrar la orden. La atención registra el primer acuse humano. El ERP reevaluará las órdenes abiertas al vencer su compromiso, incluso si no hay nuevos eventos.
6. El agente puede sugerir una revisión de recursos, un cambio de secuencia o el escalamiento de una incidencia. El planificador aprueba los cambios de secuencia, capacidad o compromisos. La estimación, la recomendación, la aprobación y el cambio aplicado quedan vinculados a los datos que los originaron.

## Indicadores de desempeño

| Indicador | Fórmula y criterio de medición |
|---|---|
| Detección anticipada | Órdenes retrasadas con primera alerta operativa anterior al compromiso original / órdenes retrasadas × 100. Una orden cerrada después del compromiso original cuenta como retrasada. |
| Tiempo de respuesta | Media de horas naturales entre apertura y primer acuse humano en alertas atendidas. Reportar las alertas sin acuse por separado. |
| Recuperación | Órdenes cerradas que estuvieron en riesgo o críticas y terminaron dentro del compromiso original / órdenes cerradas que estuvieron en riesgo o críticas × 100. |
| Tiempo de interrupción | Suma de horas naturales de intervalos cerrados por orden, uniendo solapamientos. Reportar interrupciones abiertas por separado. |
| Precisión de la estimación | Media del error absoluto en horas naturales entre el primer pronóstico válido emitido antes del compromiso original y la fecha real, una observación por orden cerrada. Reportar cuántas órdenes tienen pronóstico. |

Medir semanalmente. Usar la semana de finalización para métricas por orden y la semana de apertura para las alertas. Reportar «sin datos» cuando el denominador sea cero. Los umbrales y metas se validarán con una línea base del simulador.

## Datos y consultas requeridas

| Entidad | Campos principales |
|---|---|
| Orden | ID, estado, producto, compromiso original, compromiso vigente, fecha real, calendario y versión del plan |
| Operación | ID, orden, recurso, secuencia, duración pendiente y estado |
| Evento | ID único, orden y operación, tipo, fecha de ocurrencia, fecha de registro, origen, responsable y causa |
| Pronóstico | ID, orden, fecha calculada, fecha estimada, holgura, regla aplicada y eventos utilizados |
| Calendario | ID, zona horaria, turnos, festivos y excepciones por recurso |
| Alerta y decisión | ID, orden, severidad, apertura, acuse, cierre, recomendación, decisión, responsable y motivo |

Se requieren consultas para listar órdenes abiertas por severidad y vencimiento, reconstruir la cronología por orden, localizar operaciones interrumpidas sin reanudación y calcular los KPIs con el compromiso original. Validar claves foráneas, idempotencia por ID de evento y una sola alerta operativa abierta por orden. Guardar el evento y la actualización derivada con consistencia transaccional, o publicar la actualización mediante una cola persistente con consumidores idempotentes.

## Integración con IA

El ERP entrega al agente el estado de la orden, la holgura, la disponibilidad conocida y la causa de la incidencia. El agente devuelve una recomendación con sus supuestos, datos de respaldo e impacto estimado. Si falta disponibilidad fiable, debe pedir confirmación antes de recomendar una fecha concreta. El ERP aplica las reglas de severidad y conserva el historial de pronósticos. La decisión de reprogramar corresponde al planificador.

## Pruebas y evidencia

Los casos siguientes son escenarios reproducibles con resultado esperado. El [JSON de ejemplo](173030_Eventos_Seguimiento_LeadTime.json) proporciona la secuencia principal; no representa una ejecución del simulador.

| Prueba | Escenario | Resultado esperado |
|---|---|---|
| PF-01 Interrupción | Turno 08:00–16:00, compromiso 16:00. Orden que inicia 08:00 con 3 h de trabajo. A las 09:00 se interrumpe con 2 h pendientes y reanudación prevista a las 15:00. | La estimación pasa de 11:00 a 09:00 del siguiente día hábil. Se abre alerta crítica. |
| PF-02 Recuperación | La misma orden se reanuda efectivamente a las 10:00 y termina a las 12:00. | La estimación vuelve a 12:00, con 4 h de holgura y riesgo. Al finalizar a tiempo, se cierra la alerta. Cuenta como orden recuperada y registra 1 h de interrupción. |
| PF-03 Duplicado | Reenviar el evento de interrupción con el mismo ID. | Se conserva una sola interrupción y una sola alerta operativa. |
| PF-04 Falta de datos | Interrupción sin hora estimada de reanudación ni disponibilidad conocida. El compromiso sigue vigente. | El ERP registra «sin estimación» y abre una alerta de datos. Si vence el compromiso con la orden abierta, pasa a crítica. |
| PF-05 Calendario | El turno termina el viernes a las 16:00. Se reanuda el viernes a las 15:00 con 2 h pendientes y el lunes es inhábil. | La finalización proyectada es el martes a las 09:00 con turno 08:00–16:00. |

## Resultado y aceptación

La especificación define el flujo de seguimiento, las decisiones humanas, los datos y los criterios que deben implementar los equipos de ERP, IA y Bases de Datos. La validación en el simulador consiste en reproducir PF-01 a PF-05, comparar lo observado con el resultado esperado y adjuntar las evidencias de ejecución cuando estén disponibles.
