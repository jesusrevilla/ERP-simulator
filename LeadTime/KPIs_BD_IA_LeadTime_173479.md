# KPIs, Relación con Base de Datos e Inteligencia Artificial — Lead Time
**Matrícula:** 173479  


## Indicadores de Desempeño (KPIs)
- **Desviación de Lead Time (Teórico vs. Real):** Diferencia entre el *lead time* registrado en el maestro de artículos y el tiempo real histórico medido a partir de las entradas de mercancía o producción.
- **Porcentaje de Órdenes Urgentes / Retroactivas:** Proporción de recomendaciones del MRP cuya fecha de inicio calculada cae en el pasado y requieren reasignación al **día actual** con etiqueta de urgencia/retraso y alerta automática.
- **Cumplimiento de Fechas de Entrega (Nivel de Servicio):** Porcentaje de pedidos cuya explosión de materiales y escalonamiento de *lead times* en la Lista de Materiales (BOM) cumple con la fecha requerida sin quiebre de inventario.
- **Tiempo de Ciclo de Cálculo MRP:** Tiempo necesario para proyectar fechas de liberación descontando días no laborables, fines de semana y festivos según el calendario operativo.
- **Integridad y Trazabilidad de Datos Maestros:** Porcentaje de artículos con *lead times* almacenados como enteros positivos válidos y 100% de modificaciones registradas en la bitácora de auditoría.

## Relación con Base de Datos
- **Información necesaria para almacenar:**
  - Tipo de artículo (compra o producto interno/fabricación) y parámetros del maestro de artículos.
  - Componentes de *lead time* para compras (tránsito del proveedor, recepción, inspección de calidad, almacenamiento seguro y *safety lead time* ante alta variabilidad) y para fabricación (preparación/*setup*, procesamiento/*run time* y espera/*waiting days* por etapa de ruta).
  - Calendario operativo con días hábiles, fines de semana y días festivos/no laborables.
  - Necesidades brutas, estructura de BOM, entradas históricas de mercancía/producción y bitácora de auditoría (usuario que modificó, marca de tiempo, valor anterior y nuevo valor).
- **Restricciones y consultas requeridas:**
  - Restricciones lógicas `CHECK` para asegurar que los atributos de *lead time* se almacenen exclusivamente como números enteros positivos.
  - Consultas para detectar registros con valores inválidos o sin registro de auditoría, órdenes con fechas retroactivas o escasez de tiempo frente a los días disponibles, y desviaciones entre el *lead time* teórico del maestro y los tiempos reales históricos.

## Relación con Inteligencia Artificial
- **Detección de fechas retroactivas y reasignación urgente:** Identificar cuándo la fecha calculada cae en el pasado, evitar programar en el pasado reasignando al **día actual**, etiquetar la orden con estatus de urgencia o retraso proyectado y emitir la alerta automática de excepción.
- **Alertas de variabilidad, escasez y riesgo de quiebre:** Detectar materiales con alta variabilidad para considerar *safety lead time* y alertar cuando el *lead time* acumulado supera los días disponibles o pone en riesgo el inventario.
- **Validación cruzada teórico vs. real:** Contrastar periódicamente los *lead times* teóricos del maestro de artículos contra los tiempos reales históricos de entradas de mercancía/producción para señalar desviaciones y apoyar la priorización de órdenes.

## Ejemplo de Registro de Eventos en JSON (ISO 8601)
```json
[
  {
    "timestamp": "2026-12-01T09:00:00",
    "producto": "Computadora",
    "evento": "Registro de necesidad bruta",
    "comentario": "Se ingresa necesidad bruta para calcular el Lead Time según tipo de artículo."
  },
  {
    "timestamp": "2026-12-01T09:05:00",
    "producto": "Computadora",
    "evento": "Cálculo con calendario operativo",
    "comentario": "Se calcula el Lead Time y se excluyen fines de semana y días festivos del calendario operativo."
  },
  {
    "timestamp": "2026-12-01T09:06:00",
    "producto": "Computadora",
    "evento": "Alerta por fecha retroactiva",
    "comentario": "La fecha cae en el pasado; se reasigna al día actual, se etiqueta como urgencia/retraso proyectado y se emite alerta."
  }
]
