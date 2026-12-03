# Documentación Final — Módulo de Recursos (Matrícula 178561)

## 1. Alcance y Proceso ERP
Gestión de recursos de producción (máquinas, mano de obra y otros recursos), calendarios de turnos/jornadas, disponibilidad horaria, bloqueos por mantenimiento y validación de capacidad para la programación de órdenes de producción en SAP Business One / Simulador ERP.

## 2. Entregables en la Carpeta `Recursos`
- `Recursos/planeacion_178561.md`: Planeación del trabajo, problema de negocio, objetivos, actores, flujo actual, problemas, propuesta de mejora y KPIs.
- `Recursos/recursos.md`: Diagrama/modelado del proceso y flujos de recursos.
- `Recursos/events_178561.json`: Catálogo de eventos del dominio `Resources` (`Resource.Created`, `Resource.CapacityAssigned`, `Resource.CalendarLinked`, `Resource.ValidationFailed`, `Resource.StatusChanged`, `Resource.AvailabilityChecked`, `Resource.ConflictDetected`, `Resource.MaintenanceScheduled`, `Resource.WhereUsedQueried`, `Resource.AuditRecorded`) con formato ISO 8601 UTC, verbos ISA-95 y direcciones (`ERP->MES`, `MES->ERP`, `ERP internal`).
- `Recursos/178561_documentacion_recursos.md`: Consolidado final de reglas de negocio, KPIs, relación con Bases de Datos e Inteligencia Artificial.

## 3. Reglas de Negocio Principales
1. **Validación de datos maestros:** Ningún recurso debe asignarse a una operación o ruta sin calendario/jornada vigente, unidad de medida y capacidad definida.
2. **Control de disponibilidad y mantenimiento:** Se debe bloquear o alertar la asignación de recursos en días no laborables, ventanas de mantenimiento programadas o estados inactivos.
3. **Validación de capacidad:** Las horas o minutos asignados no deben exceder la capacidad disponible del recurso o centro de trabajo sin generar alerta de sobrecarga/reprogramación.
4. **Trazabilidad de cambios:** Toda alta, modificación de calendario/turno, cambio de estado o programación de mantenimiento debe quedar registrada con marca de tiempo y evento correspondiente.

## 4. Indicadores de Desempeño (KPIs)
- **Utilización de capacidad:** `(Horas productivas asignadas / Horas disponibles) * 100`.
- **Tasa de conflictos de programación:** `(Asignaciones con choque de horario, indisponibilidad o sobrecarga / Total de asignaciones) * 100` (Meta: 0% de asignaciones inválidas sin alerta/bloqueo).
- **Cumplimiento de programación en fecha:** `(Órdenes completadas en ventana planificada / Total de órdenes programadas) * 100`.
- **Tiempo de respuesta ante indisponibilidad:** Tiempo promedio desde que ocurre un paro/mantenimiento hasta que se reasigna o ajusta la programación.
- **Integridad de datos maestros de recursos:** `(Recursos con calendario, capacidad y estado válidos / Total de recursos) * 100` (Meta: 100%).

## 5. Relación con Bases de Datos
- **Entidades / Tablas requeridas:** `recursos`, `calendarios_turnos`, `excepciones_mantenimiento`, `asignacion_capacidad` y `bitacora_eventos_recursos`.
- **Consultas requeridas:**
  - Disponibilidad horaria neta por recurso y rango de fechas (considerando turnos, festivos y mantenimientos).
  - Detección de recursos con sobrecarga de capacidad o conflictos de programación.
  - Historial y trazabilidad de eventos (`events_178561.json`) por recurso y orden de producción.

## 6. Relación con Inteligencia Artificial
- Detectar de forma proactiva conflictos de agenda, picos de saturación de capacidad y ventanas de mantenimiento próximas que comprometan órdenes de producción.
- Proponer reprogramaciones o recursos alternativos activos y disponibles cuando se reporte un paro o indisponibilidad.
- Alertar desviaciones entre la capacidad/horas estimadas y el consumo real registrado en planta.
