# Control de Cambios (ECO) en Hojas de Ruta - 184219

Parte de Bases de Datos del módulo de Rutas. La idea es que una hoja de ruta que ya está liberada no se pueda modificar directamente, sino que cada cambio pase por una solicitud de cambio de ingeniería (ECO) que alguien tiene que aprobar. Al implementar el ECO se crea la siguiente versión de la hoja y queda registro de qué cambió, quién lo pidió y desde cuándo aplica.

Todo se monta encima de `Rutas/Scheme.sql`; no le cambié ninguna tabla, solo agregué tablas nuevas y triggers.

## Por qué

En `Scheme.sql` las hojas tienen número y versión, pero:

- una hoja LIBERADA se puede editar con un UPDATE normal (la regla RN-13 no se valida en la base),
- no hay forma de saber por qué cambió una versión ni quién lo autorizó,
- cuando se libera una versión nueva, la anterior se queda vigente y pueden quedar dos versiones válidas para la misma fecha,
- no hay manera fácil de comparar dos versiones ni de saber qué órdenes abiertas se afectan.

## Modelo

```mermaid
erDiagram
    hoja_ruta ||--o{ hoja_ruta_operacion : contiene
    hoja_ruta ||--o{ orden_produccion : usa
    hoja_ruta ||--o{ eco_solicitud : "version base"
    hoja_ruta |o--o| eco_solicitud : "version generada"
    eco_solicitud ||--|{ eco_detalle : cambios
    etapa_ruta ||--o{ eco_detalle : etapa
    eco_solicitud |o--o{ eco_auditoria : registra
    usuario ||--o{ eco_solicitud : "solicita / aprueba"

    eco_solicitud {
        int eco_id PK
        varchar folio
        int hoja_ruta_id FK
        int hoja_ruta_nueva_id FK
        varchar origen
        varchar estatus
        date fecha_efectividad
        int solicitado_por FK
        int aprobado_por FK
    }
    eco_detalle {
        int eco_detalle_id PK
        int eco_id FK
        varchar accion
        int etapa_ruta_id FK
        int secuencia_destino
        numeric tiempo_ejecucion_min
    }
    eco_auditoria {
        bigint auditoria_id PK
        varchar tabla
        char operacion
        int eco_id FK
        jsonb cambios
    }
```

Estados del ECO:

```mermaid
stateDiagram-v2
    [*] --> ABIERTA
    ABIERTA --> EN_REVISION
    ABIERTA --> CANCELADA
    EN_REVISION --> APROBADA
    EN_REVISION --> RECHAZADA
    EN_REVISION --> ABIERTA
    APROBADA --> IMPLEMENTADA
    APROBADA --> CANCELADA
```

## Qué incluye

Tablas:
- `eco_solicitud`: la solicitud (versión base, motivo, origen, prioridad, fecha de efectividad, quién pide y quién aprueba). El origen puede ser manual o venir de un agente, por ejemplo el de tiempos o el de cuellos de botella.
- `eco_detalle`: qué se hace con cada etapa (AGREGAR, MODIFICAR o ELIMINAR).
- `eco_auditoria`: bitácora en JSONB de los cambios a `hoja_ruta` y `hoja_ruta_operacion`, guardando solo las columnas que cambiaron.

Triggers:
- No dejar modificar operaciones, materiales o recursos si la hoja no está en BORRADOR (RN-13).
- Validar el alta del ECO (que parta de la última versión liberada y que no haya otro ECO abierto para esa versión) y los cambios de estatus.
- Al liberar una versión, cerrar la vigencia de la anterior y no permitir vigencias encimadas.
- Registrar todo en la bitácora.

Además hay un CHECK para que quien solicita no pueda aprobar (RN-12).

