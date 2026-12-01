# Luis Fernando Nery Rodríguez  176263
# Resumen
 
Se integra la especificación funcional completa, modelado BPMN, trazabilidad de eventos ISA-95, reglas de negocio, KPIs y requerimientos técnicos de Bases de Datos e Inteligencia Artificial para el proceso de **Gestión de Recursos Alineados a Calendarios y Horarios** aplicado a la línea de ensamble de **PC Gaming**.
 
Closes #312
 
---
 
# Actividades Realizadas
 
- Análisis del proceso de planificación de capacidad, turnos y calendarios de fábrica.
- Levantamiento de requerimientos funcionales (`RF-01` a `RF-05`) y criterios de integridad de datos.
- Identificación de KPIs operativos para control de capacidad y cumplimiento de *Lead Time*.
- Definición de reglas de negocio (`RN-01` a `RN-04`) para restricciones de festivos, continuidad entre turnos y límites de sobrecarga.
- Modelado de eventos JSON bajo jerarquía ISA-95 (Niveles 0 al 4) con timestamps en formato ISO 8601.
- Documentación de matrices de pruebas unitarias y funcionales E2E.
 
---
 
# Diagramas Generados
 
- **Diagrama BPMN:** Flujo de validación de calendario de fábrica, chequeo de turno válido, cálculo de capacidad neta, nivelación de carga y liquidación de horas estándar/extra.
- **Casos de Uso:** Gestión de Calendarios y Turnos, Validación de Disponibilidad de Recurso, Nivelación de Capacidad y Notificación de Horas Reales.
- **Diagrama de Flujo de Eventos (ISA-95):** Secuencia temporal desde la recepción de la Orden de Compra (Nivel 4) hasta el empaque físico (Nivel 0).
 
---
 
# Reglas de Negocio Definidas
 
- **RN-01 (Restricción de Festivos):** Ningún recurso humano o técnico puede ser asignado en fechas/horas marcadas como festivas o no laborables en el calendario de fábrica, salvo orden de sobretiempo aprobada.
- **RN-02 (Continuidad entre Turnos):** Si la duración del ensamble de una PC Gaming excede la ventana del turno activo, la operación se pausa dinámicamente y se reanuda al inicio del siguiente turno hábil.
- **RN-03 (Límite de Sobreasignación):** Ningún puesto de trabajo puede superar el 100% de su capacidad neta configurada sin disparar una alerta de sobrecapacidad y activar el protocolo de nivelación.
- **RN-04 (Determinación de Tarifas):** El costo por hora hombre/máquina se calcula automáticamente según el tipo de turno (diurno, nocturno, festivo u horas extra) vinculado al centro de coste.
 
---
 
# KPIs Propuestos
 
- **Utilización de Capacidad Neta (%):** Horas asignadas vs. horas efectivas disponibles por turno.
- **Cumplimiento de Lead Time (OTD %):** Órdenes de PC Gaming entregadas dentro del plazo calculado por calendario.
- **Índice de Sobreasignación:** Cantidad de conflictos por exceso de carga (>100%) detectados por semana.
- **Porcentaje de Horas Extra No Planificadas:** Desviación de horas extraordinarias respecto al tiempo estándar presupuestado.
 
---
 
# Relación con IA
 
Los agentes inteligentes automatizarán las siguientes decisiones operativas:
- **Agente de Nivelación de Capacidad:** Si la carga de una estación de ensamble o QA supera el `100%` (`RN-03`), el agente evalúa líneas/técnicos alternativos con capacidad disponible en el turno vigente y propone o ejecuta la reasignación óptima minimizando el impacto en el *Lead Time*.
- **Agente Predictor de Desviaciones y Tiempo Extra:** Analiza en tiempo real los timestamps de piso (Nivel 1/2 ISA-95) frente al fin de turno; si detecta riesgo de incumplimiento antes del cierre de jornada, recomienda autorizar horas extra (evaluando tarifa `RN-04`) o diferir la operación al siguiente turno (`RN-02`).
 
---
 
# Relación con Base de Datos
 
Se especifican las siguientes entidades, datos requeridos y consultas críticas para el equipo de Bases de Datos:
- **Tablas / Entidades necesarias:**
  - `Calendario_Fabrica` (ID_Calendario, Fecha, Es_Laborable, Tipo_Excepcion, Descripcion).
  - `Modelos_Turno` (ID_Turno, Hora_Inicio, Hora_Fin, Tiempo_Pausas_Min, Factor_Eficiencia, Tarifa_Hora).
  - `Recursos_Puestos_Trabajo` (ID_Recurso, Nombre, Tipo_Recurso, ID_Calendario, ID_Turno, Capacidad_Teorica_Hrs).
  - `Asignacion_Capacidad_Ordenes` (ID_Asignacion, ID_Orden_Prod, ID_Recurso, Timestamp_Inicio, Timestamp_Fin, Horas_Asignadas, Estado).
  - `Log_Eventos_ISA95` (ID_Evento, Nivel_ISA95, ID_Orden_Prod, ID_Recurso, Descripcion, Timestamp_ISO).
- **Consultas requeridas:**
  1. Cálculo de capacidad neta disponible por recurso y rango de fechas descontando días festivos y pausas.
  2. Detección de solapamiento de horarios (`Overlap Check`) al asignar turnos o nuevas órdenes a un mismo técnico/estación.
  3. Listado de centros de trabajo con porcentaje de ocupación $> 100\%$ para detonar al agente de nivelación.
 
---
 
# Evidencias
 
- Documento técnico funcional (`Recursos_Alineados_Calendarios_ERP_SAP.docx`).
- Diagrama BPMN en formato Mermaid integrado en la documentación.
- Archivo de trazabilidad de eventos (`lead_time_pc_gaming_isa95.json`) con jerarquía ISA-95 y timestamps ISO 8601.
- Matrices de pruebas unitarias (`UT-01` a `UT-03`) y funcionales (`FT-01` a `FT-03`).
 
---
 
# Resultado Obtenido
 
Se proporciona una especificación funcional robusta y auditada que conecta la planificación de recursos y horarios del negocio con la arquitectura técnica del proyecto integrador, permitiendo que Bases de Datos modele la integridad temporal de capacidades y que Inteligencia Artificial automatice la nivelación de cargas y el cumplimiento del *Lead Time* en el ensamble de PC Gaming.
