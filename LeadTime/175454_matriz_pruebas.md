# Matriz de pruebas funcionales

| ID | Escenario | Entrada | Resultado esperado | Evidencia |
|---|---|---|---|---|
| PF-01 | Disponibilidad completa | Todos los materiales disponibles en T0 | Se calendarizan todas las operaciones; se identifica ruta crítica | `test_parallel_operations_and_critical_path` |
| PF-02 | GPU recibida después | GPU001 disponible en T+5 h | Las operaciones independientes inician; GPU y ensamble final esperan | `test_material_available_later_does_not_block_independent_work` |
| PF-03 | Ciclo | A depende de B y B de A | Plan rechazado antes de calendarizar | `test_cycle_is_rejected` |
| PF-04 | Duración inválida | Duración 0 | Plan rechazado por regla RN-07 | `test_invalid_duration_is_rejected` |
| PF-05 | Material sin fecha | Operación requiere GPU sin `available_at` | Plan rechazado y se informa material faltante | `test_missing_material_is_rejected` |
| PF-06 | KPI | Operación única de 2 h | Lead Time=2 h, cumplimiento de dependencia=100% | `test_kpis` |

## Criterio de aceptación

Una ejecución se considera aprobada cuando no viola RN-01 a RN-09, produce fechas reproducibles y conserva la distinción entre datos comprobados y supuestos.

