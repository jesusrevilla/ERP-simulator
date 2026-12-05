# Entrega del proyecto ERP Inteligente — Issue #230

**Matrícula:** 181591  
**Fork:** `Jorgeeemz/ERP-simulator`  
**Rama:** `feature/181591`  
**Repositorio base:** `jesusrevilla/ERP-simulator`  
**Proceso:** planificación de materiales MRP, órdenes de compra y órdenes de producción.

> Documento de integración de las secciones 5 a 11. La propuesta describe requisitos y diseño documental; no afirma que el código, las migraciones o las pruebas estén implementados o ejecutados.

## 5. Actividades del proyecto

| Fase | Descripción |
|---|---|
| Análisis | Estudiar el proceso MRP: demanda, BOM, inventario, reservas, compras, recepción, OP y Backflush. Identificar riesgos de duplicidad, fechas y consistencia. |
| Levantamiento de requisitos | Identificar planeador, comprador, proveedor, almacenista, operador/supervisor, auditor y agente IA. Formalizar RF-01 a RF-13 y reglas RN-OC/RN-OP. |
| Modelado | Documentar el proceso integral, cálculo MRP, OC, recepción, OP, casos de uso y arquitectura con Mermaid. |
| Optimización | Proponer control de corridas simultáneas, detección de ciclos BOM, MOQ/MPQ, Lead Time hábil, horizonte fijo, snapshots, bloqueos y cierre ACID. |
| Integración | Definir datos requeridos en PostgreSQL, eventos para trazabilidad, uso de Neo4j para BOM y proyecciones MongoDB; especificar recomendaciones IA con aprobación humana. |
| Documentación | Consolidar requisitos, reglas, KPIs, diagramas, eventos, pruebas propuestas y contenido del Pull Request. |

## 6. Relación con Bases de Datos e Inteligencia Artificial

### Bases de Datos

**Información necesaria:** demanda, inventario físico, reservas, entradas confirmadas, stock de seguridad, BOM y versión, ruta, proveedor, homologación, MOQ, MPQ, Lead Time, calendario, OC, recepciones, OP, movimientos Kardex y auditoría.

**Consultas requeridas:** materiales con requerimiento neto; proveedores elegibles; OC con saldo pendiente; OP con faltantes o secuencia inválida; diferencias Kardex-saldo; historial por usuario/fecha y ciclos BOM.

**Arquitectura propuesta:** PostgreSQL como fuente transaccional; Neo4j para recorridos y ciclos BOM; MongoDB como proyección documental de eventos. Revisar la arquitectura real del código antes de implementar.

### Inteligencia Artificial

La IA puede alertar de excedentes por caída de demanda, recomendar proveedores alternativos homologados y priorizar OP que compiten por inventario. Toda recomendación debe incluir motivos y datos usados, y requerir autorización humana antes de cambiar OC/OP o inventario.

## 7. Pull Request final

**Título:** `[Entrega Final] 181591 - Reglas de órdenes de compra y producción`  
**Rama origen:** `Jorgeeemz/ERP-simulator:feature/181591`  
**Rama destino:** `jesusrevilla/ERP-simulator` (rama base por confirmar en GitHub).  
**Vínculo:** `Closes #230`.

## 8. Plantilla del Pull Request

Usar el archivo [`github/10_Plantilla_Pull_Request.md`](../github/10_Plantilla_Pull_Request.md), que incluye resumen, actividades, diagramas, reglas, KPIs, IA, Bases de Datos, evidencias y resultado.

## 9. Flujo de trabajo

```mermaid
flowchart TD
  A[Fork del repositorio] --> B[Crear feature/181591]
  B --> C[Revisar Issue #230]
  C --> D[Analizar MRP / OC / OP]
  D --> E[Definir reglas y KPIs]
  E --> F[Crear diagramas y documentación]
  F --> G[Validar artefactos y pruebas]
  G --> H[Commit y push al fork]
  H --> I[Pull Request al repositorio original]
  I --> J[Revisión e integración]
```

## 10. Entregables esperados

| Entregable | Archivo |
|---|---|
| Plan de trabajo | [`docs/01_Plan_de_Trabajo.md`](01_Plan_de_Trabajo.md) |
| Requisitos y reglas | [`datos/02_Requisitos_y_Reglas_de_Negocio.md`](../datos/02_Requisitos_y_Reglas_de_Negocio.md) |
| Modelo de datos | [`datos/03_Modelo_de_Datos_y_Diccionario.md`](../datos/03_Modelo_de_Datos_y_Diccionario.md) |
| Casos de uso | [`datos/04_Casos_de_Uso.md`](../datos/04_Casos_de_Uso.md) |
| Integración IA | [`datos/05_Contrato_de_Integracion_IA.md`](../datos/05_Contrato_de_Integracion_IA.md) |
| Eventos ISA-95 | [`datos/06_Eventos_ISA95_y_Esquema.md`](../datos/06_Eventos_ISA95_y_Esquema.md) |
| Diagramas | [`diagramas/07_Diagramas_Mermaid.md`](../diagramas/07_Diagramas_Mermaid.md) |
| Matriz de pruebas | [`pruebas/08_Matriz_de_Pruebas.md`](../pruebas/08_Matriz_de_Pruebas.md) |
| Propuesta SQL | [`sql/09_Propuesta_SQL_PostgreSQL.md`](../sql/09_Propuesta_SQL_PostgreSQL.md) |
| Plantilla PR | [`github/10_Plantilla_Pull_Request.md`](../github/10_Plantilla_Pull_Request.md) |

## 11. Resultado esperado

Contar con una especificación funcional revisable del proceso MRP que ayude a calcular requerimientos, proponer compras y producción, controlar inventario y conservar trazabilidad. El diseño define puntos de integración para Bases de Datos e IA, sin sustituir las validaciones deterministas ni la autorización de los responsables.

## KPIs propuestos

| KPI | Meta inicial propuesta |
|---|---:|
| Exactitud de propuestas MRP | 100% en escenarios de prueba acordados |
| Cumplimiento de Lead Time | ≥ 96% |
| Incidentes de saldo negativo o reserva duplicada | 0 |
| Conciliación de Kardex | 100% |
| OP cerradas sin error de secuencia/Backflush | ≥ 98% |

Las metas son objetivos iniciales propuestos; requieren línea base, definición de fórmula y periodo de medición para convertirse en métricas operativas.
