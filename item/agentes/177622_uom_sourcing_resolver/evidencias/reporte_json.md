# Reporte de ejecucion - Agente 5: UoM & Sourcing Parameter Resolver

- **Run ID:** `RUN-20261201T161512Z`
- **Fuente de datos:** JSON (seed.json)
- **Metodo de conversion:** ASTAR
- **Autor:** Francisco Javier Cruz Juarez (177622)

## Resumen de acciones

| Tipo | Cantidad |
|---|---|
| ALERTA | 4 |
| APROBACION_AUTOMATICA | 3 |
| BLOQUEO | 2 |
| ESCALAMIENTO | 1 |
| RECOMENDACION | 3 |

## Equivalencias rechazadas por reglas de integridad

| De | A | Scope | Motivo |
|---|---|---|---|
| CAJA | KG | SSD-NVME-1TB | R2: equivalencia UnidadConteo->Masa sin autorizacion para SSD-NVME-1TB |

## Solicitudes de conversion

| ID | Articulo | Cantidad | Resultado | Ruta | Exacta | Estado / Motivo |
|---|---|---|---|---|---|---|
| REQ-01 | RAM-DDR5-16 | 3 TARIMA | 1500 PZA | TARIMA -> CAJA -> PZA | Si | OK |
| REQ-02 | PASTA-TERM | 500 G | 17.636981 OZ | G -> KG -> LB -> OZ | Si | OK |
| REQ-03 | CABLE-CU-14 | 2 BOBINA | 609.6 M | BOBINA -> FT -> M | Si | OK |
| REQ-04 | RAM-DDR5-16 | 2 PZA | — | — | — | BLOQUEADO: DIMENSION_INCOMPATIBLE: PZA (UnidadConteo) -> KG (Masa) sin equivalencia autorizada para RAM-DDR5-16 |
| REQ-05 | CPU-R7-7700 | 7 PZA | 0.7 CAJA | PZA -> CAJA | Si | OK — CANTIDAD_NO_ENTERA: 0.7 CAJA no es un numero entero de empaques |
| REQ-06 | SSD-NVME-1TB | 1 CAJA | — | — | — | BLOQUEADO: DIMENSION_INCOMPATIBLE: CAJA (UnidadConteo) -> KG (Masa) sin equivalencia autorizada para SSD-NVME-1TB (existe una equivalencia registrada pero fue rechazada por no estar autorizada) |
| REQ-07 | PASTA-TERM | 10 JERINGA | 0.04 KG | JERINGA -> G -> KG | Si | OK |

## Comparacion BFS vs A*

| ID | BFS ruta | BFS exacta | BFS resultado | A* ruta | A* exacta | A* resultado |
|---|---|---|---|---|---|---|
| REQ-01 | TARIMA -> CAJA -> PZA | True | 1500 | TARIMA -> CAJA -> PZA | True | 1500 |
| REQ-02 | G -> OZ | False | 17.637 | G -> KG -> LB -> OZ | True | 17.636981 |
| REQ-03 | BOBINA -> FT -> M | True | 609.6 | BOBINA -> FT -> M | True | 609.6 |
| REQ-04 | — | None | — | — | None | — |
| REQ-05 | PZA -> CAJA | True | 0.7 | PZA -> CAJA | True | 0.7 |
| REQ-06 | — | None | — | — | None | — |
| REQ-07 | JERINGA -> G -> KG | True | 0.04 | JERINGA -> G -> KG | True | 0.04 |

## Seleccion de proveedor (MRV + Greedy Best-First)

```
Paso 1 | dominios: GPU-RTX4060=0, SSD-NVME-1TB=1, CPU-R7-7700=2, MB-B650=2, RAM-DDR5-16=2, CABLE-CU-14=2, PASTA-TERM=2 -> MRV elige GPU-RTX4060
Paso 2 | dominios: SSD-NVME-1TB=1, CPU-R7-7700=2, MB-B650=2, RAM-DDR5-16=2, CABLE-CU-14=2, PASTA-TERM=2 -> MRV elige SSD-NVME-1TB
        Greedy: SSD-NVME-1TB -> V002 (h=9.33); V002:h=9.33
Paso 3 | dominios: CPU-R7-7700=2, MB-B650=2, RAM-DDR5-16=2, CABLE-CU-14=2, PASTA-TERM=2 -> MRV elige CPU-R7-7700
        Greedy: CPU-R7-7700 -> V001 (h=5.42); V001:h=5.42; V002:h=6.42
Paso 4 | dominios: MB-B650=2, RAM-DDR5-16=2, CABLE-CU-14=2, PASTA-TERM=2 -> MRV elige MB-B650
        Greedy: MB-B650 -> V002 (h=12.81); V004:h=54.05; V002:h=12.81
Paso 5 | dominios: PASTA-TERM=1, RAM-DDR5-16=2, CABLE-CU-14=2 -> MRV elige PASTA-TERM
        Greedy: PASTA-TERM -> V005 (h=16.28); V005:h=16.28
Paso 6 | dominios: RAM-DDR5-16=2, CABLE-CU-14=2 -> MRV elige RAM-DDR5-16
        Greedy: RAM-DDR5-16 -> V001 (h=5.36); V001:h=5.36; V004:h=40.45
Paso 7 | dominios: CABLE-CU-14=2 -> MRV elige CABLE-CU-14
        Greedy: CABLE-CU-14 -> V006 (h=5.19); V006:h=5.19; V001:h=8.00
```

