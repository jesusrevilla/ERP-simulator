# RutaGuard: agente de cumplimiento y planeación de despacho de rutas

**Autor:** Lara Gutiérrez Diego Alexis (182735) · **Plan de trabajo:** Issue #262 · **Tema:** Rutas (`Rutas/Rutas.md`)

Agente de IA para el módulo **Rutas** de ERP-simulator (*TechAssembly S.A.*). Vigila las órdenes de producción liberadas, razona sobre un **grafo de conocimiento en Neo4j** con un **sistema experto** basado en `Rutas.md` y **planifica** el despacho de inventario etapa por etapa. Su salida son alertas, recomendaciones, aprobaciones y escalamientos.

**Diferencia con el agente orquestador del módulo (`descripcion_agente_178920.md`):** aquel crea, valida, versiona y exporta hojas de ruta con un LLM. RutaGuard no crea rutas: vigila las órdenes ya liberadas y decide qué hacer con el despacho.

## 1. Problema que resuelve

En una orden de producción, el despacho de materiales debe seguir el orden de las etapas, salir del almacén correcto, caber en el horizonte de la orden y no exceder lo planificado. El análisis de `Scheme.sql` (`analisis_bd_rutas.md`) encontró brechas que la base de datos no cubre: secuencia no correlativa (C1), sobredespacho y cambio de almacén (E2). RutaGuard las detecta y propone la acción correspondiente.

## 2. Continuidad con el trabajo previo de esta carpeta

RutaGuard es la última pieza de lo que ya estaba en `Rutas/182735-IARutas/` y se apoya en esos archivos:

| Archivo previo | Qué aporta | Cómo lo usa RutaGuard |
|---|---|---|
| `investigacion_llm_rutas.md` | Elección del modelo y conversión de `Rutas.md` en reglas ejecutables | Mismo enfoque: cada regla indica el nodo del diagrama que implementa |
| `rutas_erp.py` + `test_rutas_erp.py` | Reglas de negocio de `Rutas.md` (C1 a F3) con 27 pruebas | RutaGuard usa los mismos nodos, la misma ruta del Gaming PC (3 etapas y los mismos materiales) y los mismos almacenes. `rutas_erp.py` **impide** que se registre una operación inválida al momento de capturarla; RutaGuard **vigila** las órdenes ya liberadas y decide qué hacer |
| `analisis_bd_rutas.md` | Brechas de `Scheme.sql`: C1 no correlativa, sobredespacho, E2 y E1c | Las reglas RG-01 (C1), RG-06 (sobredespacho), RG-04 (almacén de la etapa, E2) y RG-08 (cierre con auditoría de costos, E1c) cubren esas brechas desde el agente |

El flujo completo queda así: **reglas en el momento de la captura** (`rutas_erp.py`) → **vigilancia y planeación sobre el grafo** (RutaGuard) → **acción del responsable**.

## 3. Arquitectura

```mermaid
flowchart TD
    E["Escenario JSON / ERP"] --> G[("Grafo de conocimiento<br/>Neo4j o memoria")]
    G -->|"consultas Cypher"| H["Base de hechos"]
    H --> S["Sistema experto<br/>RG-01 a RG-08"]
    H --> P["Planificador<br/>orden topológico de etapas"]
    S --> A["Acciones: alerta, recomendación,<br/>aprobación y escalamiento"]
    P --> A
    A --> I["Informe Markdown y JSON"]
```

Ciclo del agente: **percibir** (consultar el grafo) → **razonar** (reglas) → **planear** (grafo de precedencia) → **actuar** (informe de acciones).

## 4. Grafo de conocimiento

```mermaid
graph LR
    O((Orden)) -->|TIENE_ETAPA| E((Etapa))
    E -->|PRECEDE_A| E2((Etapa))
    E -->|USA_ALMACEN| A((Almacen))
    O -->|INCLUYE| L((Linea))
    E -->|CONTIENE| L
    L -->|DE_MATERIAL| M((Material))
    A -->|ALMACENA| M
```

Todos los nodos llevan además la etiqueta `RutaGuard`, de modo que el agente solo limpia y consulta sus propios datos. Una línea sin relación `CONTIENE` es una línea huérfana (nodo F1 de `Rutas.md`).

## 5. Reglas del sistema experto

