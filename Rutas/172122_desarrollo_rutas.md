# Desarrollo del Proyecto Integrador ERP – Rutas (Hojas de Ruta)

Matrícula: 172122
Rama de trabajo: `feature/172122`
Título del Issue: `[Plan de Trabajo] Rutas - 172122`
Título del Pull Request: `[Entrega Final] Rutas - 172122`

---

# 5. Actividades del Proyecto

| Fase | Actividades aplicadas al proceso de Rutas | Producto |
|---|---|---|
| Análisis | Estudiar el concepto de hoja de ruta en MRP: operaciones, centros de trabajo y tiempos estándar (preparación y proceso). Identificar el problema: hojas sin validaciones, sin versiones y sin segregación de funciones. | Issue con el proceso y el problema de negocio |
| Levantamiento de Requisitos | Identificar actores (Creador, Aprobador, Planeación, Producción, Consulta, Finanzas, TI). Definir 16 requerimientos funcionales (RF-01 a RF-16) con prioridad, 18 reglas de negocio (RN-01 a RN-18) y los estatus permitidos. | Documento de requerimientos |
| Modelado | Diagrama BPMN con carriles por rol, diagrama de flujo del proceso y casos de uso. | BPMN, diagramas de flujo, casos de uso |
| Optimización | Proponer validaciones automáticas, liberación con aprobador distinto al creador, versionado, selección automática de la hoja, cálculo de tiempo total y agentes inteligentes de apoyo. | Propuesta de mejora y KPIs |
| Integración | Entregar al equipo de Bases de Datos los datos y consultas necesarios, y al equipo de IA las reglas y decisiones automatizables (secciones 6.1 y 6.2). | Requisitos para BD e IA |
| Documentación | Registrar hallazgos, pruebas (PU-01 a PU-18, PF-01 a PF-16), controles de integridad (DI-01 a DI-12), evidencias y resultados. | Documentación y Pull Request |

---

# 6. Relación con las Otras Materias

## 6.1 Relación con Bases de Datos

Proceso: Gestión de Hojas de Ruta

### Información necesaria

| Entidad | Datos principales |
|---|---|
| Materiales | Código, descripción, unidad, tipo (fabricación propia o compra) |
| Centros de trabajo | Código, descripción, estatus (activo o bloqueado) |
| Hojas de ruta | Número único, material, descripción, unidad, cantidad base, lote mínimo y máximo, vigencia (inicio y fin), estatus, versión |
| Operaciones de la hoja | Hoja, número de operación, centro de trabajo, tiempo de preparación, tiempo de proceso |
| Componentes por operación | Operación, componente de la lista de materiales, cantidad (cada componente en una sola operación) |
| Historial de cambios | Hoja, usuario, acción, fecha y hora, valor anterior y nuevo, motivo (en bloqueos) |
| Órdenes de producción | Número, material, cantidad, hoja y versión utilizada, copia de operaciones y tiempos |
| Usuarios y roles | Usuario, rol (Creador, Aprobador, Consulta), creador y aprobador de cada hoja |

### Restricciones propuestas para PostgreSQL (DI-10)

- `CHECK`: cantidad base mayor que cero; lote mínimo menor o igual al máximo; fecha final de vigencia no anterior a la inicial; tiempos no negativos.
- `UNIQUE`: número de hoja y número de operación dentro de la hoja.
- `FOREIGN KEY`: materiales y centros de trabajo deben existir.
- Sin cruce de rangos de lote para un mismo material con hojas vigentes (RN-10), por ejemplo con una restricción de exclusión sobre rangos:

```sql
EXCLUDE USING gist (material_id WITH =, rango_lote WITH &&) WHERE (estatus = 'Liberada')
```

- Sin borrado físico (solo estatus Bloqueada u Obsoleta) y tabla de historial que no permite `UPDATE` ni `DELETE`.
- Guardado de la hoja y sus operaciones en una sola transacción.

### Consultas requeridas

| Consulta | Utilidad | RF / RN |
|---|---|---|
| Hoja liberada y vigente para un material y una cantidad de lote | Selección automática al crear la orden | RF-08, RN-14 |
| Tiempo total de fabricación de una hoja para una cantidad | Preparación + (cantidad / cantidad base × tiempo de proceso) | RF-04, RN-18 |
| Hojas por material, centro de trabajo o estatus | Búsqueda | RF-09 |
| Materiales de fabricación propia sin hoja liberada | Revisión periódica | DI |
| Hojas liberadas que usan centros de trabajo bloqueados | Revisión periódica | RN-07 |
| Hojas con operaciones sin tiempos | Revisión periódica | RN-08 |
| Hojas en revisión pendientes y su antigüedad | Seguimiento del aprobador | RF-05 |
| Historial completo de una hoja (quién, qué, cuándo) | Auditoría | RF-07 |
| Órdenes abiertas que usan una versión determinada | Impacto de un cambio | RF-06, RN-15 |

