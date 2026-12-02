# Entrega funcional — Lead Time 175454

## Estado y trazabilidad

Esta carpeta es una preparación local. No se ha sincronizado ninguna rama, no se ha escrito en GitHub y no se ha publicado un PR.

### Datos comprobados del repositorio

- La Issue #283 define el alcance: optimizar el Lead Time de fabricación por dependencias operativas y disponibilidad de materiales.
- El PR #75 fue fusionado y ya contiene el JSON ISA-95, un diagrama Mermaid y el PDF de requisitos de la matrícula 175454.
- El PR #291 está abierto y solo agrega `LeadTime/175454-plan-trabajo.md`.
- `sql/init.sql` contiene `products`, `materials`, `inventory`, `bill_of_materials` y `sales_orders`.
- `sql/seeds.sql` define `PC001 / Gaming PC`, seis materiales, BOM unitaria (RAM=2) e inventario GPU001=20.
- `src/check_shortages.py` calcula faltantes agregando `quantity_required × sales_order.quantity` contra `inventory.stock`.
- El esquema vigente no contiene rutas, operaciones, precedencias, calendarios, reservas, recepciones ni tiempos de fabricación.

### Supuestos de simulación

Los siguientes valores no son datos productivos del repositorio: son un escenario reproducible para demostrar el cálculo.

| Operación | Duración | Predecesoras | Materiales | Recurso |
|---|---:|---|---|---|
| Preparar gabinete | 2 h | — | — | WC-GABINETE |
| Preparar placa | 3 h | — | CPU001, MB001, RAM001 | WC-PLACA |
| Preparar almacenamiento | 2 h | — | SSD001 | WC-ALMACENAMIENTO |
| Preparar energía | 1 h | — | PSU001 | WC-ENERGIA |
| Instalar GPU | 1 h | Preparar placa | GPU001 | WC-PLACA |
| Ensamble final | 2 h | Gabinete, placa, almacenamiento, energía, GPU | — | WC-INTEGRACION |

El motor no inventa disponibilidad: recibe `available_at` por material. Si un material no está disponible, la operación espera hasta esa fecha. La ruta crítica se obtiene por la fecha de terminación más tardía.

## Requerimientos funcionales

- RF-01. Consultar la BOM y convertirla en requisitos por operación.
- RF-02. Evaluar disponibilidad por material, considerando stock libre y recepciones/abastecimiento fechados.
- RF-03. Validar que las dependencias formen un DAG; rechazar ciclos.
- RF-04. Programar una operación cuando sus predecesoras y materiales estén disponibles.
- RF-05. Permitir ejecución paralela solo cuando no exista conflicto de recurso.
- RF-06. Calcular inicio, fin, espera por material, espera por precedencia y ruta crítica.
- RF-07. Explicar operaciones bloqueadas y materiales faltantes.
- RF-08. Emitir un resultado versionable y eventos con timestamps ISO 8601 UTC.

## Reglas de negocio

- RN-01. Una operación no puede iniciar antes de terminar todas sus predecesoras.
- RN-02. Una operación no puede iniciar antes de que todos sus materiales requeridos estén disponibles.
- RN-03. Una operación que usa el mismo recurso no puede solaparse con otra operación del mismo lote.
- RN-04. La disponibilidad se calcula por material y no exige que todos los materiales del producto estén disponibles al inicio.
- RN-05. El Lead Time es `fin_ultima_operacion - inicio_primera_operacion`.
- RN-06. El tiempo de espera por materiales es la suma de `max(0, inicio_material - inicio_precedencias)`, por operación.
- RN-07. Un ciclo de dependencias invalida la planificación.
- RN-08. Una recomendación de IA es informativa y requiere validación humana antes de liberar o modificar una orden.
- RN-09. Los datos del escenario deben conservar una marca `simulated=true` cuando no procedan del ERP.

## Casos de uso

### CU-01 — Calcular plan factible

Actor: Planificador MRP. Precondiciones: BOM y operaciones válidas. Flujo: carga orden, disponibilidad y dependencias; ejecuta el planificador; consulta desglose y ruta crítica. Resultado: calendario de operaciones y Lead Time.

### CU-02 — Recalcular ante faltante posterior

Actor: Planificador MRP. Flujo alterno: GPU001 no está disponible al inicio; se permite preparar gabinete, placa, almacenamiento y energía; GPU y ensamble final esperan. Resultado: el retraso se atribuye a GPU001, sin bloquear etapas independientes.

### CU-03 — Rechazar dependencia inválida

Actor: Producción. Flujo alterno: se agrega una precedencia que forma ciclo. Resultado: el sistema rechaza el escenario antes de calendarizar.

## KPIs

- Lead Time total: `fin_última - inicio_primera`.
- Reducción: `(LT_referencia - LT_optimizado) / LT_referencia × 100`.
- Espera por material: suma de horas en que una operación espera disponibilidad material.
- Disponibilidad por operación: `operaciones_con_materiales / operaciones_totales × 100`.
- Cumplimiento de dependencias: `operaciones_sin_violación / operaciones_totales × 100`.
- Utilización del recurso: `horas_ocupadas / horas_del_horizonte × 100`.

## Base de datos e IA

La ampliación mínima propuesta agrega entidades conceptuales `routing_operation`, `operation_dependency`, `operation_material`, `material_availability`, `production_plan` y `production_plan_operation`. Deben referenciar los catálogos existentes y conservar versión, vigencia y fuente.

La IA puede identificar ruta crítica, cuellos de botella y alternativas paralelas. No debe inventar tiempos ni liberar órdenes: solo propone planes con evidencia de entradas, reglas aplicadas, restricciones y nivel de confianza.

## Pruebas

La implementación local en `lead_time_planner.py` y `test_lead_time_planner.py` cubre:

1. planificación completa con paralelismo;
2. espera por GPU disponible posteriormente;
3. rechazo de ciclos;
4. rechazo de duración no positiva;
5. bloqueo por material faltante sin fecha;
6. cálculo de KPIs y ruta crítica.

## Entregables locales

- `lead_time_planner.py`: motor determinista, sin conexión externa.
- `test_lead_time_planner.py`: pruebas ejecutables con `unittest`.
- `Diagrama_LeadTime_175454 (1).mmd`: diagrama BPMN/flujo original de la matrícula 175454, conservado.
- `AACG_LeadTime_TechAssembly_ISA95_175454.json`: catálogo ISA-95 original de 20 eventos, conservado.