| Paso | Articulo | Requerido | Dominio | Proveedor | Pedido | Recibe | Sobrecompra | h | Estado |
|---|---|---|---|---|---|---|---|---|---|
| 1 | GPU-RTX4060 | 27 PZA | 0 | — | — | — | — | — | ESCALADO |
| 2 | SSD-NVME-1TB | 75 PZA | 1 | V002 (pref.) | 2 CAJA | 100 | 33.33% | 9.333 | REQUIERE_REVISION |
| 3 | CPU-R7-7700 | 48 PZA | 2 | V001 (pref.) | 5 CAJA | 50 | 4.17% | 5.417 | APROBACION_AUTOMATICA |
| 4 | MB-B650 | 37 PZA | 2 | V002  | 8 CAJA | 40 | 8.11% | 12.811 | REQUIERE_REVISION |
| 5 | PASTA-TERM | 880 G | 1 | V005 (pref.) | 35 OZ | 992.2333 | 12.75% | 16.275 | APROBACION_AUTOMATICA |
| 6 | RAM-DDR5-16 | 110 PZA | 2 | V001 (pref.) | 5 CAJA | 125 | 13.64% | 5.364 | APROBACION_AUTOMATICA |
| 7 | CABLE-CU-14 | 750 M | 2 | V006 (pref.) | 3 BOBINA | 914.4 | 21.92% | 5.192 | REQUIERE_REVISION |

## Acciones del agente

| Tipo | Severidad | Mensaje |
|---|---|---|
| ALERTA | MEDIA | Equivalencia CAJA->KG (SSD-NVME-1TB) rechazada: R2: equivalencia UnidadConteo->Masa sin autorizacion para SSD-NVME-1TB |
| BLOQUEO | ALTA | REQ-04: DIMENSION_INCOMPATIBLE: PZA (UnidadConteo) -> KG (Masa) sin equivalencia autorizada para RAM-DDR5-16 |
| ALERTA | MEDIA | REQ-05: CANTIDAD_NO_ENTERA: 0.7 CAJA no es un numero entero de empaques |
| BLOQUEO | ALTA | REQ-06: DIMENSION_INCOMPATIBLE: CAJA (UnidadConteo) -> KG (Masa) sin equivalencia autorizada para SSD-NVME-1TB (existe una equivalencia registrada pero fue rechazada por no estar autorizada) |
| ALERTA | ALTA | Proveedor preferente V007 (Grupo Dice) esta Bloqueado para GPU-RTX4060; actualizar el maestro de compras |
| ESCALAMIENTO | ALTA | GPU-RTX4060: requiere 27 PZA y no hay proveedor valido (V007: C1: proveedor Bloqueado; V001: C2: lead time 21 d > maximo 12 d). Escalar a Compras/Gerencia. |
| RECOMENDACION | MEDIA | SSD-NVME-1TB: pedir 2 CAJA a V002 (CT Internacional), LT 6 d, entra 100 PZA (requerido 75; sobrecompra 33.3%), costo $145,000.00 MXN. Requiere revision: sobrecompra mayor al 20% |
| APROBACION_AUTOMATICA | INFO | CPU-R7-7700: pedir 5 CAJA a V001 (Ingram Micro Mexico), LT 5 d, entra 50 PZA (requerido 48; sobrecompra 4.2%), costo $260,000.00 MXN |
| ALERTA | ALTA | Proveedor preferente V003 (Exel del Norte) esta Bloqueado para MB-B650; actualizar el maestro de compras |
| RECOMENDACION | MEDIA | MB-B650: pedir 8 CAJA a V002 (CT Internacional), LT 9 d, entra 40 PZA (requerido 37; sobrecompra 8.1%), costo $142,400.00 MXN. Requiere revision: no es el proveedor preferente |
| APROBACION_AUTOMATICA | INFO | PASTA-TERM: pedir 35 OZ a V005 (ThermalTech USA), LT 15 d, entra 992.23 G (requerido 880; sobrecompra 12.8%), costo $6,300.00 MXN |
| APROBACION_AUTOMATICA | INFO | RAM-DDR5-16: pedir 5 CAJA a V001 (Ingram Micro Mexico), LT 4 d, entra 125 PZA (requerido 110; sobrecompra 13.6%), costo $118,750.00 MXN |
| RECOMENDACION | MEDIA | CABLE-CU-14: pedir 3 BOBINA a V006 (Cables y Conductores del Bajio), LT 3 d, entra 914.4 M (requerido 750; sobrecompra 21.9%), costo $15,600.00 MXN. Requiere revision: sobrecompra mayor al 20% |
