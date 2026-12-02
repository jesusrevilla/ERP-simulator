# Resumen

**Alumno:** Cristian Ricardo Godinez Limones — **183016**  
**Módulo:** Business Partners — TechAssembly S.A.  
**Proceso individual:** control seguro de cambios bancarios de **proveedores ya registrados**.

Se entrega la planeación funcional solicitada por ERP: identificación de riesgos, diagramas, casos de uso, controles antifraude, KPIs, contratos con Bases de Datos y delimitación de decisiones del agente IA. Este proceso es una especialización del mantenimiento de cuentas bancarias dentro de Business Partners y no duplica el alta general de Ulises ni el esquema maestro del equipo.

Closes #240

---

# Actividades Realizadas

- Investigación de la guía de Business Partners de `development` y de [la entrega final de Ulises, PR #320](https://github.com/jesusrevilla/ERP-simulator/pull/320).
- Revisión de [la propuesta PostgreSQL/Neo4j de Diego, PR #333](https://github.com/jesusrevilla/ERP-simulator/pull/333), con diferenciación entre `OCRD`/`OCRB` y `bp.business_partners`.
- Análisis **AS-IS** de riesgo hipotético y diseño **TO-BE** con control independiente.
- Definición de actores, **7 casos de uso**, **12 reglas de negocio** y **6 KPIs** con metas y fórmulas.
- Especificación de 8 escenarios de aceptación y excepciones: bloqueo, fraude probable, vigencia, conflictos de roles y rollback.
- Requerimientos para BD: versiones bancarias, solicitudes, verificaciones, decisiones y auditoría.
- Requerimientos para IA: señales explicables de riesgo, recomendaciones `REVIEW`/`ESCALATE` y aprobación humana obligatoria.

# Diagramas Generados

- **BPMN 2.0 editable:** [cambio_bancario_proveedores.bpmn](https://github.com/CristianGodinez/ERP-simulator/blob/feature/183016/Business-Partners/CristianGodinez/plan_183016/cambio_bancario_proveedores.bpmn).
- **Diagramas de flujo AS-IS y TO-BE en Mermaid** dentro del [análisis funcional](https://github.com/CristianGodinez/ERP-simulator/blob/feature/183016/Business-Partners/CristianGodinez/plan_183016/Proceso_Cambio_Bancario_Proveedores.md).
- **Casos de uso CU-BP-01 a CU-BP-07** y decisiones alternativas en el análisis.

# Reglas de Negocio Definidas

- Solo proveedores tipo V **activos y no bloqueados** pueden iniciar cambios según el modelo del simulador.
- La nueva cuenta no sustituye a la vigente mientras esté en proceso de verificación o aprobación.
- La solicitud se valida por **un contacto histórico** verificado fuera de banda.
- **Solicitante, verificador y aprobador deben ser usuarios distintos**; prohibida la autoaprobación.
- No se activan dos versiones para el mismo proveedor, moneda y uso.
- En caso de falla se revierte la activación; se conserva el historial, sin exponer cuentas completas.
- El agente de IA solo recomienda intervención humana, no modifica beneficiarios ni ejecuta pagos.

# KPIs Propuestos

| Indicador | Meta de diseño |
|---|---|
| Activaciones con doble control | 100 % |
| Activaciones sin autorización | 0 |
| Tiempo hábil de resolución | ≤ 24 horas |
| Verificación fuera de banda completa | 100 % |
| Solicitudes pendientes vencidas | ≤ 5 % |
| Alertas revisadas por responsables humanos | 100 % |

Las metas son **propuestas**: no se presentan como mediciones de una empresa real.

# Relación con IA

Definición del contrato de entradas/salidas de un agente de riesgo que identifica discrepancia de titular, cambios frecuentes, canales desconocidos o solicitudes cercanas a pagos. Emite señales explicables y `REVIEW` o `ESCALATE`; **nunca** autoaprueba, activa una cuenta ni ejecuta pagos.

# Relación con Base de Datos

Modelo lógico de `bp_bank_change_request`, `bp_bank_change_verification`, `bp_bank_change_approval`, `bp_bank_account_version` y `bp_bank_change_audit` vinculados a `CardCode`. Se documenta compatibilidad:

- **Ulises / SAP B1:** `OCRD` (maestro), `OCRB` (datos bancarios), `ACRD` (historial).
- **Diego / PostgreSQL propuesto:** `bp.business_partners`, `status`, `blocked_all`, `blocked_purchases` y `bp.audit_log`.
- Diferencia entre código de tipo `P` en documento de Ulises y `V` en PR #333; la transformación debe definirse antes de integrar.

El PR #333 **no incorpora** una tabla bancaria ni un flujo para este cambio; esta contribución es una especificación adicional, **no un parche SQL operativo**.

# Evidencias

- [Issue individual #240](https://github.com/jesusrevilla/ERP-simulator/issues/240).
- [Plan de trabajo](https://github.com/CristianGodinez/ERP-simulator/blob/feature/183016/Business-Partners/CristianGodinez/plan_183016/ISSUE_plan_de_trabajo_183016.md).
- [Análisis funcional, reglas, casos y KPIs](https://github.com/CristianGodinez/ERP-simulator/blob/feature/183016/Business-Partners/CristianGodinez/plan_183016/Proceso_Cambio_Bancario_Proveedores.md).
- [Comparación concreta con los PR #320 y #333](https://github.com/CristianGodinez/ERP-simulator/blob/feature/183016/Business-Partners/CristianGodinez/plan_183016/Integracion_Equipo_2026-11-30.md).
- [Diagrama BPMN 2.0](https://github.com/CristianGodinez/ERP-simulator/blob/feature/183016/Business-Partners/CristianGodinez/plan_183016/cambio_bancario_proveedores.bpmn).

# Resultado Obtenido

Se proporciona al equipo un proceso individual modelado, medible y verificable para prevenir la sustitución no autorizada del destino bancario de proveedores.

**Alcance real de esta entrega:** planeación funcional, criterios de aceptación y documentación. **No se ejecutaron pagos, integraciones productivas con SAP B1/PostgreSQL ni pruebas automatizadas del proceso bancario**. Los PR #320 y #333 estaban abiertos durante la revisión del 30/11/2026.
