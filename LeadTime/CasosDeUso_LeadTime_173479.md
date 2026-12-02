# Casos de Uso — Lead Time de Materiales y Productos Internos
**Matrícula:** 173479  

## Actores Involucrados
- **Planificador / Usuario MRP:** Registra necesidades brutas, ejecuta la corrida del MRP y revisa recomendaciones, fechas de liberación y alertas.
- **Comprador:** Gestiona tiempos de tránsito de proveedores y márgenes de tiempo de seguridad (*safety lead time*) en materiales con alta variabilidad.
- **Proveedor:** Cumple los plazos de entrega acordados para los artículos comprados.
- **Almacén y Calidad:** Ejecutan recepción, inspección de calidad y almacenamiento seguro, además de registrar entradas históricas.
- **Producción:** Define y ejecuta las etapas de la ruta de fabricación con tiempos de preparación (*setup*), procesamiento (*run time*) y espera (*waiting days*).
- **Sistema ERP / Agente Inteligente:** Calcula *lead times* según el tipo de artículo, aplica el calendario operativo (excluyendo fines de semana y festivos), bloquea programaciones en el pasado reasignándolas al día actual con etiqueta de urgencia/retraso y alerta automática, registra la bitácora de auditoría y contrasta tiempos teóricos contra reales.

---

## CU-01: Registro y Actualización de Lead Time en el Maestro de Artículos
- **Actor principal:** Comprador / Producción
- **Actores secundarios:** Sistema ERP / Agente Inteligente
- **Flujo principal:**
  1. El actor abre el maestro del artículo o su ruta de fabricación.
  2. Si es **artículo de compra**, registra tiempo de tránsito del proveedor, recepción, inspección de calidad, almacenamiento seguro y *safety lead time* (si aplica por alta variabilidad).
  3. Si es **producto interno**, registra o actualiza los tiempos de *setup*, *run time* y *waiting days* en las etapas de su ruta.
  4. El Sistema ERP valida que los valores sean enteros positivos, actualiza el dato maestro sin alterar transacciones históricas cerradas y guarda el cambio en la bitácora de auditoría (usuario, marca de tiempo, valor anterior y nuevo).

## CU-02: Cálculo de Fecha de Liberación con Calendario Operativo
- **Actor principal:** Planificador / Usuario MRP
- **Actores secundarios:** Sistema ERP / Agente Inteligente
- **Flujo principal:**
  1. El Planificador ingresa un pedido de venta o necesidad bruta con fecha requerida y ejecuta el MRP.
  2. El Sistema ERP identifica si el artículo es comprado o fabricado y calcula su *lead time* total.
  3. El sistema resta el *lead time* a la fecha de necesidad bruta aplicando el calendario operativo (excluyendo fines de semana y días festivos) para obtener la fecha recomendada de liberación y escalonar componentes en la BOM.

## CU-03: Control de Fechas Retroactivas y Alertas de Urgencia
- **Actor principal:** Sistema ERP / Agente Inteligente
- **Actores secundarios:** Planificador / Usuario MRP
- **Flujo principal:**
  1. Durante la corrida del MRP, el sistema detecta que la fecha calculada de liberación cae en el pasado (por escasez de tiempo o *lead time* acumulado mayor a los días disponibles).
  2. El sistema **nunca programa en el pasado**: asigna la orden al **día actual**.
  3. Etiqueta la orden con estatus de **urgencia / retraso proyectado**, emite una **alerta automática de excepción** (y de riesgo de quiebre si aplica) y registra el evento en la bitácora.

## CU-04: Validación Cruzada de Lead Time Teórico vs. Real
- **Actor principal:** Sistema ERP / Agente Inteligente
- **Actores secundarios:** Almacén y Calidad / Comprador / Producción
- **Flujo principal:**
  1. El Agente Inteligente consulta los *lead times* teóricos del maestro de artículos y los tiempos reales históricos derivados de las entradas de mercancía o producción.
  2. Compara ambos valores para detectar desviaciones o variabilidad relevante.
  3. Presenta los hallazgos y alertas al planificador y responsables para respaldar ajustes y métricas de desempeño.
