# Proyecto Integrador ERP Inteligente — Módulo BOM (Lista de Materiales)

- **Matrícula:** 182934
- **Tema General del Proyecto:** Proyecto Integrador ERP Inteligente - BOM
- **Issue de Referencia:** #237
- **Enfoque de la Solución:** Prevención y resolución asistida de referencias circulares mediante validación de grafos en el ERP (DAG/DFS) y Agentes Inteligentes.

---

## Índice de Entregables

| # | Entregable | Archivo | Descripción |
| :-: | :--- | :--- | :--- |
| 1 | **Diagramas BPMN** | [`01_diagramas_bpmn.md`](./01_diagramas_bpmn.md) | Modelado formal del proceso actual (As-Is) y optimizado (To-Be) diferenciado por actor. |
| 2 | **Diagramas de Flujo** | [`02_diagramas_flujo.md`](./02_diagramas_flujo.md) | Lógica del algoritmo preventivo de detección de ciclos (DFS) y flujo del Agente Inteligente. |
| 3 | **Casos de Uso** | [`03_casos_de_uso.md`](./03_casos_de_uso.md) | Especificación de interacciones clave (alta/edición BOM, bloqueo, agente IA, ECO, retrabajo y auditoría). |
| 4 | **Reglas de Negocio** | [`04_reglas_de_negocio.md`](./04_reglas_de_negocio.md) | Políticas obligatorias de integridad estructural, ECO, separación de retrabajos y permisos RBAC. |
| 5 | **KPIs** | [`05_kpis.md`](./05_kpis.md) | Matriz de indicadores de desempeño con fórmula, frecuencia, responsable y metas cuantificables. |
| 6 | **Evidencias** | [`06_evidencias.md`](./06_evidencias.md) | Casos de prueba (ciclos directos y multinivel), prototipo de alertas, diagnóstico del agente y validación en Python. |

---

## 1. Proceso ERP Asignado: Lista de Materiales (BOM)
La **Lista de Materiales o BOM (Bill of Materials)** es el proceso empresarial encargado de definir, estructurar y mantener el registro completo y jerárquico de todas las materias primas, componentes, subensambles, piezas y cantidades exactas necesarias para fabricar o ensamblar un producto terminado.

Dentro del ERP, el BOM actúa como la **"receta maestra" de producción**: funciona como el eje de datos maestros que conecta el área de diseño e ingeniería con la planificación de la producción (MRP), las compras, el control de inventarios y el cálculo de costos financieros (*cost roll-up*).

---

## 2. Problema de Negocio

### 2.1 Situación Actual
La gestión actual del BOM carece de validaciones automáticas y controles de integridad estructural al crear o modificar relaciones padre-hijo entre artículos. Esto origina **referencias circulares** (ciclos o bucles recursivos), donde un producto o subensamble se incluye a sí mismo como componente de manera directa o indirecta.

**Causas principales identificadas:**
1. Errores de captura manual al duplicar estructuras de BOM existentes para crear nuevos productos.
2. Falta de coordinación entre Ingeniería, Producción y mantenimiento de datos maestros al actualizar versiones o sustituir componentes.
3. Modelado incorrecto de procesos de retrabajo o reciclaje, registrando el producto terminado como insumo de un subensamble previo en lugar de emplear órdenes de retrabajo independientes.

### 2.2 Tipos de Referencia Circular Identificados
- **Referencia circular directa:** Un artículo apunta a sí mismo como componente (`A → A`), o dos artículos dependen mutuamente entre sí (`A → B → A`).
- **Referencia circular indirecta (multinivel):** El ciclo se oculta a través de varios niveles de la jerarquía (`A → B → C → A`), volviéndose prácticamente indetectable de forma visual en BOMs extensos.

---

## 3. Objetivo y Beneficios Esperados

**Objetivo:** Garantizar la integridad estructural de las Listas de Materiales (BOM) dentro del ERP mediante la detección y bloqueo automático de referencias circulares (directas e indirectas) antes de su guardado o liberación.

