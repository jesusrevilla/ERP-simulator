# Entregable 4: Catálogo de Reglas de Negocio

- **Matrícula:** 182934
- **Issue:** #237
- **Objetivo:** Definir sin ambigüedades las políticas obligatorias de integridad estructural, control de versiones, manejo de retrabajos y permisos por rol en el módulo BOM.

---

## 1. Políticas de Integridad Estructural y Gobierno del BOM

| ID | Dominio | Regla de Negocio | Severidad | Mecanismo de Cumplimiento en el ERP |
| :--- | :--- | :--- | :--- | :--- |
| **RN-01** | Ciclos Directos (Autorreferencia) | Ningún artículo puede ser registrado como componente directo de sí mismo (`parent_item_id != child_item_id`). | Crítica | Validación síncrona en capa de negocio y restricción `CHECK (parent_item_id <> child_item_id)` en BD. Bloqueo con error `ERR_BOM_SELF_REF`. |
| **RN-02** | Ciclos Directos (Bidireccionales) | Dos artículos no pueden depender mutuamente entre sí (`A → B` y `B → A`). | Crítica | Bloqueo inmediato previo al guardado con alerta de ruta `A → B → A` (`ERR_BOM_CIRCULAR_REF`). |
| **RN-03** | Ciclos Indirectos (Multinivel) | Ninguna cadena de relaciones padre-hijo de longitud $N \ge 2$ puede cerrarse sobre un ancestro (`A → B → ... → A`). Toda la estructura del BOM debe constituir estrictamente un Grafo Acíclico Dirigido (DAG). | Crítica | Ejecución obligatoria del algoritmo DFS en cada alta, modificación, duplicado o importación masiva. *Rollback* automático y envío de ruta al Agente IA. |
| **RN-04** | Control de Versiones y Flujo ECO | Queda prohibida la edición directa de un BOM en estado `LIBERADO`. Cualquier modificación debe gestionarse mediante una Orden de Cambio de Ingeniería (`ECO`) que genere una nueva versión numerada (`v1.0 → v1.1`) sujeta a validación DFS y aprobación formal. | Alta | Bloqueo de `UPDATE/DELETE` sobre registros `LIBERADO`; únicamente se permite crear versiones borrador vinculadas a un `eco_id` válido. |
| **RN-05** | Separación de Órdenes de Retrabajo | Ningún producto terminado ni subensamble puede incorporarse como insumo de sus propios subensambles dentro de un BOM estándar para simular retrabajo o reciclaje. Dichos procesos deben gestionarse exclusivamente mediante **Órdenes de Retrabajo independientes**. | Alta | Bloqueo preventivo por `RN-03` + detección de clasificación de artículo por el Agente IA sugiriendo apertura de `RW-ORDER`. |
| **RN-06** | Validez de Artículos y Cantidades | Solo se permite vincular artículos con estado `ACTIVO` en el Maestro de Artículos y con cantidad estrictamente mayor a cero (`quantity > 0`) y unidad de medida consistente. | Alta | Validación referencial contra tabla maestra de artículos y restricción `CHECK (quantity > 0)`. |
| **RN-07** | Permisos por Rol (RBAC) | El acceso de creación, modificación, aprobación y liberación de BOMs está estrictamente segmentado por rol organizacional (ver Matriz RBAC en la Sección 2). | Alta | Control de autorización basado en roles (RBAC) validado en API y capa de persistencia. |
| **RN-08** | Trazabilidad y Auditoría Inmutable | Todo intento bloqueado por referencia circular, así como toda creación, aprobación o liberación de versión ECO, debe quedar registrado en una bitácora inmutable (usuario, fecha/hora UTC, relación intentada, ruta exacta del ciclo y acción correctiva). | Media | Inserción automática en `bom_audit_log` aun cuando la transacción principal haga *rollback*. |
| **RN-09** | Aislamiento Pre-MRP y Cost Roll-up | Las corridas oficiales de MRP y el cálculo acumulado de costos (*cost roll-up*) únicamente pueden consumir versiones de BOM en estado `LIBERADO` y sin hallazgos críticos abiertos en la auditoría proactiva. | Crítica | Filtro obligatorio `status = 'RELEASED'` en consultas de MRP/Costos + verificación de sello `PRE_MRP_OK`. |
| **RN-10** | Validación en Cargas Masivas | Las importaciones masivas (CSV/Excel/API) deben validarse de manera atómica como grafo completo antes de aplicarse: si una fila introduce un ciclo, se rechaza el lote o el subgrafo conflictivo y se reportan todas las rutas detectadas. | Crítica | Validación en área de *staging* con DFS antes del *commit* a tablas productivas. |

---

## 2. Matriz de Permisos por Rol (RBAC)

| Rol / Área | Consultar BOM Liberado | Crear Borrador / Iniciar ECO | Aprobar / Liberar ECO | Ejecutar MRP / Cost Roll-up | Configurar Reglas y Auditoría |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Ingeniería de Producto (Editor)** | Sí | Sí | No | No | No |
| **Ingeniería de Producto (Aprobador)** | Sí | Sí | Sí | No | No |
| **Planeación de la Producción (MRP)** | Sí | No | Revisión de impacto | Sí (MRP) | No |
| **Producción / Manufactura** | Sí | No | No | No | No |
| **Compras** | Sí | No | No | No | No |
| **Almacén** | Sí | No | No | No | No |
| **Finanzas / Costos** | Sí | No | Revisión de impacto | Sí (*Cost Roll-up*) | No |
| **TI / Administración ERP** | Sí | No | No | Soporte técnico | Sí |
| **Agente Inteligente (Servicio)** | Sí (Lectura) | Borradores sugeridos | No (Solo notifica) | Pre-auditoría | Auditoría proactiva |
