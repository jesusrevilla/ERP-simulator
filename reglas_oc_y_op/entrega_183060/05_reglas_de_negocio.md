# Catálogo de Reglas de Negocio e Integridad de Datos

## 1. Reglas Operativas del Proceso MRP
* **RN-01 (Consumo de Pronóstico):** Los pedidos reales (`pedidos_venta`) ingresados en un periodo (`YYYY-MM`) consumen el `forecast` de ese mismo periodo. La Demanda Bruta se calcula como `max(Forecast, Pedidos Reales)`, nunca sumándolos.
* **RN-02 (Cálculo de Demanda Neta y Punto de Reorden):** El inventario disponible es `stock_fisico - stock_reservado + stock_transito`. Si `Demanda Neta > 0`, se sugiere una `OP`; si el disponible de materia prima cae por debajo de `punto_reorden`, se sugiere una `OC`.
* **RN-03 (Restricción de Inventario No Negativo):** Ninguna operación puede dejar `stock_fisico < 0`, `stock_reservado < 0` ni `stock_reservado > stock_fisico`.
* **RN-04 (Validación Estricta de Pago):** El sistema bloquea cualquier intento de cambiar una `OC` a estado `Pagada` si su estado actual es distinto a `Recibida` o si `cantidad_recibida < cantidad`.
* **RN-05 (Reserva Obligatoria de Materiales):** Una `OP` solo avanza de `Planeada` a `En Proceso` si existe `stock_fisico` no comprometido suficiente para cubrir el 100% de su lista de materiales (`BOM`).

## 2. Reglas de Integridad Transaccional y Seguridad
* **RN-06 (Atomicidad y Rollback):** La confirmación de recepción de una `OC` (`PO_RECEIVED`) y el cierre de una `OP` (`WO_COMPLETED`) deben ejecutarse como transacciones atómicas. Ante cualquier fallo intermedio se ejecuta `ROLLBACK` total.
* **RN-07 (Referencias Obligatorias):** Toda `OC` requiere un `proveedor_id` existente con `activo = true`. Toda `OP` requiere un `producto_id` con `bom_vigente = true`.
* **RN-08 (Restricciones de Dominio):** Los campos `cantidad`, `precio_unitario`, `stock_fisico`, `stock_reservado` y `punto_reorden` aceptan únicamente valores numéricos mayores o iguales a cero (`>= 0`).
* **RN-09 (Inmutabilidad de Documentos Cerrados):** Una `OC` en estado `Pagada` y una `OP` en estado `Completada` son de solo lectura; sus líneas de detalle no pueden modificarse ni eliminarse.
* **RN-10 (Segregación de Funciones - RBAC):**
  * **Comprador:** Solo gestiona `OC` en estado `Pendiente`.
  * **Planeador:** Solo gestiona `OP`; sin permisos de escritura sobre `BOM`.
  * **Almacenista:** Único con permisos para ejecutar `PO_RECEIVED` y `WO_COMPLETED`.
  * **Finanzas:** Acceso de solo lectura a inventario y autorización exclusiva de `Pagada`.
