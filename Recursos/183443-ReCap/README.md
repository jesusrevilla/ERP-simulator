# ReCap: Agente de Disponibilidad y Capacidad de Recursos

Agente inteligente para el ERP simulador (tema asignado: **Recursos**). Matrícula **183443**, Issue **#313**.

## Problema y objetivo

En el ensamble de computadoras un recurso (máquina u operador) puede asignarse fuera de turno, en un día no laborable, en mantenimiento, inactivo o sin capacidad suficiente. También pueden registrarse datos inválidos: capacidad negativa, unidad de medida vacía o turnos traslapados.

ReCap valida los datos de cada recurso, calcula su disponibilidad real y aprueba o bloquea cada asignación. Cuando bloquea, recomienda un recurso sustituto o el siguiente horario libre; si no hay alternativa, escala al planeador. Todo cambio queda en una bitácora de auditoría.

## Arquitectura

| Componente  | Tecnología | Función |
|---|---|---|
| Datos maestros y asignaciones | PostgreSQL (esquema `recap`) | Recursos, capacidad, calendarios, turnos, días no laborables, mantenimientos y asignaciones |
| Relaciones | Neo4j y Cypher | Recurso, operación, ruta y orden (where-used) y recursos sustitutos |
| Bitácora | MongoDB (base `recap`) | Eventos, decisiones, notificaciones al planeador y auditoría |
| Reglas | Python (sistema experto) | Reglas R00 a R18 sin acceso a bases de datos, fáciles de probar |
| Planeación | Python | Búsqueda de sustituto y del siguiente horario factible |
| Automatización | GitHub Actions | Levanta las tres bases y corre pruebas y demo |

```mermaid
flowchart TD
    A[Evento Resource] --> B[Procesador]
    B --> C{Tipo de evento}
    C -->|Alta, capacidad, calendario| D[Validar datos R01 a R04]
    C -->|Estado o mantenimiento| E[Actualizar y analizar impacto R17]
    C -->|Disponibilidad| F[Evaluar R05 a R11]
    C -->|Where-used| G[Consultar Neo4j]
    F -->|Sin motivos| H[Aprobar R12]
    F -->|Con motivos| I[Bloquear y notificar R13]
    I --> J{Planificador}
    J -->|Sustituto R14| K[Recomendar sustituto]
    J -->|Horario R15| L[Recomendar horario]
    J -->|Sin opciones R16| M[Escalar al planeador]
    D --> N[Auditoría R18]
    E --> N
    H --> N
    I --> N
```

## Eventos

| Papel | Eventos |
|---|---|
| Entrada (datos maestros) | `Resource.Created`, `Resource.CapacityAssigned`, `Resource.CalendarLinked`, `Resource.StatusChanged`, `Resource.MaintenanceScheduled` |
| Consulta | `Resource.AvailabilityChecked`, `Resource.WhereUsedQueried` |
| Salida del agente | `Resource.ValidationFailed`, `Resource.ConflictDetected`, `Resource.AuditRecorded` |

## Reglas de negocio

| Id | Regla | Acción |
|---|---|---|
| R00 | Recurso o calendario inexistente, o evento mal formado (regla auxiliar) | Rechazar |
| R01 | Datos obligatorios incompletos: código, nombre, tipo o unidad de medida vacíos | Rechazar y emitir ValidationFailed |
| R02 | Capacidad negativa, unidades simultáneas menores a 1 o rendimiento no positivo | Rechazar y emitir ValidationFailed |
| R03 | Turnos del calendario traslapados | Rechazar y emitir ValidationFailed |
| R04 | Código de recurso duplicado | Rechazar y emitir ValidationFailed |
| R05 | Recurso inactivo | No disponible |
| R06 | Recurso en mantenimiento | No disponible |
| R07 | Horario dentro de un mantenimiento programado | No disponible |
| R08 | Día no laborable | No disponible |
| R09 | Horario fuera de los turnos del calendario | No disponible |
| R10 | Capacidad diaria o asignaciones simultáneas excedidas, o capacidad no definida | No disponible |
| R11 | Recurso sin calendario ligado | No disponible |
| R12 | Ninguna regla R05 a R11 se cumple | Aprobar la asignación |
| R13 | Se cumple alguna regla R05 a R11 | Bloquear, notificar y emitir ConflictDetected |
| R14 | Existe un sustituto activo, del mismo tipo y unidad, disponible en ese horario | Recomendar el de menor carga |
| R15 | No hay sustituto, pero el mismo recurso queda libre en los siguientes N días (por defecto 7) | Recomendar el siguiente horario |
| R16 | No hay sustituto ni horario dentro del horizonte | Escalar al planeador |
| R17 | Un recurso pasa a inactivo o en mantenimiento, o se programa un mantenimiento | Alertar sobre las órdenes afectadas |
| R18 | Cambio de datos maestros, estado, calendario, capacidad, mantenimiento o bloqueo | Registrar AuditRecorded |

