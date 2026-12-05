# Casos de uso - Issue #230

## Actores
- **Planeador MRP:** ejecuta planeación y revisa propuestas.
- **Comprador / Gerente:** valida proveedores, aprueba por monto y gestiona OC.
- **Proveedor homologado:** confirma y entrega materiales.
- **Almacenista:** registra recepciones, inspección y Kardex.
- **Operador / Supervisor:** libera OP, ejecuta ruta y confirma producción/merma.
- **Auditor / Administrador ERP:** consulta trazabilidad y conciliaciones.
- **Agente IA:** propone alertas y recomendaciones sin autoridad transaccional.

## UC-01 Ejecutar cálculo MRP
**Actor principal:** Planeador MRP. **Precondiciones:** demanda, inventario, BOM y calendario disponibles. **Flujo:** solicita cálculo; motor adquiere candado; valida ciclos BOM; explota materiales; netea existencias, reservas y entradas confirmadas; calcula fechas hábiles; crea propuestas con idempotency key. **Alternos:** candado ocupado -> rechazar/encolar; BOM cíclica -> detener y mostrar ciclo. **Postcondición:** corrida registrada y propuestas identificables.

## UC-02 Revisar y aprobar propuesta de OC
**Actor principal:** Comprador. **Precondiciones:** propuesta con proveedor activo/homologado y cantidad MOQ/MPQ validada. **Flujo:** consulta propuesta; revisa necesidad/fecha; aprueba según monto; sistema crea OC y guarda horizonte fijo; comprador envía a proveedor. **Alterno:** proveedor inválido -> no emitir y solicitar alternativa. **Postcondición:** OC queda DRAFT, PENDING_APPROVAL o SENT según el flujo de autorización.

## UC-03 Registrar recepción de materiales
**Actor principal:** Almacenista. **Precondiciones:** OC enviada con cantidad pendiente positiva. **Flujo:** selecciona OC; registra cantidad y lote/almacén; ERP valida que no exceda pendiente; actualiza inventario y Kardex en transacción; registra primera recepción. **Alterno:** sobre-recepción -> rechazar o escalar por tolerancia autorizada. **Postcondición:** OC parcialmente o totalmente recibida, con rastro de auditoría.

## UC-04 Crear OP con snapshot
**Actor principal:** Planeador / Supervisor. **Precondiciones:** propuesta de fabricación aprobada. **Flujo:** crea OP; ERP copia BOM y ruta vigentes; asigna versiones y cantidades; mantiene snapshot inmutable. **Postcondición:** OP PLANNED con BOM/ruta congeladas.

## UC-05 Reservar materiales y ejecutar ruta
**Actor principal:** Operador / Supervisor. **Precondiciones:** OP liberada y materiales disponibles. **Flujo:** inicia transacción; bloquea filas de inventario; valida disponibilidad; reserva; ejecuta operaciones en secuencia. **Alternos:** stock insuficiente -> retener OP; predecesora pendiente -> bloquear operación. **Postcondición:** operaciones completadas sin reserva duplicada.

## UC-06 Aplicar Backflush y cerrar OP
**Actor principal:** Operador / Supervisor. **Precondiciones:** producción real reportada y ruta completa. **Flujo:** calcula consumo con snapshot; valida no negativo; registra consumo y entrada de terminado; inserta movimientos Kardex y audit_log; actualiza OP; COMMIT. **Alterno:** cualquier escritura falla -> ROLLBACK completo. **Postcondición:** OP cerrada y saldos conciliables.

## UC-07 Consultar trazabilidad y conciliación
**Actor principal:** Auditor / Administrador. **Flujo:** filtra por material, OC, OP, usuario o fecha; consulta eventos, audit_log y Kardex; compara saldo actual con saldo inicial + movimientos; exporta evidencia. **Postcondición:** reporte de diferencias y trazabilidad.

## UC-08 Obtener recomendación inteligente
**Actor principal:** Planeador / Comprador; secundario: Agente IA. **Flujo:** ERP entrega datos autorizados; agente analiza caída de demanda, proveedor bloqueado o competencia entre OP; devuelve recomendación con motivo, correlationId y caducidad; usuario acepta/rechaza; ERP valida nuevamente reglas y permisos antes de ejecutar. **Postcondición:** recomendación registrada y decisión humana trazable.