| Beneficio | Impacto Organizacional |
| :--- | :--- |
| **Continuidad operativa** | Elimina bucles infinitos y caídas durante las corridas del MRP, asegurando planes de producción y compras puntuales sin riesgo de paros de línea. |
| **Precisión financiera** | Garantiza cálculos exactos del costo acumulado (*cost roll-up*) y una correcta valorización de inventarios. |
| **Eficiencia del equipo** | Reduce drásticamente el tiempo que Ingeniería y Planeación invierten en rastrear y corregir errores manualmente en estructuras multinivel. |
| **Confiabilidad de datos** | Mantiene datos maestros íntegros en el ERP y elimina la dependencia de controles paralelos en hojas de cálculo externas. |

---

## 4. Actores Involucrados

| Actor / Área | Responsabilidad en el Proceso BOM |
| :--- | :--- |
| **Ingeniería de Producto / Diseño** | Crea, estructura y actualiza las versiones del BOM. Punto clave donde aplica la validación preventiva y el flujo ECO. |
| **Planeación de la Producción (MRP)** | Ejecuta la explosión de materiales para programar manufactura; área más afectada si un ciclo bloquea el MRP. |
| **Producción / Manufactura** | Utiliza el BOM liberado para ensamblar productos terminados y reportar el consumo real de materiales en planta. |
| **Compras** | Depende de los requerimientos netos del BOM para emitir órdenes de compra oportunas y evitar desabasto. |
| **Almacén** | Gestiona el surtido de componentes (*picking*) hacia líneas de producción y el descuento automático de inventarios (*backflushing*). |
| **Finanzas / Costos** | Utiliza la estructura del BOM para calcular el *cost roll-up*, valuar inventarios y determinar márgenes de rentabilidad. |
| **TI / Administración del ERP** | Configura, mantiene y supervisa los controles de validación automática, permisos y la integridad de datos maestros. |
| **Agente Inteligente (Propuesta To-Be)** | Diagnostica ciclos en lenguaje natural, sugiere correcciones, ejecuta auditorías proactivas y coordina notificaciones de impacto. |

---

## 5. Flujo Actual y Problemas Identificados

### 5.1 Flujo Actual del Proceso (Resumen As-Is)
1. **Creación o modificación del BOM:** Ingeniería captura manualmente componentes o duplica estructuras existentes.
2. **Guardado y liberación sin validación:** El ERP persiste el cambio sin verificar la integridad jerárquica.
3. **Ejecución de procesos dependientes:** Planeación corre el MRP y Finanzas ejecuta el *cost roll-up*.
4. **Fallo por bucle infinito:** El ERP entra en recursividad infinita, provocando lentitud extrema, bloqueo o cancelación del proceso.
5. **Interrupción operativa:** Planeación, Compras y Finanzas quedan sin datos confiables y recurren a hojas de cálculo externas (Excel).
6. **Rastreo y corrección manual:** Ingeniería y TI auditan manualmente los niveles hasta encontrar el ciclo, corrigen el BOM y relanzan el MRP y costos.

### 5.2 Problemas Identificados
- **Retrasos:** Demoras en órdenes de fabricación y solicitudes de compra por cancelación del MRP, elevando el riesgo de paros de línea y entregas tardías.
- **Errores:** Distorsión o fallo en el *cost roll-up*, valuación incorrecta de inventarios y propagación de datos maestros inválidos.
- **Actividades manuales:** Auditoría visual multinivel y planeación temporal paralela en Excel.
- **Falta de información:** Ausencia de alertas preventivas que señalen el nivel o componente que cerró el ciclo.
- **Cuellos de botella:** Saturación de Ingeniería y TI en incidencias urgentes, deteniendo el flujo entre Planeación, Compras y Producción.

---

## 6. Propuesta de Mejora (ERP + Agentes Inteligentes)