Supuestos de diseño:
- Los turnos se interpretan en UTC, igual que los timestamps de los eventos.
- Una asignación debe caber completa en un turno de un solo día.
- La carga se mide en la unidad de medida del recurso (por ejemplo, horas).
- Capacidad efectiva diaria = capacidad diaria × rendimiento.

## Estructura

```
Recursos/183443-ReCap/
├── README.md
├── main.py                    Ejecución por subfase: esquema, grafo y eventos
├── eventos_ejemplo.json       20 eventos que cubren los escenarios T01 a T19
├── docker-compose.yml         PostgreSQL, MongoDB y Neo4j locales
├── check_conexiones.py        Verifica la conexión a las tres bases
├── requirements.txt
├── pytest.ini
├── sql/                       schema.sql y seed.sql
├── cypher/                    grafo.cypher y consultas.cypher
├── recap/                     Código del agente
│   ├── reglas.py              Motor de reglas R01 a R12
│   ├── planificador.py        R14, R15 y R16
│   ├── procesador.py          Procesa cada evento y registra el resultado
│   ├── repositorio.py         PostgreSQL
│   ├── grafo.py               Neo4j
│   ├── bitacora.py            MongoDB
│   ├── modelos.py
│   └── config.py
└── tests/                     Pruebas unitarias y de integración
.github/workflows/agente_recursos_183443.yml
```

## Ejecución

Requisitos: Docker Desktop, Python 3.12 o superior y Git.

```powershell
cd Recursos\183443-ReCap
docker compose up -d
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python check_conexiones.py
```

| Comando | Qué hace |
|---|---|
| `python main.py esquema` | Crea el esquema y los datos semilla en PostgreSQL |
| `python main.py grafo` | Carga el grafo en Neo4j y muestra sustitutos y where-used |
| `python main.py eventos` | Procesa los 20 eventos con las tres bases y resume el resultado |
| `python -m pytest tests -v --ignore=tests/test_recap_integracion.py` | 43 pruebas unitarias, sin bases de datos |
| `python -m pytest tests/test_recap_integracion.py -v` | 4 pruebas de integración con las tres bases reales |

Cada comando de `main.py` reinicia los datos de ReCap: el esquema `recap`, los nodos de ReCap en Neo4j y la base `recap` de MongoDB.

## Resultados esperados de `python main.py eventos`

- 4 eventos rechazados por validación (R01, R04, R02 y R03) y 1 asignación aprobada (R12).
- 9 bloqueos: 4 con recomendación (2 de sustituto y 2 de horario) y 5 escalados al planeador.
- 2 alertas de impacto (R17) y 1 consulta where-used.
- MongoDB: 48 eventos, 17 decisiones, 20 notificaciones y 15 registros de auditoría.

## Pruebas

- Unitarias: una o más pruebas por cada regla de R00 a R18 y por el planificador.
- Integración: repite los 20 eventos con las bases reales y comprueba que el resultado coincida con el de las bases simuladas, además de los conteos finales de PostgreSQL, MongoDB y Neo4j.
- GitHub Actions (`agente_recursos_183443.yml`): levanta las tres bases como servicios y corre las pruebas unitarias, las de integración y la demo completa en cada push a `feature/183443`.
