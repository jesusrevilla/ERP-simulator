# Preferencias de Comunicación Comercial — Business Partners

**Matrícula:** 179798 · **Materia:** Bases de Datos · **Rama:** `feature/179798-business-partners`.

## Objetivo y alcance

Proporcionar al agente comercial una consulta de idioma y canal de comunicación por socio y asunto. Si el canal de primera prioridad no está disponible, se devuelve la siguiente opción configurada; si no hay ruta, se requiere revisión manual. No se crean contactos ni datos maestros completos, no se auditan estados, no se valida crédito, no se autorizan compras ni se envían mensajes. Las preferencias no sustituyen consentimiento, restricciones comerciales ni validaciones de otros módulos.

Se reutilizan únicamente los identificadores `card_code` del catálogo y proyector de eventos de Business Partners existente (`../CristianGodinez_BP_events.json` y `../CristianGodinez/business_partner_events_cristian.py`). El catálogo de prueba es simulado. Los códigos se cargan como referencias, no como un nuevo maestro de socios. El caso de un socio inactivo conserva su referencia sin autorizar contacto. La disponibilidad de canales es una entrada declarada por el agente, no una medición de red.

## Modelo entidad-relación

```mermaid
erDiagram
    SOCIOS_REF ||--o{ PREFERENCIAS : configura
    PREFERENCIAS ||--o{ CANALES : ordena
    SOCIOS_REF {
        text card_code PK
    }
    PREFERENCIAS {
        text card_code PK,FK
        text asunto PK
        text idioma
        timestamptz actualizado
    }
    CANALES {
        text card_code PK,FK
        text asunto PK,FK
        text canal PK
        integer prioridad
    }
```

## Objetos de PostgreSQL

Todos los objetos pertenecen al esquema `bpcom179798`. Las claves compuestas impiden preferencias duplicadas y canales repetidos; una restricción única impide dos canales con la misma prioridad. Las claves foráneas validan las referencias. El procedimiento `configurar_preferencia` sustituye la configuración de un asunto de manera atómica, con uno a tres canales distintos. El trigger `marcar_actualizacion` actualiza la fecha de configuración, sin crear bitácora histórica. El índice `bpcom179798_asunto_idx` facilita consultas por asunto; no se afirma una mejora de rendimiento sin medición. Las vistas `v_rutas` y `v_preferencias_incompletas` exponen rutas y configuraciones sin canal; `resolver` devuelve como máximo una ruta. Una configuración sin canal por escrituras directas queda identificada en la vista y nunca genera una ruta.

## Consultas para agentes

```sql
SELECT * FROM bpcom179798.resolver('BP-V-001','COMPRAS',ARRAY['PORTAL']);
SELECT * FROM bpcom179798.v_rutas WHERE asunto='COMPRAS' ORDER BY card_code, prioridad;
SELECT * FROM bpcom179798.v_preferencias_incompletas;
```

En el escenario simulado, el primer resultado es `es | PORTAL | 2`. El agente puede preparar un mensaje en español por el portal, sujeto a sus propias comprobaciones. Sin resultado debe solicitar revisión manual. No hay envío automático.

## Knowledge Graph y MongoDB

`consultas.cypher` proyecta referencias de socios, preferencias y canales con relaciones de prioridad en Neo4j. Los nodos y relaciones llevan etiquetas exclusivas y un identificador por ejecución. La consulta `resolver` reproduce la selección de SQL; las pruebas comparan ambas decisiones. MongoDB conserva el reporte simulado de comparación con un identificador único, sin almacenar datos personales ni constituir una fuente maestra.

## Pruebas y evidencia

La demostración configura tres preferencias y seis rutas para códigos del catálogo original. Los casos comprueban el canal principal, alternativa, asuntos e idiomas diferentes, ausencia de canal o configuración y socio desconocido. También verifican restricciones, atomicidad ante rechazo, actualización del trigger, carga repetible y equivalencia PostgreSQL–Neo4j; MongoDB verifica la conservación idempotente del reporte. GitHub Actions utiliza servidores temporales de las tres bases de datos, genera registros y el archivo `reporte.json`. Los resultados efectivos son los del workflow, no cifras supuestas. No se modifican las tablas ni archivos de otros integrantes.
