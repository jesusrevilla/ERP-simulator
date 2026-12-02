# Documentación Funcional — Lead Time de Materiales y Productos Internos
- **Matrícula:** 173479
- **Tema:** Lead Time de Materiales y Productos Internos (Módulo MRP)

---

## 1. Contexto y Problema de Negocio
En el módulo de Planificación de Requerimientos de Materiales (MRP), calcular fechas de liberación de órdenes sin distinguir cómo se compone el *lead time* entre materiales adquiridos y productos internos, sin excluir días no laborables del calendario operativo o permitiendo programar en el pasado genera planes irreales, quiebres de inventario, órdenes tardías y falta de trazabilidad cuando cambian los tiempos maestros[cite: 25].

## 2. Objetivo
Definir y documentar el funcionamiento esperado para el cálculo y proyección del *lead time* de artículos comprados y productos fabricados internamente dentro del MRP, asegurando fechas de liberación viables sobre un calendario operativo, alertas ante fechas retroactivas o faltantes y consistencia entre tiempos teóricos y reales[cite: 25].

## 3. Actores y Flujo del Proceso
- **Actores:** Planificador / Usuario MRP, Comprador, Proveedor, Almacén y Calidad, Producción y Sistema ERP / Agente Inteligente.
- **Flujo operativo:**
  1. Se registra el pedido de venta o necesidad bruta con fecha requerida.
  2. Se consulta el maestro de artículos para distinguir si es artículo de compra o producto interno (fabricación).
  3. Para compras, se suma el tiempo de tránsito del proveedor más recepción, inspección de calidad y almacenamiento seguro (además del *safety lead time* cuando existe alta variabilidad).
  4. Para productos internos, se calcula dinámicamente sumando los tiempos de preparación (*setup*), procesamiento (*run time*) y espera (*waiting days*) de las etapas de su ruta de producción.
  5. Se aplica el calendario operativo (excluyendo fines de semana y días festivos) y se resta el *lead time* a la fecha de necesidad bruta para obtener la fecha recomendada de liberación.
  6. Si la fecha calculada cae en el pasado, el sistema no programa en el pasado: reasigna la orden al **día actual**, la etiqueta como **urgencia o retraso proyectado**, emite una **alerta automática de excepción** y registra el evento en la bitácora de auditoría[cite: 25].

## 4. Requerimientos Funcionales y Reglas de Negocio
- **Requerimientos funcionales:** Registro/modificación diferenciada en el maestro de artículos (compra vs. fabricación); cálculo automático de fecha de liberación restando el *lead time* a la necesidad bruta; integración del calendario operativo sin fines de semana ni festivos; y generación de alertas automáticas ante fechas de inicio en el pasado[cite: 25].
- **Reglas de negocio:** Suma de componentes en compras y en rutas de producción; incorporación de *safety lead time* en artículos con alta variabilidad; y prohibición de programar en el pasado (reasignando al día actual con etiqueta de urgencia/retraso y alerta)[cite: 25].

## 5. Pruebas, Integridad de Datos, KPIs e IA
- **Pruebas unitarias y funcionales:** Validación de entradas (rechazo de valores negativos, nulos o alfabéticos), salto de fines de semana y días no laborables, actualización sin alterar historial cerrado, explosión multinivel en BOM y escenarios de escasez de tiempo / urgencia[cite: 25].
- **Integridad de datos y auditoría:** Restricciones `CHECK` para enteros positivos, bitácora de auditoría (usuario, marca de tiempo, valor anterior y nuevo valor) y validación cruzada periódica entre *lead times* teóricos y tiempos reales históricos[cite: 25].
- **KPIs e IA:** Seguimiento de desviación teórico vs. real, porcentaje de órdenes urgentes/retroactivas, cumplimiento de fechas de entrega, tiempo de ciclo del cálculo MRP e integridad/auditoría; apoyo de agentes inteligentes para reasignar fechas retroactivas al día actual con alerta, alertar escasez/variabilidad y contrastar tiempos teóricos contra reales[cite: 25].