### 6.1 Optimización mediante el ERP (Control Preventivo)
1. **Validación automática de grafos en tiempo real:** Ejecución de algoritmo DFS (búsqueda en profundidad) al crear, duplicar o modificar un BOM para garantizar un Grafo Acíclico Dirigido (DAG).
2. **Bloqueo inmediato con trazabilidad:** Impide guardar o liberar el BOM ante cualquier ciclo directo o multinivel, mostrando la ruta exacta (ej. `A → B → C → A`).
3. **Flujo formal de cambios (ECO):** Restringe la edición directa de BOMs activos; toda modificación pasa por una Orden de Cambio de Ingeniería con validación previa y aprobaciones.
4. **Separación de retrabajos:** Configuración de órdenes de retrabajo independientes para evitar que un producto terminado se registre como componente de sus propios subensambles.

### 6.2 Optimización mediante Agentes Inteligentes (Asistencia y Automatización)
1. **Diagnóstico y explicación inmediata:** Analiza la estructura multinivel bloqueada y explica en lenguaje natural qué componente causó el ciclo y su causa raíz probable.
2. **Sugerencia de corrección:** Propone automáticamente el reemplazo de código, ajuste jerárquico o apertura de orden de retrabajo usando historial de BOMs y catálogo maestro.
3. **Auditoría proactiva de datos maestros:** Revisa periódicamente estructuras heredadas y cargas masivas antes de la corrida nocturna del MRP.
4. **Coordinación automatizada:** Redacta resúmenes de impacto en costos y materiales y notifica a Ingeniería, Planeación y Finanzas para acelerar la liberación de la ECO.

---

## 7. Plan de Actividades

| Fase | Actividades Principales | Evidencia / Resultado |
| :--- | :--- | :--- |
| **1. Investigación** | Análisis teórico-técnico del BOM y su integración con MRP/Compras/Almacén/Costos; estudio de causas de referencias circulares, algoritmos en grafos (DFS) y casos de uso de agentes IA en gobernanza de datos maestros. | Marco técnico consolidado en `README.md` y `02_diagramas_flujo.md`. |
| **2. Levantamiento de Requisitos** | Identificación de los 7 actores, recopilación de incidencias (MRP, *cost roll-up*, Excel paralelo) y definición de requisitos funcionales y no funcionales. | `03_casos_de_uso.md` y `04_reglas_de_negocio.md`. |
| **3. Modelado del Proceso** | Diagramación del flujo actual (As-Is), mapeo de puntos de falla/cuellos de botella y diseño del flujo optimizado (To-Be) con ERP y Agente Inteligente. | `01_diagramas_bpmn.md`. |
| **4. Diseño de Mejoras** | Especificación de reglas preventivas DAG/DFS, separación de retrabajos, comportamiento de agentes IA y definición de matriz de KPIs. | `02_diagramas_flujo.md`, `04_reglas_de_negocio.md` y `05_kpis.md`. |
| **5. Documentación** | Consolidación del documento final, pruebas funcionales (ciclos directos e indirectos), prototipos de alerta y Pull Request en el repositorio. | `06_evidencias.md`, `README.md` y PR del Issue #237. |

---

## 8. Verificación de Criterios de Aceptación

- [x] **Documentación completa:** Integra proceso BOM, problema de referencia circular, objetivo, actores, flujo actual, problemas identificados, propuesta de mejora (ERP + IA), plan de actividades y evidencias.
- [x] **Proceso modelado:** Diagramas BPMN As-Is y To-Be por actor (`01_diagramas_bpmn.md`) y diagramas de flujo de validación DFS y Agente Inteligente (`02_diagramas_flujo.md`).
- [x] **KPIs definidos:** Matriz completa con fórmulas, responsables y metas cuantificables (`05_kpis.md`).
- [x] **Reglas de negocio documentadas:** Políticas sin ambigüedades para ciclos directos/multinivel, ECO, retrabajos y permisos RBAC (`04_reglas_de_negocio.md`).
- [x] **Pull Request generado:** Archivos versionados en `BOM/ERP/182934_PROYECTO/` (rama `feature/182934`) y PR vinculado al Issue #237 listo para revisión.
