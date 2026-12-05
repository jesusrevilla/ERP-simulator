# Resumen
Documentación y propuesta funcional de **Integridad de las Transacciones (Control de Atomicidad e Integración Físico-Contable)** para el ERP Inteligente, orientada a garantizar transacciones indivisibles (ACID), consistencia entre módulos logísticos y financieros, trazabilidad de extremo a extremo mediante folios maestros y coordinación con Bases de Datos e Inteligencia Artificial para asegurar la exactitud del motor MRP.

Closes #222

---

# Actividades Realizadas
- **Análisis:** Estudio del proceso empresarial asignado y del flujo actual de transacciones multi-módulo (recepciones de órdenes de compra, surtidos a piso, consumos de materia prima en producción y generación de pólizas contables), identificando rupturas de integración, registros huérfanos y duplicidad de material en tránsito.
- **Levantamiento de Requisitos:** Identificación de actores (Almacén, Compras, Producción, Planificador MRP, Finanzas, TI), actividades críticas y reglas de negocio, así como requisitos funcionales de atomicidad (`COMMIT`/`ROLLBACK`) e idempotencia para pruebas unitarias y de integración.
- **Modelado:** Documentación de procesos utilizando diagramas y flujos (*As-Is* y *To-Be*), junto con casos de uso representativos sobre operaciones físico-contables y manejo de fallos de conexión.
- **Optimización:** Propuesta de mejoras mediante el ERP y automatización (orquestación transaccional "todo o nada", folios maestros de trazabilidad cruzada, bloqueos de concurrencia por SKU-Almacén, reintentos idempotentes y apoyo de agentes inteligentes para auditoría preventiva pre-MRP y reconciliación).
- **Integración:** Coordinación de requerimientos con Inteligencia Artificial y Bases de Datos (estructuras relacionales, claves foráneas, bitácoras transaccionales, consultas de paridad y reglas de decisión operativa).
- **Documentación:** Registro de hallazgos, evidencias, archivos técnicos, capturas e imágenes de los trabajos realizados y resultados en el repositorio.

---

# Diagramas Generados
- **Diagramas de flujo y BPMN (*As-Is* y *To-Be*):** Modelado de las rupturas físico-contables actuales entre Almacén, Compras y Contabilidad frente al flujo optimizado con transacciones atómicas y compuerta de auditoría previa al MRP.
- **Casos de uso:** Especificación detallada sobre *Registrar recepción de compra atómica*, *Registrar consumo de materia prima en producción* y *Auditar paridad físico-contable pre-MRP* ante excepciones o caídas de red.
- **Diagramas de secuencia/decisión:** Lógica de confirmación en dos fases, ejecución de `ROLLBACK` automático ante fallos parciales, encolamiento idempotente y coordinación con los agentes inteligentes.

---

# Reglas de Negocio Definidas
- **Atomicidad multi-módulo ("Todo o Nada"):** Toda operación que afecte inventarios (recepción de OC, surtido, consumo de OF o devolución) debe actualizar simultáneamente el Kardex, el estatus del documento origen/destino y la póliza contable; ante cualquier fallo parcial se ejecuta un `ROLLBACK` total sin dejar registros huérfanos.
- **Trazabilidad única de extremo a extremo:** Cada evento transaccional genera un identificador maestro e inmutable (`transaction_id`) que vincula el documento logístico, el movimiento de almacén y el asiento financiero en el libro mayor.
- **Idempotencia ante reintentos y fallos de red:** Ninguna transacción reenviada tras un *timeout* o caída temporal de servicio podrá aplicarse dos veces si su `transaction_id` ya figura en estado `COMMITTED`, evitando duplicidad de stock o pólizas.
- **Control de transiciones de estado y bloqueos:** Validación estricta de estados válidos por documento (ej. prohibir cerrar una OC sin póliza de provisión o descontar stock sin disponibilidad real mediante bloqueos de concurrencia a nivel SKU-Almacén) y respeto a cierres de periodo contable.
- **Compuerta de integridad pre-MRP:** El motor MRP excluye o retiene el cálculo de requerimientos netos para cualquier SKU que presente transacciones en estado `PENDING` o discrepancias entre el saldo físico y el material en tránsito hasta su conciliación.

---

# KPIs Propuestos
- **Tasa de integridad transaccional (Físico-Contable):** Porcentaje de movimientos de inventario que completan la actualización de documento origen y póliza contable en el primer intento (Meta: `100%`).
- **Índice de transacciones huérfanas o desincronizadas:** Número de registros incompletos detectados por semana entre los módulos de Compras, Almacén y Contabilidad (Meta: `0 registros`).
- **Exactitud de material en tránsito en MRP:** Nivel de coincidencia entre las órdenes de compra abiertas reportadas al MRP y el material físicamente pendiente de ingreso (Meta: `>= 99.8%`).
- **Tiempo de ciclo de conciliación y cierre:** Reducción de horas invertidas por Finanzas y Almacén en cuadrar el auxiliar de inventario contra el libro mayor contable (Meta: reducción `>= 90%`).
- **Tasa de reversiones y recuperaciones exitosas sin residuos:** Porcentaje de fallos o caídas de red resueltos mediante `ROLLBACK` automático o reintento idempotente sin dejar saldos inconsistentes (Meta: `100%`).
- **Tiempo medio de recuperación ante fallos (MTTR):** Tiempo promedio desde que se detecta una transacción interrumpida hasta su reversión o reprocesamiento confirmado (Meta: `< 1 minuto`).

