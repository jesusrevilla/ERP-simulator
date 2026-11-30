# Agente de Detección de Cuellos de Botella en Rutas de Producción (175329)

Módulo: **Rutas** del [ERP-simulator](https://github.com/jesusrevilla/ERP-simulator) (TechAssembly S.A.)
Autor: Juan Pablo Casanova De La Madrid — matrícula 175329

## 1. Problema

Las hojas de ruta definen **qué centro de trabajo** ejecuta cada etapa y **cuánto tarda**. Cuando se
liberan varias órdenes de producción en la misma semana, algunos centros reciben más minutos de los
que tienen disponibles. El ERP no lo avisa: la orden se libera, el centro se satura, la etapa se
retrasa y todas las etapas siguientes de la ruta se recorren. Ese centro es el **cuello de botella**
y limita cuántas unidades puede terminar la planta (Teoría de Restricciones).

Los otros trabajos del módulo resuelven otras partes: validación de reglas de `Rutas.md` (182735),
orquestación y estados de la hoja de ruta con JSON ISA-95 (178920), carga de rutas a MongoDB (183636)
y el BPMN / prueba funcional (172122, 178218). Este agente atiende la **capacidad**: detecta la
saturación por centro y propone cómo resolverla.

## 2. Objetivo

Para un periodo de planeación, el agente:

1. Modela rutas, operaciones, centros de trabajo y órdenes como un **grafo de conocimiento en Neo4j**.
2. Calcula con **Cypher** la carga contra la capacidad de cada centro, los centros alternos y la etapa
   limitante de cada ruta.
3. Con un **sistema experto** (reglas SI-ENTONCES) clasifica cada centro y, con un **planificador**,
   decide acciones: reasignar, reprogramar o escalar.
4. Aplica una regla de **aprobación** (automática o por rol) y **escribe sus decisiones en el grafo**.

## 3. Modelo del grafo

```mermaid
flowchart LR
    OD[OrdenProduccion] -- USA_RUTA --> HR[HojaRuta]
    HR -- PRODUCE --> M[Material]
    HR -- TIENE_OPERACION --> OP[Operacion]
    OP -- SIGUIENTE --> OP2[Operacion]
    OP -- SE_REALIZA_EN --> CT[CentroTrabajo]
    OP -- "ALTERNATIVA {factor_tiempo}" --> CT2[CentroTrabajo alterno]
    D[Decision] -- SOBRE --> CT
    D -- AFECTA --> OD
    D -- MUEVE_A --> CT2
    P[Periodo]
```

Los nodos llevan `origen: 'agente_rutas_175329'`, así el agente solo borra y recarga sus propios datos.
Los nombres de etapas, centros, capacidad (`capacidad_horas_dia`), costo por hora y estatus siguen
el esquema `Rutas/Scheme.sql` del equipo (`centro_trabajo`, `hoja_ruta_operacion`, `orden_produccion`).

## 4. Funcionamiento

```mermaid
flowchart TD
    A[escenario_rutas.json] --> B[03_cargar_grafo.cypher]
    B --> C[(Neo4j)]
    C --> D[04 asignaciones / 05 carga por centro / 06 alternativas / 07 etapa limitante]
    D --> V{¿Cypher = cálculo de referencia?}
    V -- No --> X[Falla el workflow]
    V -- Sí --> E[Diagnóstico R01 R02 R03 R08]
    E --> F[Motor de inferencia: agenda de R04 R05 R06]
    F --> G[R07 aprobación]
    G --> F
    F -- sin cuellos pendientes --> H[Diagnóstico final]
    H --> I[08_registrar_decisiones.cypher]
    I --> C
    H --> J[reporte_neo4j.md + resultado_neo4j.json]
```

### Reglas del sistema experto

| Regla | Tipo | SI | ENTONCES |
|---|---|---|---|
| R01 | Diagnóstico | utilización ≥ 100 % | Alerta crítica de cuello de botella |
| R02 | Diagnóstico | 85 % ≤ utilización < 100 % | Alerta de riesgo de saturación |
| R03 | Diagnóstico | centro inactivo con carga asignada | Alerta crítica |
| R08 | Diagnóstico | unidades pedidas de una ruta > unidades que permite su etapa limitante | Alerta alta (TOC) |
| R04 | Acción (saliencia 30) | cuello ∧ la operación tiene un centro alterno **activo** que queda ≤ 85 % al recibirla | Reasignar la operación al alterno (el tiempo se ajusta con `factor_tiempo`) |
| R05 | Acción (saliencia 20) | cuello ∧ orden con prioridad ≥ 2 y fecha de entrega después del periodo | Reprogramar la orden completa al siguiente periodo |
| R06 | Acción (saliencia 10) | cuello ∧ no aplica R04 ni R05 | Escalar al jefe de producción con horas extra y costo estimado |
| R07 | Gobierno | reasignación con aumento de costo ≤ $500 / reprogramación de prioridad 3 | Aprobada automática; si no, requiere aprobación de `JEFE_PRODUCCION` o `PLANEADOR_PRODUCCION` |

### Planeación (motor de inferencia)

Ciclo reconocer-actuar con encadenamiento hacia adelante:

1. Se arma la **agenda** con todas las activaciones de R04, R05 y R06.
2. **Resolución de conflictos:** primero el centro más saturado; para ese centro, la regla de mayor
   saliencia; después se prefiere la orden de menor prioridad y la carga más chica que cubra el excedente.
3. Se ejecuta la acción sobre el estado simulado, se aplica R07 y se repite hasta que no queden
   cuellos sin atender. La traza de cada ciclo queda en el reporte.

## 5. Escenario de prueba

`datos/escenario_rutas.json`: semana SEM-2026-50 (5 días hábiles), 5 centros de trabajo
(CT-GRA-02 inactivo), 2 rutas (RUTA-GAMING-PC con 90/60/60 min, igual que la del equipo, y
RUTA-WORKSTATION-PC) y 6 órdenes (OP-099 cerrada, no cuenta).

Resultado esperado (y verificado por las pruebas):

| Ciclo | Regla | Acción | Estado R07 |
|---|---|---|---|
| 1 | R05 | Reprogramar OP-104 (prioridad 3) por CT-GRA-01 al 143.3 % | Aprobada automática |
| 2 | R04 | Mover Etapa_1_Base de OP-102 de CT-ENS-01 (128.9 %) a CT-ENS-02 | Requiere aprobación (+$605) |
| 3 | R05 | Reprogramar OP-105 (prioridad 2) por CT-GRA-01 | Requiere aprobación del planeador |
| 4 | R06 | Escalar CT-GRA-01 (105.3 %): 1.58 h extra ≈ $522.50 | Escalada |

## 6. Estructura

```
Rutas/175329-IARutas/
├── agente_cuellos_botella.py   # CLI del agente (modo neo4j | memoria) y reporte
├── grafo.py                    # conexión a Neo4j y ejecución de los .cypher
├── calculo.py                  # cálculo de referencia en Python (valida Cypher)
├── reglas.py                   # base de hechos y reglas R01–R08
├── planificador.py             # motor de inferencia / planeación
├── cypher/                     # 01–09: restricciones, carga, consultas, decisiones, evidencia
├── datos/escenario_rutas.json
├── tests/                      # pytest: cálculo, reglas, planificador, integración Neo4j
├── evidencias/                 # reportes generados y capturas
└── docs/                       # texto del Issue y del Pull Request
.github/workflows/agente_rutas_175329.yml
```

## 7. Cómo ejecutarlo

### En GitHub Actions (Neo4j real)

El workflow **Agente Cuellos de Botella en Rutas (175329)** corre al hacer push a `feature/175329`,
en el Pull Request hacia `development` o a mano desde la pestaña *Actions* (*Run workflow*).
Levanta `neo4j:5.26-community`, corre las pruebas unitarias, ejecuta el agente, corre las pruebas de
integración, publica el reporte en el resumen del job y sube el artefacto
`evidencias-agente-rutas-175329`.

### Local con Neo4j (Docker)

```bash
docker run -d --name neo4j-rutas -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password neo4j:5.26-community
pip install neo4j pytest
export NEO4J_URI=bolt://localhost:7687 NEO4J_USER=neo4j NEO4J_PASSWORD=password   # PowerShell: $env:NEO4J_URI="bolt://localhost:7687"
python Rutas/175329-IARutas/agente_cuellos_botella.py --modo neo4j
AGENTE_RUTAS_NEO4J=1 python -m pytest Rutas/175329-IARutas/tests -v
```

Después abre <http://localhost:7474> y ejecuta las consultas de `cypher/09_consultas_evidencia.cypher`
para ver el grafo y las decisiones.

### Sin Neo4j

```bash
python Rutas/175329-IARutas/agente_cuellos_botella.py --modo memoria
python -m pytest Rutas/175329-IARutas/tests -v
```

## 8. Supuestos

- La capacidad del periodo es `capacidad_horas_dia × 60 × días hábiles − minutos de mantenimiento`;
  un centro inactivo tiene capacidad 0.
- Carga de una operación = `preparación + ejecución × cantidad`; en un alterno, la ejecución se
  multiplica por `factor_tiempo`.
- Cuentan las órdenes `LIBERADA` y `PLANIFICADA` cuyo rango de fechas toca el periodo.
- Reprogramar mueve la orden completa (todas sus etapas) al siguiente periodo.
- Las acciones se simulan y se registran como recomendaciones con su estado de aprobación; el agente no
  modifica las órdenes del ERP.
