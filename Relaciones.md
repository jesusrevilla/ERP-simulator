6. Relación con las Otras Materias

Relación con Bases de Datos

El proceso de planificación MRP requiere almacenar y consultar información relacionada con los productos, inventarios, listas de materiales (BOM), proveedores, órdenes de compra y órdenes de producción.

La base de datos deberá garantizar que la información sea consistente incluso cuando diferentes usuarios ejecuten operaciones simultáneamente.

Proceso: Planificación de Compras y Producción (MRP)

Información necesaria:

Inventario físico y cantidades reservadas.

Requerimientos de materiales y stock de seguridad.

Lista de materiales (BOM) y sus versiones.

Tiempos de entrega de proveedores (Lead Time).

Días hábiles y calendario de días inhábiles.

Cantidades mínimas de pedido (MOQ).

Múltiplos de empaque (MPQ).

Órdenes de compra, recepciones y órdenes de producción.

Movimientos de inventario (Kardex).

Historial de modificaciones y registros de auditoría.

Tablas y estructuras requeridas:

productos: información de los materiales y productos.

inventario: existencias físicas y cantidades reservadas.

bom y bom_detalle: listas de materiales y componentes.

proveedores: información, estado y condiciones de compra.

orden_compra: encabezados y detalles de las órdenes de compra.

orden_produccion: información de las órdenes de producción.

op_bom_snapshot: copia de la BOM utilizada al crear una orden de producción.

kardex_movimientos: historial de entradas y salidas de inventario.

audit_log: registro de modificaciones realizadas por los usuarios.

mrp_execution_lock: control para evitar ejecuciones simultáneas del MRP.

Consultas requeridas:

Calcular los requerimientos netos de materiales considerando inventario disponible, materiales en camino y stock de seguridad.

Identificar productos que necesiten reabastecimiento y calcular las cantidades de compra considerando MOQ y MPQ.

Consultar proveedores homologados y sus respectivos tiempos de entrega.

Detectar posibles referencias circulares dentro de las listas de materiales (BOM).

Verificar que la suma de los movimientos del Kardex coincida con el saldo actual del inventario.

Consultar el historial de cambios realizados en las órdenes de compra y producción, identificando al usuario y la fecha de modificación.

Detectar órdenes de producción que intenten consumir materiales reservados o que puedan provocar inventarios negativos.

Reglas de integridad:

Utilizar transacciones ACID para garantizar la consistencia de las operaciones.

Implementar bloqueos a nivel de fila (Row-Level Locking) cuando varias órdenes utilicen el mismo inventario.

Evitar la eliminación física de documentos mediante Soft Delete.

Garantizar que el inventario físico nunca sea negativo.

Validar que las cantidades reservadas no superen las existencias físicas.

Mantener el historial de movimientos y auditoría.

Relación con Inteligencia Artificial

Los agentes inteligentes podrán apoyar la toma de decisiones dentro del módulo MRP mediante el análisis de inventarios, proveedores, órdenes de compra y órdenes de producción.

Proceso: Compras y Producción

Reglas de negocio y decisiones automatizables:

1. Disminución de la demanda

Condición: Si disminuye la demanda de un producto y existe una orden de compra enviada al proveedor dentro del horizonte fijo.

Acción de la IA: Generar una alerta para el comprador, calcular el posible excedente de materiales y recomendar alternativas sin cancelar automáticamente la orden de compra.

2. Proveedor suspendido o bloqueado

Condición: Si se detecta que un proveedor está bloqueado o suspendido.

Acción de la IA: Identificar proveedores alternativos homologados y recomendar aquel que tenga un menor tiempo de entrega.

3. Competencia por inventario entre órdenes de producción

Condición: Si dos órdenes de producción requieren simultáneamente un material con existencias limitadas.

Acción de la IA: Analizar las fechas compromiso de entrega, recomendar cuál orden debe tener prioridad y generar una propuesta de compra para cubrir el faltante.

Resultado esperado de la integración con IA:

Los agentes inteligentes permitirán generar alertas, recomendaciones y propuestas automáticas que ayuden a los responsables de compras y producción a tomar decisiones oportunas, manteniendo los controles y autorizaciones correspondientes.