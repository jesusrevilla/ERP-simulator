# Compatibilidad con las aportaciones del equipo — 30/11/2026

**Alumno:** Cristian Ricardo Godinez Limones · Matrícula **183016**  
**Carpeta:** `Business-Partners/CristianGodinez/plan_183016/`  
**Proceso:** control de cambios de cuentas bancarias de proveedores ya dados de alta  
**Estado:** análisis funcional para integrar posteriormente; **no hay integración técnica ejecutada ni cambios a tablas de compañeros**.

## 1. Referencias concretas revisadas

| Fuente | Qué aporta | Diferencia con el proceso 183016 |
|---|---|---|
| [Issue #216 de Ulises Loredo](https://github.com/jesusrevilla/ERP-simulator/issues/216) | Alta y mantenimiento general, duplicidad fiscal, crédito, bloqueo y baja | Nuestra solicitud se enfoca **solo en cambiar el destino bancario después del alta** |
| [PR #320 de Ulises](https://github.com/jesusrevilla/ERP-simulator/pull/320) | Documenta `OCRD`, `CRD1`, `OCPR`, `OCRB`, `ACRD` y autorizaciones de cambios sensibles; CU-04 cubre actualización genérica | Proponemos especializar **CU-04 (bancos)** con una cadena de verificación verificable y prohibición de activar cuentas pendientes |
| [Issue #217](https://github.com/jesusrevilla/ERP-simulator/issues/217) | Expediente centralizado, desempeño y calidad de información de Business Partners | Nuestra información bancaria enlaza al expediente mediante el identificador del socio, sin replicar su maestro |
| [PR #333 — esquema relacional](https://github.com/jesusrevilla/ERP-simulator/pull/333) | Propuesta de esquema PostgreSQL `bp`: `business_partners`, proveedores, reglas MRP, pedidos, auditoría y Neo4j | Se reutilizaría el `CardCode` y su estatus como punto de integración **cuando se integre ese PR** |
| [PR #331 de Ulises](https://github.com/jesusrevilla/ERP-simulator/pull/331) | Recibos, entregas y trazabilidad logística | Solo eventual consumidor del estado del socio; este plan **no toca** recibos/entregas |

**Estado al revisar (30/11/2026):** los PR **#320, #331 y #333 están abiertos** y por tanto sus archivos propuestos **no se asumen fusionados en `development`**. Esta nota se basa en sus ramas y archivos de cambio. `development` mantiene la guía general `Business-Partners/business-partners.md` y la contribución previa del alumno.

## 2. Contratos reales y mapeo propuesto

Dos referencias de implementación distintas **no son automáticamente intercambiables**:

| Concepto | Documento de Ulises (enfoque SAP B1) | PR #333 (PostgreSQL del simulador) | Propuesta 183016 |
|---|---|---|---|
| Maestro de socio | `OCRD` | `bp.business_partners` | Solo **referenciar**, nunca crear un segundo maestro |
| Identificador | `OCRD.CardCode` | `bp.business_partners.card_code` | `card_code` como FK en una extensión futura |
| Tipo proveedor | Su documentación utiliza la letra `P` para proveedor | `card_type IN ('C','V','L')` y `V` = proveedor | En el simulador se verifica `card_type='V'`; **se debe mapear** para cualquier integración con SAP B1 |
| Estado de actividad | `validFor` y `frozenFor` | `status='ACTIVE'/'INACTIVE'`, `blocked_all`, `blocked_purchases`, `valid_from/valid_to` | Comprobar tipo, actividad, bloqueos y vigencia antes de registrar solicitud |
| Cuenta bancaria | `OCRB` | **No hay tabla de cuentas bancarias en el esquema propuesto del PR #333** | Diseñar `bp_bank_account_version` **como extensión**; no afirmar que existe |
| Bitácora | `ACRD` como referencia documental | `bp.audit_log`, `bp.document_attempts` | Bitácora *específica* de decisiones/expedientes bancarios, enmascarada |
| Autorización | `OWDD`/`WDD1` aparecen en documentación de SAP B1 | No hay flujo de doble aprobación para cuentas bancarias en PR #333 | Diseñar aprobación independiente y preservar evidencia de cada actor |

**No copiar** estructuras o decisiones directamente de `OCRB` a `bp.business_partners`. Los nombres de tablas SAP son referencias de la propuesta de Ulises y no implican que esas tablas existan dentro de PostgreSQL.

### Entradas mínimas que necesitaría el futuro proceso

- Del socio: `card_code`, `card_type`, `status`, `blocked_all`, `blocked_purchases`, `valid_from`, `valid_to`.
- Del contacto preexistente: identificador del contacto verificado y un canal histórico protegido; la evidencia debe ser referencia segura, no datos completos en logs.
- Del cambio: `request_id`, `old_account_version_id`, token protegido de la nueva cuenta, últimos cuatro dígitos, país, moneda, titular, solicitante y fechas.
- De verificación/aprobación: usuarios **diferentes**, momento, resultado y referencia al comprobante.
- Para pagos: consulta **solo** de la versión bancaria activa/aprobada correspondiente al `CardCode`; aplicar bloqueo especial de pagos únicamente si Finanzas lo ordena.

### Contrato de respuesta hacia Tesorería (ilustrativo, no endpoint existente)

```json
{
  "card_code": "BP-V-001",
  "request_id": "BCR-183016-001",
  "status": "PENDING_APPROVAL",
  "bank_account_approved_for_payment": false,
  "new_account_masked": "**************1234",
  "requires_human_decision": true
}
```

El estado `PENDING_APPROVAL` se refiere **solo a la cuenta propuesta**. La cuenta vigente y previamente aprobada continúa disponible según la política de riesgo; no hay sustitución prematura.

## 3. Encadenamiento con las reglas actuales de Business Partners

**Primera comprobación:** usar los criterios de elegibilidad del socio **sin reutilizar su función como validador bancario**. En el PR #333, `bp.fn_check_partner_eligibility` examina documentos comerciales (`SALES_ORDER`/`PURCHASE_ORDER`), pero **no es una autorización bancaria**. La versión de cambio bancario debe tener su propia política y estados.

**Segunda comprobación:** validar identidad por el canal de contacto verificado anterior a la solicitud. Un teléfono o correo recién cambiado no es suficiente.

**Tercera comprobación:** controles de segregación entre solicitante, verificador y aprobador, con decisiones registradas; el agente IA solo puede señalar anomalías.

**Cuarta comprobación:** activar cuenta nueva y desactivar versión anterior en una única operación transaccional, con auditoría atómica. No ejecutar pagos ni crear órdenes a partir de este documento.

## 4. Decisiones y responsabilidades IA / BD

| Componente | Contrato | No puede hacer |
|---|---|---|
| Datos Maestros ERP | Verificar socio elegible, validar datos, generar solicitud y conservar versión | Cambiar la cuenta activa sin aprobaciones |
| Base de Datos | Integridad referencial a BP, control de versión, unicidad de solicitud abierta, fechas, auditoría y protección de datos | Exponer número bancario completo en JSON público |
| Agente IA | `risk_band`, señales explicables, `REVIEW`/`ESCALATE`, recomendación de prioridad | Aprobar solicitudes, registrar cuentas activas o autorizar pagos |
| Finanzas verificador | Confirmación independiente por contacto preexistente | Aprobar la misma solicitud |
| Finanzas aprobador | Resolución motivada y distinta de los otros responsables | Ser solicitante o verificador |
| Tesorería | Consultar solo cuenta aprobada/vigente | Pagar a nueva cuenta en `PENDING` |

## 5. Controles de aceptación

| ID | Entrada / simulación | Resultado requerido |
|---|---|---|
| INT-BP-01 | `BP-V-001` activo y sin bloqueo, documentación válida | Solicitud `PENDING_VERIFICATION`, cuenta vigente **sin cambios** |
| INT-BP-02 | Mismo usuario solicita, verifica y aprueba | Rechazar `SEGREGATION_OF_DUTIES` |
| INT-BP-03 | Contacto de comprobación proporcionado en el propio correo de cambio | No contar como verificación; escalar |
| INT-BP-04 | Nueva cuenta pendiente y Tesorería solicita versión aprobada | La cuenta nueva no aparece entre las elegibles |
| INT-BP-05 | Verificación y aprobación humanas distintas, evidencia completa | Activar nueva versión y desactivar anterior atómicamente |
| INT-BP-06 | Proveedor `INACTIVE` o `blocked_all=true` | No iniciar cambio normal; resolver excepción documentada |
| INT-BP-07 | Solicitud de alto riesgo detectada por IA | Alerta `ESCALATE`; no aprobación automática |
| INT-BP-08 | Fallo de escritura al activar | Rollback sin dos versiones activas ni pérdida de cuenta previa |

**Estado de los ocho casos:** especificados, **aún no ejecutados contra PostgreSQL ni SAP B1**.

## 6. KPIs y metas

Se mantienen los 6 KPIs del [documento funcional](Proceso_Cambio_Bancario_Proveedores.md): doble control (100%), activaciones no autorizadas (0), horas hábiles de resolución (≤24), evidencia fuera de banda (100%), pendientes vencidas (≤5%) y alertas revisadas (100%). Son **objetivos propuestos** sin línea base validada.

El KPI de **exactitud fiscal/bancaria** de Ulises contempla el dato maestro general; nuestra métricas **no lo reemplazan**: miden específicamente el flujo de modificación bancaria.

## 7. Decisión de integración

Este PR de 183016 será **solo de planeación de la materia ERP**: diagrama BPMN, casos, reglas, KPIs, análisis, contratos IA/BD y evidencias de diseño. La futura implementación relacional debe integrar con la versión de `bp.business_partners` que finalmente se fusione; **no ejecutamos ni modificamos el PR #333**.

Se mantienen intactos los archivos de Ulises y del equipo. Esta aportación se limita a `Business-Partners/CristianGodinez/plan_183016/` y debe vincularse al [Issue #240](https://github.com/jesusrevilla/ERP-simulator/issues/240) mediante `Closes #240`.
