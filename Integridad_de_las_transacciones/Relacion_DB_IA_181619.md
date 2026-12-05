# Integración: Bases de Datos e Inteligencia Artificial

---

##  Relación con Bases de Datos

### Proceso 1: Validación y Consumo de Materiales en Órdenes de Trabajo

* ** Información Necesaria:**
  * Inventario físico, stock comprometido y stock disponible.
  * Cantidad requerida según el BOM activo y unidades a producir.
  * Requisito de lote/serie y lote de origen.
  * Token único / ID de mensaje e identificador del estado de la Orden de Trabajo (OT).

* ** Consulta Requerida:**
  > Disponibilidad de inventario por artículo/lote y validación de token/bloqueo previo al descuento.

---

### Proceso 2: Cierre Atómico de Orden de Producción e Integridad de BOM

* ** Información Necesaria:**
  * Estado de la OT y órdenes activas ligadas a la versión del BOM.
  * Insumos consumidos y producto terminado a ingresar.
  * Costos asociados a la operación.
  * Historial inmutable de transacciones (`Audit Log`).

* ** Consulta Requerida:**
  > Verificación de órdenes activas asociadas al BOM y consulta sin permisos de edición/borrado del `Audit Log`.

---

### Proceso 3: Recuperación Ante Fallos del Servidor o Interrupciones

* ** Información Necesaria:**
  * Transacciones inconclusas o en estado pendiente al momento de la caída.
  * Pasos ejecutados frente a pasos pendientes en la secuencia transaccional.
  * Último estado consistente conocido de inventario, lotes y OT.

* ** Consulta Requerida:**
  > Localización de transacciones inconclusas al reiniciar el sistema para aplicar `Rollback` automático.

---

##  Relación con Inteligencia Artificial

###  Proceso 1: Control de Concurrencia y Riesgo de Bloqueo en Piso
SI        hay concurrencia alta sobre el mismo insumo/lote

Y         el stock disponible es bajo frente a órdenes activas

ENTONCES  Priorizar/ordenar la cola o alertar al supervisor y sugerir ajuste de lote o reserva.
### Proceso 2: Detección de Anomalías y Prevención de Doble Procesamiento / Stock Negativo

SI        una salida excede el stock disponible, omite el lote requerido o repite un token/patrón anómalo

Y         el comportamiento se sale del patrón normal de operación

ENTONCES  Bloquear la transacción, marcar para auditoría y alertar posible fallo de escáner/API o captura.

### Proceso 3: Recuperación Asistida ante Transacciones Inconclusas
SI        al reiniciar el sistema existen transacciones inconclusas

Y         hay cambios parciales en inventario, BOM, costos o estado de OT

ENTONCES  Clasificar el fallo, ejecutar Rollback seguro y generar reporte para auditoría/administración.
