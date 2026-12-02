# Reglas de Negocio y Pruebas — Lead Time de Materiales y Productos Internos
**Matrícula:** 173479  


## Requerimientos Funcionales Base
- **RF-01 (Maestro de artículos):** Permitir el registro, visualización y modificación del *lead time* diferenciando entre artículos de compra (materias primas) y artículos de fabricación (productos internos).
- **RF-02 (Fecha de liberación):** Calcular automáticamente la fecha recomendada de liberación restando el *lead time* a la fecha de necesidad bruta resultante del MRP.
- **RF-03 (Calendario operativo):** Integrar el calendario operativo para excluir días no laborables, fines de semana y días festivos al proyectar tiempos de entrega.
- **RF-04 (Alertas retroactivas):** Generar alertas automáticas de excepción cuando la explosión de materiales determine que la fecha de inicio cae en el pasado.

## Reglas de Negocio
- **RN-01 (Artículos comprados):** El *lead time* de materiales adquiridos se calcula sumando el tiempo de tránsito del proveedor más los tiempos internos de recepción, inspección de calidad y almacenamiento seguro.
- **RN-02 (Productos internos):** El *lead time* de productos fabricados se determina dinámicamente sumando los tiempos de preparación (*setup*), procesamiento (*run time*) y espera (*waiting days*) de todas las etapas de su ruta de producción.
- **RN-03 (No programar en el pasado):** El sistema MRP nunca programará fechas de liberación en el pasado; si el cálculo del *lead time* arroja una fecha retroactiva, la orden se programará para el **día actual** y se etiquetará con estatus de **urgencia o retraso proyectado** junto con la alerta automática.
- **RN-04 (Margen de seguridad):** Los materiales con alta variabilidad en la cadena de suministro deben incluir un margen de tiempo de seguridad (*safety lead time*) sumado al *lead time* base en los cálculos del MRP.

## Pruebas Unitarias
- **PU-01 (Validación de tipos y rangos):** Comprobar que los campos de captura de *lead time* a nivel base de datos y formulario rechacen valores negativos, nulos o caracteres alfabéticos.
- **PU-02 (Cálculo en calendario operativo):** Validar la función de calendario ingresando una fecha requerida fija y un *lead time* de 5 días, comprobando que el algoritmo salte correctamente fines de semana y días no laborables y devuelva el día hábil exacto.
- **PU-03 (Actualización sin afectar historial):** Verificar que la modificación del valor de *lead time* en un artículo actualice correctamente el dato maestro sin afectar las transacciones históricas ya cerradas.

## Pruebas Funcionales
- **PF-01 (Explosión multinivel en BOM):** Ingresar un pedido de venta para un producto final e iniciar la corrida del MRP, validando que el sistema genere el árbol completo de recomendaciones (órdenes de producción y de compra) escalonando las fechas de inicio según el *lead time* anidado de cada componente en la Lista de Materiales (BOM).
- **PF-02 (Escasez de tiempo y alertas):** Simular un escenario de escasez de tiempo operativo (donde el *lead time* acumulado supera los días disponibles para la fecha de entrega o la fecha calculada cae en el pasado), verificando que el MRP consolide faltantes, evite programar en el pasado reasignando al día actual con etiqueta de urgencia/retraso y emita la alerta correspondiente (incluyendo riesgo de quiebre de inventario si aplica).

## Integridad de los Datos y Auditoría
- **ID-01 (Restricciones CHECK):** Garantizar mediante restricciones lógicas `CHECK` en base de datos que los atributos de *lead time* se almacenen exclusivamente como números enteros positivos.
- **ID-02 (Bitácora de auditoría):** Registrar automáticamente qué usuario modificó un *lead time*, la marca de tiempo de la modificación, el valor anterior y el nuevo valor asignado.
- **ID-03 (Validación cruzada):** Comparar periódicamente los *lead times* teóricos del maestro de artículos contra los tiempos reales históricos calculados desde las entradas de mercancía o producción para mantener métricas consistentes con la operación.
