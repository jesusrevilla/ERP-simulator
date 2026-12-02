# Aportación individual 183016 — Business Partners

**Cristian Ricardo Godinez Limones · Matrícula 183016**  
**Proyecto:** ERP Inteligente / TechAssembly S.A.  
**Issue:** [#240 — Plan de Trabajo](https://github.com/jesusrevilla/ERP-simulator/issues/240)  
**Tema:** cambio seguro de cuentas bancarias de proveedores.

Este material forma parte de la **carpeta compartida de Business Partners** y no reemplaza los archivos de Ulises ni los módulos del equipo.

## Archivos de esta entrega

1. [ISSUE_plan_de_trabajo_183016.md](ISSUE_plan_de_trabajo_183016.md) — plan y alcance siguiendo el esquema del profesor.
2. [Proceso_Cambio_Bancario_Proveedores.md](Proceso_Cambio_Bancario_Proveedores.md) — AS-IS / TO-BE, actores, reglas de negocio, 7 casos de uso, 6 KPIs, contrato IA/BD y escenarios.
3. [cambio_bancario_proveedores.bpmn](cambio_bancario_proveedores.bpmn) — modelo de proceso BPMN 2.0.
4. [Integracion_Equipo_2026-11-30.md](Integracion_Equipo_2026-11-30.md) — compatibilidad y diferencias respecto de las entregas de Ulises (#320) y de la base de datos (#333).
5. [PR_ENTREGA_FINAL_183016.md](PR_ENTREGA_FINAL_183016.md) — descripción lista para el Pull Request con vínculo al Issue #240.

## Aporte concreto

La documentación general del socio ya contempla modificaciones en información bancaria. El alcance de **183016** propone el control de un **cambio bancario delicado**: registrar la solicitud, comprobar la identidad por un contacto previamente verificado, exigir aprobaciones de responsables distintos, versionar el destino bancario y activar solo una versión aprobada.

El proceso **no** pretende implementar directamente el ERP, reemplazar `OCRB` en SAP Business One, ni modificar los esquemas PostgreSQL/MRP de otros alumnos.

## Estado de integración

- **Preparado en el fork del alumno:** `feature/183016`.
- **Destino de revisión:** `jesusrevilla/ERP-simulator:development`.
- **Issue:** #240.
- La integración a `development` depende de un **Pull Request aprobado y fusionado**.
- Esta entrega es **funcional y documental**, sin mediciones reales ni ejecución de pagos.