| Regla | Nodo de `Rutas.md` | Condición | Acción | Severidad | Responsable |
|---|---|---|---|---|---|
| RG-01 | C1 | La secuencia de etapas no es correlativa desde 1 | Escalamiento | Crítica | Ingeniero de procesos |
| RG-02 | C2 | Una etapa queda fuera del horizonte de la orden | Escalamiento | Alta | Planeador de producción |
| RG-03 | C3 | Hay despachos en una etapa y la anterior está incompleta | Alerta | Crítica | Jefe de producción |
| RG-04 | E1b | Falta material en el almacén de la etapa | Recomendación (transferir desde otro almacén) o escalamiento a Compras | Alta o crítica | Almacén o Compras |
| RG-05 | F1 | Línea que no pertenece a ninguna etapa | Alerta | Alta | Ingeniero de procesos |
| RG-06 | E1b | Se despachó más de lo planificado | Alerta | Crítica | Jefe de producción |
| RG-07 | B3 y C2 | Etapa atrasada respecto a la fecha de corte, u orden vencida con despachos pendientes | Alerta o escalamiento | Alta o crítica | Planeador o Jefe de producción |
| RG-08 | C3 y E1c | La orden no tiene hallazgos graves y la etapa siguiente está lista; o todas las etapas están despachadas | Aprobación (despacho o cierre con auditoría de costos) | Info | Planeador de producción |

Las reglas RG-01 a RG-07 solo producen hallazgos; RG-08 se evalúa al final y únicamente sobre órdenes sin hallazgos de severidad crítica o alta. RG-03 a RG-08 aplican solo a órdenes `LIBERADA`.

## 6. Planeación

El planificador resuelve el grafo de precedencia (`PRECEDE_A`) con un **orden topológico** (algoritmo de Kahn; rechaza ciclos). Para cada orden liberada devuelve las etapas en orden de despacho con su almacén, fechas, estado y materiales pendientes, además de la **holgura** en días entre el fin de la última etapa y el fin de la orden. Una holgura negativa indica que la orden ya no cabe en su horizonte. Un plan es **viable** si la orden no tiene hallazgos críticos.

## 7. Consultas Cypher

Todas están en `cypher_despacho.cypher`, una por bloque `// @nombre`:

| Bloque | Función |
|---|---|
| `carga_limpiar` | Elimina solo los nodos `RutaGuard` |
| `carga_ordenes`, `carga_etapas`, `carga_precedencias`, `carga_lineas`, `carga_existencias` | Construyen el grafo a partir del escenario |
| `consulta_ordenes`, `consulta_etapas`, `consulta_precedencias`, `consulta_lineas`, `consulta_existencias` | Extraen la base de hechos que consume el sistema experto |

Consultas de análisis para ejecutar a mano en Neo4j Browser:

```cypher
// Líneas huérfanas
MATCH (o:Orden:RutaGuard)-[:INCLUYE]->(l:Linea:RutaGuard)-[:DE_MATERIAL]->(m:Material:RutaGuard)
WHERE NOT (:Etapa:RutaGuard)-[:CONTIENE]->(l)
RETURN o.folio AS orden, l.id AS linea, m.codigo AS material
```

```cypher
// Sobredespacho
MATCH (o:Orden:RutaGuard)-[:INCLUYE]->(l:Linea:RutaGuard)-[:DE_MATERIAL]->(m:Material:RutaGuard)
WHERE l.despachada > l.planificada
RETURN o.folio AS orden, m.codigo AS material, l.planificada AS planificada, l.despachada AS despachada
```

```cypher
// Cadena de etapas de una orden
MATCH p = (:Etapa:RutaGuard {folio: 'OP-001', secuencia: 1})-[:PRECEDE_A*]->(:Etapa:RutaGuard)
RETURN p
```

## 8. Archivos

Archivos de RutaGuard:

| Archivo | Descripción |
|---|---|
| `agente_despacho.py` | Agente: hechos, grafo (memoria y Neo4j), sistema experto, planificador, informe y línea de comandos |
| `cypher_despacho.cypher` | Consultas Cypher de carga y consulta del grafo |
| `escenario_gaming_pc.json` | Escenario de prueba: seis órdenes de un Gaming PC, cada una con una situación distinta |
| `test_agente_despacho.py` | 33 pruebas del agente: 32 unitarias y una de integración con Neo4j que se ejecuta si existe `NEO4J_PASSWORD` |
| `requirements.txt` | Única dependencia externa: el driver de Neo4j (el resto es biblioteca estándar de Python) |
| `evidencias/` | Salidas de ejecución: resultado de las pruebas e informe del agente (Markdown y JSON) |
| `.github/workflows/agente_182735.yml` | Workflow de GitHub Actions con Neo4j como servicio |

