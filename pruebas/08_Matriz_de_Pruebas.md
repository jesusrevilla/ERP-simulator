# Matriz de pruebas - Issue #230 / 181591

## Pruebas unitarias (9)

| ID | Prueba | Preparación / datos | Acción | Resultado esperado |
|---|---|---|---|---|
| UT-01 | Cálculo del requerimiento neto | Bruto=100; seguridad=5; físico=70; reservado=15; entradas confirmadas=10. | Ejecutar función de netting. | Neto=40; valores negativos se limitan a cero. |
| UT-02 | Detección de ciclos BOM | Grafo PC001 -> MAT-A -> MAT-B -> PC001. | Validar la jerarquía antes de explotar BOM. | La corrida se rechaza y devuelve el ciclo detectado. |
| UT-03 | Lead Time con días hábiles | Emisión viernes; Lead Time=3 días hábiles; lunes festivo. | Calcular fecha prometida con calendario configurado. | Fecha prometida jueves; no contar fin de semana ni festivo. |
| UT-04 | Redondeo MOQ/MPQ | Neto=13; MOQ=10; MPQ=6. | Calcular cantidad de compra. | Cantidad propuesta=18; múltiplo de MPQ y >= MOQ y neto. |
| UT-05 | Validación de proveedor | Proveedor con is_active=false o is_approved=false. | Intentar seleccionar proveedor para material. | Proveedor rechazado; no se crea OC; motivo registrado. |
| UT-06 | Horizonte fijo de OC | OC enviada; fecha dentro del horizonte; demanda nueva disminuye. | Recalcular MRP. | OC enviada permanece sin cancelación automática; se genera alerta al comprador. |
| UT-07 | Snapshot de BOM | OP creada con BOM v1; luego la BOM maestra cambia a v2. | Consultar materiales de la OP activa. | La OP conserva BOM v1 y no cambia retroactivamente. |
| UT-08 | Secuencia de ruta | Operación 20 pendiente; operación 10 no completada. | Intentar iniciar operación 20. | Acción bloqueada; el sistema identifica la predecesora pendiente. |
| UT-09 | Backflush sin inventario negativo | Consumo requerido=5; disponible=4. | Ejecutar consumo Backflush. | Operación no se confirma; sin stock negativo ni movimiento parcial; se genera incidencia. |

## Pruebas funcionales (5)

| ID | Prueba | Preparación | Ejecución | Resultado esperado |
|---|---|---|---|---|
| FT-01 | Concurrencia de ejecución MRP | Dos planeadores solicitan el mismo plan/planta simultáneamente. | La primera solicitud obtiene el candado; la segunda recibe rechazo/estado en espera. | Existe una sola corrida activa y no se duplican propuestas OC/OP. |
| FT-02 | Ciclo completo de propuesta de compra | Necesidad de material, proveedor homologado, MOQ/MPQ y calendario hábil configurados. | Ejecutar MRP, validar proveedor, calcular cantidad/fecha y emitir OC según autorización. | OC propuesta con cantidad múltiplo de MPQ, respetando MOQ y Lead Time hábil. |
| FT-03 | Recepción parcial e inmutabilidad de OC | OC por 100 unidades; se reciben 40; después se intenta editar proveedor/cantidad o recibir 70 adicionales. | Registrar primera recepción y luego intentar cambios críticos/sobre-recepción. | La recepción suma 40; la OC queda protegida; se rechazan cambios críticos y se impide recibir más que el saldo pendiente. |
| FT-04 | Competencia de OP por inventario | Dos OP simultáneas requieren 8 unidades cada una; inventario disponible=10. | Liberar ambas OP con Row-Level Locking. | No hay stock negativo ni doble reserva; una OP reserva y la otra se retiene/reprograma por faltante. |
| FT-05 | Cierre atómico de OP | OP con operaciones completadas y componentes disponibles; simular error en una escritura del cierre. | Ejecutar Backflush y cierre; repetir inyectando fallo antes del COMMIT. | En éxito se actualizan inventario, Kardex, OP y auditoría juntos; ante fallo se revierte todo con ROLLBACK. |

> Estas son especificaciones de prueba propuestas. No representan resultados ejecutados. Cada caso deberá automatizarse o ejecutarse en el entorno del proyecto y anexar evidencia.