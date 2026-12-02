# Documentación Funcional — Módulo MRP (Gestión de Demanda, Forecast Consumption y Control OC-OP)

- **Alumno:** Luis David Vidales Ramírez
- **Matrícula:** 183060
- **Rama:** `feature/183060`
- **Empresa / Contexto:** TechAssembly S.A. (`Tech Assembly`)

## 1. Descripción General del Proceso
El módulo cubre el ciclo operativo extremo a extremo desde la carga del pronóstico de ventas (`Forecast`) y pedidos reales de clientes (`pedidos_venta`), ejecutando la regla de consumo de pronóstico para calcular la Demanda Bruta y Neta, hasta la generación de Órdenes de Compra (`OC`), recepción física en almacén, validación estricta para autorización de pagos, reserva de materiales para Órdenes de Producción (`OP`), manufactura en máquina (`Linea-1 / Maquina-A1`) e ingreso de Producto Terminado (`Estacion-PT`).

## 2. Entidades y Datos Requeridos (Alineado a Esquemas BD)
* **Proveedor (`proveedores` / `:Proveedor`):** `id` (`PROV-001`), `nombre`, `activo` (booleano).
* **Materia Prima (`materiales` / `:Material`):** `id` (`MP-50`, `MP-51`), `descripcion`, `stock_fisico`, `stock_reservado`, `stock_transito`, `punto_reorden`, `unidad_medida` (`PZA`, `KG`, `LT`, `MT`, `CAJA`).
* **Producto Terminado (`productos_terminados` / `:ProductoTerminado`):** `id` (`PT-100`), `descripcion`, `stock_fisico`, `bom_vigente`, `bom` / relación `:REQUIERE` (`material_id`, `cantidad_requerida`).
* **Orden de Compra (`ordenes_compra` / `:OrdenCompra`):** `id` (`OC-001`), `proveedor_id`, `fecha_creacion`, `estado` (`Pendiente`, `Parcialmente Recibida`, `Recibida`, `Pagada`, `Cancelada`), `items` (`material_id`, `cantidad`, `cantidad_recibida`, `precio_unitario`).
* **Orden de Producción (`ordenes_produccion` / `:OrdenProduccion`):** `id` (`OP-100`), `producto_id`, `cantidad_a_fabricar`, `estado` (`Planeada`, `En Proceso`, `Completada`, `Cancelada`), `items_consumidos` (`material_id`, `cantidad_requerida`, `cantidad_consumida`).
* **Demanda (`forecast` y `pedidos_venta`):** `id`, `producto_id`, `periodo` (`YYYY-MM`), `cantidad`.

## 3. Contrato de Integración con Bases de Datos e Inteligencia Artificial
* **Bases de Datos (`esquemas_bd/esquema_mongodb.js` y `esquema_neo4j.cypher`):**
  * Restricciones de dominio (`stock_fisico >= 0`, `precio_unitario >= 0`, `cantidad > 0`).
  * Consultas requeridas: Cálculo de demanda neta consumiendo forecast, detección de materiales bajo `punto_reorden`, auditoría de integridad de reservas y filtrado de OC elegibles para pago (`estado = 'Recibida'`).
* **Inteligencia Artificial (`eventos_isa95/eventos183060.json`):**
  * **Agente de Demanda:** Monitorea `FORECAST` y pedidos reales; recalcula Demanda Bruta y sugiere ajustes de OC/OP si los pedidos superan el pronóstico.
  * **Agente Auditor RBAC y Pagos:** Bloquea cualquier intento de cambiar una OC a `Pagada` sin recepción previa (`PO_RECEIVED`) o ejecutado fuera del rol `Finanzas`.
  * **Agente Supervisor ISA-95:** Analiza tiempos entre `FORECAST -> PO_CREATED -> PO_RECEIVED -> WO_CREATED -> MACHINE_PRODUCTION -> WO_COMPLETED` para alertar cuellos de botella.
