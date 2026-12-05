# Definición de Requerimientos y Reglas de Negocio — Módulo Warehouses (TechAssembly S.A.)
* **Matrícula:** 179862
* **Enfoque Operativo:** Preparación de Kits de Ensamble (Kitting), Gestión de Devoluciones (RMA) y Auditoría por Conteo Cíclico.

---

## 1. Requerimientos Funcionales (RF)

* **RF-179862-01 (Generación de Órdenes de Kitting):** El sistema debe permitir agrupar y reservar simultáneamente los 6 componentes requeridos para ensamblar una **Gaming PC** (*CPU Ryzen 7, Motherboard B650, RAM 16GB DDR5, SSD 1TB NVMe, Power Supply 750W y Graphics Card RTX*) dentro de un contenedor virtual de surtido (*Kit ID*) antes de entregarlos a la línea de producción.
* **RF-179862-02 (Despacho por Oleadas / Wave Picking):** El módulo de almacenes debe consolidar múltiples órdenes de producción de *Gaming PC* en una sola lista de recolección optimizada por pasillo y zona de almacenamiento.
* **RF-179862-03 (Congelamiento por Conteo Cíclico):** El sistema debe permitir bloquear temporalmente ubicaciones específicas (*Bin Locations*) durante auditorías de inventario físico sin detener la operación del resto del almacén.
* **RF-179862-04 (Gestión de Devoluciones / RMA):** El almacén debe registrar el reingreso de componentes sobrantes desde la línea de ensamble o devoluciones de clientes, clasificándolos automáticamente según su estado físico (*Reintegrable a Stock*, *Reacondicionamiento* o *Scrap*).
* **RF-179862-05 (Trazabilidad FIFO por Fecha de Recepción):** El sistema debe sugerir automáticamente la extracción de los lotes más antiguos (*First-In, First-Out*) para evitar obsolescencia tecnológica en componentes electrónicos.

---

## 2. Reglas de Negocio (RN)

* **RN-179862-01 (Integridad Atómica del Kit - Todo o Nada):** No se permite liberar un *Kit de Ensamble* hacia producción si falta al menos 1 de los 6 componentes de la *Gaming PC*. Si un componente está incompleto, el sistema mantiene los demás en estado `Reservado` sin descontarlos del almacén hasta completar el set.
* **RN-179862-02 (Bloqueo Operativo por Conteo Cíclico Activo):** Cualquier ubicación (`bin_id`) con una orden de conteo cíclico en estado `EN_PROCESO` rechaza automáticamente movimientos de entrada, salida o *picking* hasta que el supervisor apruebe el cierre del conteo.
* **RN-179862-03 (Restricción de Reingreso RMA):** Ningún componente devuelto mediante flujo RMA puede sumarse al inventario disponible (`available_for_mrp`) sin pasar previamente por una validación de diagnóstico técnico registrada en el sistema.
* **RN-179862-04 (Cumplimiento Obligatorio FIFO):** En componentes electrónicos con fecha de ingreso registrada, el sistema bloquea la extracción de lotes recientes si existen lotes anteriores disponibles en la misma zona, salvo autorización expresa del Jefe de Almacén.
* **RN-179862-05 (Tolerancia Cero en Diferencias de Alto Valor):** Para componentes críticos (*Graphics Card RTX* y *CPU Ryzen 7*), cualquier discrepancia detectada durante el conteo cíclico genera un ajuste bloqueado que requiere firma de auditoría antes de actualizar el saldo en PostgreSQL.

---

## 3. Integridad de Datos y Validaciones del Esquema

* **Consistencia de Reservas:** La suma de componentes asignados a kits activos (`reserved_kit_qty`) nunca puede exceder el inventario físico confirmado (`physical_qty`) de la ubicación.
* **Integridad Referencial de Contenedores:** Todo movimiento de *Kitting* o *RMA* debe estar vinculado obligatoriamente a un `order_id` válido y a un `user_id` autenticado en el ERP.
* **Idempotencia en Cierre de Conteo:** Si el pipeline de validación o el operador envía dos veces el resultado de un mismo conteo cíclico, el sistema aplica el ajuste una sola vez utilizando un identificador único de transacción (`audit_tx_id`).
