# Catálogo de requisitos y reglas - Issue #230

## Requisitos funcionales RF-01 a RF-13

| ID | Requisito | Criterio de aceptación |
|---|---|---|
| RF-01 | El motor MRP debe obtener un candado único por planta/plan antes de iniciar. | Una corrida activa como máximo; la segunda solicitud no genera propuestas duplicadas. |
| RF-02 | El motor debe explotar la BOM multinivel y validar que no existan referencias circulares. | Si encuentra ciclo, detiene la planificación y muestra la ruta del ciclo. |
| RF-03 | El sistema debe consolidar demanda bruta por producto, material y fecha de necesidad. | La explosión respeta cantidades por unidad y cantidades de producción requeridas. |
| RF-04 | El sistema debe calcular requerimiento neto. | Aplica `max(0, bruto + seguridad - (físico - reservado + entradas confirmadas))` sin doble conteo. |
| RF-05 | El sistema debe calcular fechas considerando Lead Time en días hábiles. | Excluye fines de semana y festivos del calendario asignado. |
| RF-06 | El sistema debe redondear cantidades de compra a MOQ y MPQ. | La cantidad es >= neto, >= MOQ y múltiplo de MPQ. |
| RF-07 | Solo proveedores activos y homologados pueden seleccionarse. | Proveedor bloqueado/no aprobado no permite emitir OC. |
| RF-08 | El sistema debe proteger OC enviadas dentro del horizonte fijo. | Caídas de demanda generan alerta; no cancelación automática. |
| RF-09 | El sistema debe controlar recepciones parciales, sobre-recepción e inmutabilidad después de primera recepción. | Pendiente = pedido - recibido; cambios críticos bloqueados tras primera recepción. |
| RF-10 | Al crear una OP se congela snapshot de BOM y ruta. | Cambios futuros en maestros no alteran OP ya creadas. |
| RF-11 | La reserva/consumo de materiales debe usar bloqueo de filas y validar stock. | No hay doble reserva ni saldo físico negativo bajo concurrencia. |
| RF-12 | Las operaciones de la ruta se ejecutan secuencialmente. | No inicia una operación si su predecesora no está completada. |
| RF-13 | Backflush y cierre de OP son atómicos. | Inventario, Kardex, estado de OP y auditoría se confirman juntos o se revierten juntos. |

## Reglas de negocio de Órdenes de Compra

| ID | Regla | Detalle |
|---|---|---|
| RN-OC-01 | MOQ / MPQ | `cantidad_OC = ceil(max(requerimiento_neto, MOQ) / MPQ) * MPQ`. Si no existe MPQ, aplicar la unidad mínima configurada y documentar la política. |
| RN-OC-02 | Proveedor homologado | Bloquear proveedor inactivo, suspendido o no homologado para el material/planta. |
| RN-OC-03 | Lead Time hábil | Calcular fecha prometida con el calendario laboral asignado al proveedor/material; registrar calendario y fecha calculada. |
| RN-OC-04 | Inmutabilidad después de recepción | Al registrar la primera recepción, bloquear cambios retroactivos de proveedor, material y cantidad original. Las correcciones se realizan con documentos compensatorios auditados. |
| RN-OC-05 | Horizonte fijo | Una OC enviada dentro del horizonte fijo no se cancela/reduce automáticamente por una caída posterior de demanda; generar alerta y tareas para Compras. |

## Reglas de negocio de Órdenes de Producción

| ID | Regla | Detalle |
|---|---|---|
| RN-OP-01 | Snapshot BOM y ruta | Guardar versión y detalle de BOM/ruta al crear OP; el snapshot es la fuente de consumo y secuencia. |
| RN-OP-02 | Bloqueo de inventario | Bloquear fila(s) del inventario durante reserva/consumo; validar disponible antes de confirmar. Bloquear filas en orden estable para reducir deadlocks. |
| RN-OP-03 | BOM acíclica | Impedir liberar OP o calcular MRP cuando una BOM contenga una referencia circular. |
| RN-OP-04 | Backflush controlado | Consumir según producción real, coeficiente del snapshot y merma autorizada; nunca permitir disponible negativo. |
| RN-OP-05 | Secuencia de ruta | Una operación inicia únicamente cuando sus predecesoras requeridas están completadas. |
| RN-OP-06 | Cierre ACID | Actualizar estado OP, inventario, Kardex y audit_log en una única transacción; ante fallo, ROLLBACK. |