---

# Relación con IA
- **Agente Verificador de Integridad Pre-MRP:** Escanea automáticamente antes de cada corrida del MRP la paridad 1:1 entre movimientos de Kardex, estatus de órdenes en tránsito y pólizas contables; si detecta transacciones huérfanas o inconsistentes, aísla el SKU afectado, detiene la emisión errónea de órdenes y alerta al Planificador y a TI.
- **Agente de Reconciliación y Recuperación Autónoma:** Detecta transacciones interrumpidas por fallos de red o *timeouts*, las encola bajo su `transaction_id` único y ejecuta reintentos idempotentes controlados, o genera un diagnóstico guiado de corrección cuando existe un error de negocio.
- **Trazabilidad de decisiones asistidas:** Registro inmutable en bitácora de todas las detecciones, aislamientos de SKU y reintentos ejecutados por los agentes junto con su contexto operativo para mantener la auditabilidad financiera y logística.

---

# Relación con Base de Datos
- **Información a almacenar:** Entidades maestras y transaccionales vinculadas mediante integridad referencial (`transaction_id` como clave de enlace entre `transacciones_maestras`, `kardex_inventario`, `ordenes_compra_detalle`, `ordenes_fabricacion` y `polizas_contables`), estados explícitos de ciclo de vida (`PENDING`, `COMMITTED`, `ROLLED_BACK`), controles de bloqueo/versión y bitácora inmutable de auditoría con marcas de tiempo y sesión.
- **Consultas requeridas:** Consultas de detección de transacciones huérfanas (`LEFT JOIN` entre Kardex, órdenes y pólizas buscando registros nulos o pendientes), consultas de conciliación agregada de saldos valuados en almacén contra cuentas contables, y extracción filtrada de material en tránsito con integridad verificada para alimentar el cálculo del MRP.
- **Garantías a nivel de datos:** Ejecución atómica de bloques transaccionales (`BEGIN TRANSACTION` / `COMMIT` / `ROLLBACK`), restricciones de unicidad (`UNIQUE`) sobre folios transaccionales para garantizar idempotencia, respeto a periodos contables cerrados y prevención de escrituras concurrentes conflictivas.

---

# Evidencias
- `175456_PrimeraEntregaProyectoERP.pdf` — Plan de trabajo, análisis funcional y criterios de validación documentados.
- `175456_DiagramaModelo.md` — Diagramas BPMN (*As-Is* / *To-Be*), casos de uso y flujos de atomicidad físico-contable.
- `175456_IntTrscns.json` — Estructura de eventos transaccionales, estados ACID y reglas de auditoría.
- **Imágenes de los trabajos realizados** — Capturas de pantalla de los diagramas, pruebas de simulación de fallos/rollbacks y avances documentados en el repositorio.
    <img width="1830" height="8192" alt="DiagramaModelo_175456-2026-12-02-235410" src="https://github.com/user-attachments/assets/6724cad9-f68b-4456-96ab-abc52f999ed7" />

---

# Resultado Obtenido
Aporta al Simulador ERP una arquitectura transaccional robusta y auditada que elimina la desincronización entre operaciones físicas de almacén, documentos de aprovisionamiento y registros contables, combinando controles estrictos de atomicidad (`COMMIT`/`ROLLBACK`) e idempotencia con validación preventiva asistida por Inteligencia Artificial.
En el caso específico de **Integridad de las Transacciones** dentro de la simulación del **MRP**, este trabajo garantiza que el cálculo de necesidades netas opere siempre sobre saldos reales y verificados (`Stock Físico + En Tránsito Validado - Reservas`). De este modo se erradica el "tránsito fantasma" y la duplicidad de disponibilidad tras caídas del sistema, evitando compras redundantes, paros de línea por desabasto ficticio y descuadres financieros al cierre de periodo.
Aporta al Simulador ERP una arquitectura transaccional robusta y auditada que elimina la desincronización entre operaciones físicas de almacén, documentos de aprovisionamiento y registros contables, combinando controles estrictos de atomicidad (`COMMIT`/`ROLLBACK`) e idempotencia con validación preventiva asistida por Inteligencia Artificial.

En el caso específico de **Integridad de las Transacciones** dentro de la simulación del **MRP**, este trabajo garantiza que el cálculo de necesidades netas opere siempre sobre saldos reales y verificados (`Stock Físico + En Tránsito Validado - Reservas`). De este modo se erradica el "tránsito fantasma" y la duplicidad de disponibilidad tras caídas del sistema, evitando compras redundantes, paros de línea por desabasto ficticio y descuadres financieros al cierre de periodo.
