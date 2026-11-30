# Informe RutaGuard

Fecha de corte: 2026-11-11

## Resumen

| Acción | Total |
|---|---|
| ALERTA | 4 |
| APROBACION | 1 |
| ESCALAMIENTO | 3 |
| RECOMENDACION | 1 |

| Severidad | Total |
|---|---|
| CRITICA | 4 |
| ALTA | 4 |
| INFO | 1 |

## Hallazgos y acciones

| Orden | Regla | Nodo | Severidad | Acción | Responsable | Detalle |
|---|---|---|---|---|---|---|
| OP-003 | RG-01 | C1 | CRITICA | ESCALAMIENTO | Ingeniero de procesos | La secuencia de etapas [1, 3] no es entera y correlativa desde 1; corregir la configuración de la ruta. |
| OP-004 | RG-03 | C3 | CRITICA | ALERTA | Jefe de producción | La etapa 2 tiene despachos, pero la etapa 1 anterior no está completa; bloquear el avance. |
| OP-005 | RG-06 | E1b | CRITICA | ALERTA | Jefe de producción | Sobredespacho de GraphicsCard_RTX: se despacharon 3 y se planificaron 2. |
| OP-006 | RG-07 | C2 | CRITICA | ESCALAMIENTO | Jefe de producción | La orden venció el 2026-11-10 y aún tiene despachos pendientes. |
| OP-002 | RG-04 | E1b | ALTA | RECOMENDACION | Almacén | Faltan 1 de PowerSupply_750W en ALM-01 para la etapa 2; transferir 1 desde ALM-02. |
| OP-004 | RG-07 | B3 | ALTA | ALERTA | Planeador de producción | La etapa 1 lleva 1 día(s) de atraso respecto a la fecha de corte 2026-11-11. |
| OP-005 | RG-05 | F1 | ALTA | ALERTA | Ingeniero de procesos | La línea de Cable_SATA no pertenece a ninguna etapa de la orden; asignarla a una etapa. |
| OP-006 | RG-02 | C2 | ALTA | ESCALAMIENTO | Planeador de producción | La etapa 3 (2026-11-13 a 2026-11-14) queda fuera del horizonte de la orden (2026-11-01 a 2026-11-10). |
| OP-001 | RG-08 | C3 | INFO | APROBACION | Planeador de producción | Aprobar el despacho de la etapa 2 desde ALM-01: 2 x PowerSupply_750W. |

## Plan de despacho

### OP-001 (viable, holgura 8 día(s))

| Etapa | Almacén | Fechas | Estado | Pendiente |
|---|---|---|---|---|
| 1 Etapa_1_Base | ALM-01 | 2026-11-10 a 2026-11-10 | COMPLETA | - |
| 2 Etapa_2_Energia | ALM-01 | 2026-11-11 a 2026-11-11 | PENDIENTE | 2 x PowerSupply_750W |
| 3 Etapa_3_Graficos | ALM-01 | 2026-11-12 a 2026-11-12 | PENDIENTE | 2 x GraphicsCard_RTX |

### OP-002 (viable, holgura 8 día(s))

| Etapa | Almacén | Fechas | Estado | Pendiente |
|---|---|---|---|---|
| 1 Etapa_1_Base | ALM-01 | 2026-11-10 a 2026-11-10 | COMPLETA | - |
| 2 Etapa_2_Energia | ALM-01 | 2026-11-11 a 2026-11-11 | PENDIENTE | 4 x PowerSupply_750W |
| 3 Etapa_3_Graficos | ALM-01 | 2026-11-12 a 2026-11-12 | PENDIENTE | 4 x GraphicsCard_RTX |

### OP-003 (no viable, holgura 8 día(s))

| Etapa | Almacén | Fechas | Estado | Pendiente |
|---|---|---|---|---|
| 1 Etapa_1_Base | ALM-01 | 2026-11-10 a 2026-11-10 | COMPLETA | - |
| 3 Etapa_3_Graficos | ALM-01 | 2026-11-12 a 2026-11-12 | PENDIENTE | 1 x GraphicsCard_RTX |

### OP-004 (no viable, holgura 8 día(s))

| Etapa | Almacén | Fechas | Estado | Pendiente |
|---|---|---|---|---|
| 1 Etapa_1_Base | ALM-01 | 2026-11-10 a 2026-11-10 | PENDIENTE | 1 x Motherboard_B650, 1 x CPU_Ryzen7, 1 x RAM_16GB_DDR5, 1 x SSD_1TB_NVMe |
| 2 Etapa_2_Energia | ALM-01 | 2026-11-11 a 2026-11-11 | COMPLETA | - |
| 3 Etapa_3_Graficos | ALM-01 | 2026-11-12 a 2026-11-12 | PENDIENTE | 1 x GraphicsCard_RTX |

### OP-005 (no viable, holgura 8 día(s))

| Etapa | Almacén | Fechas | Estado | Pendiente |
|---|---|---|---|---|
| 1 Etapa_1_Base | ALM-01 | 2026-11-10 a 2026-11-10 | COMPLETA | - |
| 2 Etapa_2_Energia | ALM-01 | 2026-11-11 a 2026-11-11 | COMPLETA | - |
| 3 Etapa_3_Graficos | ALM-01 | 2026-11-12 a 2026-11-12 | COMPLETA | - |

### OP-006 (no viable, holgura -4 día(s))

| Etapa | Almacén | Fechas | Estado | Pendiente |
|---|---|---|---|---|
| 1 Etapa_1_Base | ALM-01 | 2026-11-01 a 2026-11-01 | COMPLETA | - |
| 2 Etapa_2_Energia | ALM-01 | 2026-11-02 a 2026-11-02 | COMPLETA | - |
| 3 Etapa_3_Graficos | ALM-01 | 2026-11-13 a 2026-11-14 | PENDIENTE | 1 x GraphicsCard_RTX |