## 6.2 Relación con Inteligencia Artificial

Proceso: Hojas de Ruta

| Regla de negocio | Si (condición) | Entonces (decisión del agente) |
|---|---|---|
| Material sin hoja | Un material de fabricación propia tiene órdenes planeadas y no existe hoja liberada y vigente | Generar una alerta y recomendar crear la hoja de ruta |
| Aprobación pendiente | Una hoja lleva más tiempo del permitido en estatus En revisión y hay órdenes que dependen de ella | Recordar al aprobador y priorizar la revisión |
| Centro bloqueado | Una hoja liberada usa un centro de trabajo que pasó a bloqueado | Alertar al ingeniero y recomendar una nueva versión o una ruta alternativa |
| Tiempos desviados | El tiempo real promedio difiere del estándar más allá de un umbral | Recomendar ajustar los tiempos en una nueva versión |
| Hoja incompleta | Una hoja en Borrador no tiene operaciones o tiene operaciones sin tiempos | Avisar al creador antes de enviarla a revisión |

Límite de la automatización: los agentes recomiendan y alertan. La liberación, el bloqueo y la creación de versiones siguen siendo decisiones humanas con segregación de funciones (RN-12).

---

# 7. Pull Request Final

- Título: `[Entrega Final] 172122 - Hojas de Ruta (Rutas)`
- Se genera desde el fork hacia el repositorio original.
- Integra toda la documentación relacionada con el Issue e incluye `Closes #226`.
- El contenido listo para pegar está en `172122_pull_request_rutas.md`.

---

# 8. Plantilla del Pull Request

Ver `172122_pull_request_rutas.md`.

---

# 9. Flujo de Trabajo Esperado

| Paso | Acción | Detalle |
|---|---|---|
| 1 | Fork | Hacer fork del repositorio original en GitHub |
| 2 | Branch | `git checkout -b feature/172122` |
| 3 | Issue | Crear el Issue `[Plan de Trabajo] Rutas - 172122` con la plantilla |
| 4 | Análisis del proceso ERP | Estudio del proceso y del problema de negocio |
| 5 | Reglas de negocio | RN-01 a RN-18 y estatus permitidos |
| 6 | KPIs | Definición de indicadores con metas |
| 7 | Documentación | Diagramas, casos de uso, pruebas y relación con BD e IA |
| 8 | Commits | Commits pequeños con mensajes claros |
| 9 | Pull Request | `[Entrega Final] Rutas - 172122` |
| 10 | Integración | Revisión e integración al repositorio original |

Comandos de referencia:

```bash
git clone <url-de-tu-fork>
cd <repositorio>
git checkout -b feature/172122

git add .
git commit -m "docs: agrega diagrama BPMN de hojas de ruta"
git commit -m "docs: agrega reglas de negocio RN-01 a RN-18"
git commit -m "docs: agrega KPIs y relacion con BD e IA"

git push origin feature/172122
```

---

# 10. Entregables Esperados

| Entregable | Descripción | Contenido para Rutas |
|---|---|---|
| Issue Individual | Plan de trabajo y alcance | Issue con la plantilla completa |
| Diagramas BPMN | Modelado del proceso | BPMN con carriles (Creador, Sistema MRP, Aprobador, Planeador) en Mermaid, SVG y PNG |
| Casos de Uso | Interacciones entre actores y ERP | Casos de uso de crear, liberar, versionar, bloquear y consultar hojas |
| Reglas de Negocio | Condiciones operativas | RN-01 a RN-18 y estatus permitidos |
| KPIs | Métricas de desempeño | Tiempo de ciclo de liberación, exactitud del cálculo, selección automática, entre otros |
| Documentación | Descripción funcional completa | Requerimientos (RF), pruebas unitarias y funcionales, integridad de datos y relación con BD e IA |
| Pull Request | Integración final | PR con la plantilla completa |

---

# 11. Resultado Esperado

Al finalizar, el proceso de Hojas de Ruta quedará documentado y optimizado como el vínculo entre la operación de planeación de la producción y las soluciones tecnológicas del ERP Inteligente:

- Para el equipo de Bases de Datos: las entidades, restricciones y consultas necesarias para guardar hojas, operaciones, versiones e historial con integridad.
- Para el equipo de Inteligencia Artificial: reglas claras y decisiones delimitadas (alertas, recomendaciones y seguimiento) que apoyen al creador, al aprobador y a planeación sin sustituir la aprobación humana.
- Para el negocio: hojas correctas, completas y trazables, con tiempos de fabricación consistentes y órdenes que siempre usan la hoja liberada y vigente.