Archivos previos de la carpeta (ver la sección 2): `rutas_erp.py`, `test_rutas_erp.py` (27 pruebas), `analisis_bd_rutas.md` e `investigacion_llm_rutas.md`.

En total la carpeta tiene **60 pruebas** (27 + 33). Sin Neo4j se ejecutan 59 y la de integración se omite; en GitHub Actions se ejecutan las 60.

## 9. Cómo ejecutarlo

Desde la carpeta `Rutas/182735-IARutas`:

```bash
python agente_despacho.py                                  # agente con el grafo en memoria
python -m unittest discover -s . -p "test_*.py" -v         # las 60 pruebas de la carpeta
```

Con Neo4j (por ejemplo, en un Codespace):

```bash
docker run -d --name neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/Password123 neo4j:5.26-community
pip install -r requirements.txt
export NEO4J_PASSWORD=Password123
python agente_despacho.py --backend neo4j --paridad
```

`--paridad` compara las filas que devuelven las consultas Cypher contra las del escenario y termina con error si difieren. Opciones adicionales: `--corte AAAA-MM-DD`, `--markdown archivo.md` y `--json archivo.json`. El navegador de Neo4j queda en el puerto 7474 (usuario `neo4j`); ahí se pueden ejecutar las consultas de análisis de la sección 7.

## 10. GitHub Actions

El workflow `agente_182735.yml` (basado en la guía de inicio rápido de GitHub Actions):

1. Levanta Neo4j 5.26 como servicio y espera a que responda.
2. Ejecuta las 60 pruebas de la carpeta, incluida la de integración con Neo4j.
3. Carga el escenario en el grafo, verifica la paridad y corre el agente sobre Neo4j.
4. Escribe el informe en el resumen de la ejecución (*Summary*) y publica el resultado de las pruebas y el informe como Artifact (`informe-rutaguard-182735`).

Se ejecuta con cada push o Pull Request que modifique esta carpeta o el workflow, y también a mano (*Run workflow*).

## 11. Evidencias

| Evidencia | Dónde |
|---|---|
| Resultado de las pruebas | `evidencias/resultado_pruebas.txt` |
| Informe del agente (Markdown y JSON) | `evidencias/informe_rutaguard.md`, `evidencias/informe_rutaguard.json` |
| Ejecución con Neo4j | Workflow `182735 - Agente RutaGuard (Neo4j)`: paso de paridad, *Summary* con el informe y Artifact `informe-rutaguard-182735` |
| Capturas de pantalla | Pull Request de la entrega final |

## 12. Resultado con el escenario de prueba (fecha de corte 2026-11-11)

| Orden | Situación | Regla | Acción |
|---|---|---|---|
| OP-001 | Orden sana: etapa 1 despachada | RG-08 | Aprobar el despacho de la etapa 2 |
| OP-002 | Faltan 1 de PowerSupply_750W en ALM-01 | RG-04 | Recomendar transferir 1 desde ALM-02 |
| OP-003 | Secuencia 1 y 3 | RG-01 | Escalar al ingeniero de procesos |
| OP-004 | Etapa 2 despachada con la etapa 1 incompleta y atrasada | RG-03 y RG-07 | Alertas |
| OP-005 | Sobredespacho de GraphicsCard_RTX y línea Cable_SATA sin etapa | RG-06 y RG-05 | Alertas |
| OP-006 | Orden vencida y etapa 3 fuera de horizonte (holgura de -4 días) | RG-07 y RG-02 | Escalamientos |

## 13. Limitaciones y trabajo futuro

- Los hechos provienen del escenario JSON; el siguiente paso es leerlos de PostgreSQL (`Scheme.sql`) y cargarlos al grafo.
- El agente recomienda y escala, pero no ejecuta cambios en el ERP.
- La política de transferencia entre almacenes es simple: usa el primer almacén con existencia suficiente.