Funciones:
- `fn_eco_implementar`: crea la versión nueva en BORRADOR, aplica los cambios, renumera la secuencia 1..n y copia materiales, recursos y asignaciones.
- `fn_eco_comparar_versiones`: diferencias entre dos versiones por etapa, con tiempo y costo.
- `fn_eco_ruta_vigente`: qué versión aplicaba en una fecha.
- `fn_eco_impacto_ordenes`: órdenes abiertas que usan la versión que se va a cambiar y qué hacer con ellas.

Vistas: ECO pendientes, linaje de versiones, dos vistas de revisión de datos (vigencias encimadas y cambios sin ECO) y una vista materializada con indicadores por mes.

Índices: uno parcial para los ECO en proceso, BRIN por fecha y GIN sobre el JSONB de la bitácora.

## Grafo en Neo4j

`sync_eco_neo4j.py` lee PostgreSQL y carga el grafo con `eco_rutas_grafo.cypher`:

```
(:ECO)-[:MODIFICA]->(:RutaVersion)
(:ECO)-[:GENERA]->(:RutaVersion)
(:RutaVersion)-[:DERIVA_DE]->(:RutaVersion)
(:ECO)-[:CAMBIA]->(:EtapaRuta)
(:RutaVersion)-[:INCLUYE]->(:EtapaRuta)
(:OrdenProduccion)-[:USA_VERSION]->(:RutaVersion)
```

Las consultas sacan el linaje de versiones, la versión vigente a una fecha, las diferencias entre versiones, las órdenes afectadas por un ECO y las etapas que más se cambian. Al final el script compara los conteos del grafo contra PostgreSQL.

## Cómo lo usan los agentes

```
Componente:
Control de cambios (ECO)

Consulta SQL:
SELECT * FROM fn_eco_impacto_ordenes(
    (SELECT eco_id FROM eco_solicitud WHERE folio = 'ECO-2026-001'));

Decisión Soportada:
Recrear con la versión nueva las órdenes planificadas que empiezan después
de la fecha de efectividad; las liberadas se quedan con su ruta (F3).
```

Los agentes de tiempos y de cuellos de botella pueden dejar sus propuestas como ECO en lugar de cambiar la hoja directamente, y el que crea órdenes puede usar `fn_eco_ruta_vigente` para tomar la versión correcta según la fecha. Las demás consultas están en `06_eco_consultas_agentes.sql`.

## Datos de prueba

Uso la misma ruta de la Gaming PC que la prueba funcional del equipo (3 etapas, 210 min):

- ECO-2026-001: lo levanta el agente de tiempos. Baja Etapa_2_Energia de 60 a 45 min y agrega una prueba de estrés de 30 min. Se aprueba, genera la versión 2 (225 min) y se libera.
- ECO-2026-002: lo levanta el agente de cuellos de botella para mover Etapa_3 a otra celda. Queda en revisión.
- ECO-2026-003: se rechaza.

## Cómo correrlo

```bash
psql -v ON_ERROR_STOP=1 -f Rutas/Scheme.sql
cd Rutas/184219-baseDatosRutas
psql -v ON_ERROR_STOP=1 -f 01_eco_schema.sql
psql -v ON_ERROR_STOP=1 -f 02_eco_funciones_triggers.sql
psql -v ON_ERROR_STOP=1 -f 03_eco_vistas.sql
psql -v ON_ERROR_STOP=1 -f 04_eco_datos_prueba.sql
psql -v ON_ERROR_STOP=1 -f 05_eco_pruebas.sql
psql -f 06_eco_consultas_agentes.sql
python sync_eco_neo4j.py   # necesita psycopg y neo4j
```

`05_eco_pruebas.sql` tiene 33 pruebas y corre dentro de una transacción con ROLLBACK, así que se puede repetir. El workflow `.github/workflows/rutas_eco_184219.yml` hace todo lo anterior con PostgreSQL 16 y Neo4j 5.26.

## Evidencias

En `evidencias/` está la salida de una corrida local: creación de objetos, las 33 pruebas, las consultas SQL y las consultas Cypher. La misma corrida en GitHub Actions: https://github.com/useabletrack/featured-184219/actions/runs/46827365612
