# Agentes de Prospectos y Recomendación — Business Partners

**Asignaturas:** Inteligencia Artificial + CNO VI Sistemas ERP (proyecto conjunto)
**Alumno:** Ximena Ortiz — matrícula 179997
**Profesor:** Mtro. Jesús Alberto Revilla Silva
**Empresa del caso:** TechAssembly S.A.
**Módulo ERP atendido:** Business Partners (prospectos, clientes y proveedores)
**Actividad:** Agentes inteligentes, modelado en grafo con Neo4j y workflow de GitHub Actions
**Fecha:** 17 de noviembre de 2026

---

## 1. Contexto y objetivo

El grupo de ERP construye el módulo **Business Partners** del ERP-Simulator (altas de socios, contactos, direcciones, crédito, bloqueos y conversión de prospectos a clientes). Al grupo de Inteligencia Artificial le corresponde proponer y programar **agentes** que automaticen decisiones sobre esos datos.

Esta aportación cubre dos responsabilidades:

1. **Prospectos (leads, tipo `L`):** calificar qué tan prometedor es cada prospecto, detectar duplicados y decidir cuándo conviene convertirlo a cliente.
2. **Recomendación:** sugerir qué productos ofrecer a un prospecto, con qué proveedor surtirlos y qué límite de crédito inicial asignarle, usando un **grafo** en Neo4j.

Se respetan las convenciones del catálogo de eventos de Business Partners del equipo ERP: `card_code`, tipos `C`/`V`/`L`, importes enteros en centavos de MXN y datos simulados (`SIMULADO-*`, `@example.test`). No se modifica el trabajo de otros integrantes; los nodos usan el prefijo `Rec` para no chocar con otras etiquetas del grafo.

## 2. Alcance funcional

| ID | Requerimiento | Evidencia de implementación |
|---|---|---|
| PR-RF01 | Calificar cada prospecto de 0 a 100 | Agente A1, función `a1_score_lead` |
| PR-RF02 | Clasificar prospectos en HOT / WARM / COLD | Campo `lead_level` guardado en Neo4j |
| PR-RF03 | Detectar prospectos duplicados de otro socio | Agente A2, `a2_find_duplicates` |
| PR-RF04 | Sugerir la conversión L → C solo si el prospecto está completo | Agente A3, `a3_conversion_advice` |
| PR-RF05 | Encontrar clientes activos parecidos al prospecto | Agente A4, consulta `Q_SIMILAR` |
| PR-RF06 | Recomendar los K productos más relevantes | Agente A5, consulta `Q_RECOMMEND` |
| PR-RF07 | Elegir un proveedor válido para cada producto recomendado | Agente A6, `a6_best_supplier` |
| PR-RF08 | Sugerir límite de crédito inicial | Agente A7, `a7_suggest_credit` |
| PR-RF09 | Guardar el resultado en el grafo de forma idempotente | `MERGE`, relación `REC_RECOMMENDED` |
| PR-RF10 | Ejecutarse automáticamente en GitHub Actions | `.github/workflows/179997_neo4j.yml` |

## 3. Reglas de negocio

- **PR-RN01 — Calificación:** la puntuación suma: industria con clientes activos (25), persona de contacto (15), dirección (10), tamaño de la empresa (5/10/20), interacciones (5 c/u, máximo 20) e interés en categorías del catálogo (10).
- **PR-RN02 — Niveles:** HOT ≥ 70, WARM 40–69, COLD < 40.
- **PR-RN03 — Duplicados:** un prospecto con el mismo identificador fiscal o correo que otro socio se marca como duplicado; no se convierte ni recibe recomendaciones (se debe fusionar).
- **PR-RN04 — Conversión:** solo se sugiere convertir L → C si la calificación es ≥ 70, tiene contacto y dirección, y no es duplicado. Se alinea con BP-RN05 (se conservan contactos y direcciones).
- **PR-RN05 — Vecinos válidos:** solo clientes **activos** sirven de referencia; un cliente inactivo conserva su historial pero no influye (BP-RN10).
- **PR-RN06 — Proveedor válido:** un proveedor bloqueado para compras no puede ser recomendado (BP-RN06). Entre los válidos se prefiere el menor tiempo de entrega y después el menor precio.
- **PR-RN07 — Explicabilidad:** cada recomendación indica qué clientes la originaron (`via`).
- **PR-RN08 — Idempotencia:** volver a cargar los datos no crea nodos ni relaciones duplicados.

Estas reglas son del prototipo académico; no representan políticas reales de SAP Business One.

## 4. Lista de agentes

| # | Agente | Tipo | Algoritmo | Atiende |
|---|---|---|---|---|
| A1 | Calificador de prospectos | Prospectos | Sistema basado en reglas con pesos (lead scoring) | PR-RF01, PR-RF02, PR-RN01, PR-RN02 |
| A2 | Detector de duplicados | Prospectos | Comparación de llaves (tax_id, correo) | PR-RF03, PR-RN03 |
| A3 | Asesor de conversión | Prospectos | Reglas encadenadas (forward chaining) | PR-RF04, PR-RN04 |
| A4 | Buscador de clientes similares | Recomendación | Similitud de Jaccard sobre el grafo + k vecinos más cercanos | PR-RF05, PR-RN05 |
| A5 | Recomendador de productos | Recomendación | Filtrado colaborativo basado en vecinos | PR-RF06, PR-RN07 |
| A6 | Selector de proveedor | Recomendación | Búsqueda del mínimo con restricciones (activo, no bloqueado) | PR-RF07, PR-RN06 |
| A7 | Sugeridor de crédito inicial | Recomendación | Promedio ponderado por similitud | PR-RF08 |

### A1 — Calificador de prospectos

```
funcion calificar(lead):
    puntos ← 0
    si lead.industria ∈ industrias de clientes activos: puntos += 25
    si lead.tiene_contacto: puntos += 15
    si lead.tiene_direccion: puntos += 10
    puntos += 20 si empleados ≥ 50, 10 si ≥ 10, si no 5
    puntos += min(interacciones × 5, 20)
    si lead.intereses ∩ categorías del catálogo ≠ ∅: puntos += 10
    nivel ← HOT si puntos ≥ 70, WARM si ≥ 40, si no COLD
    retornar puntos, nivel
```

### A2 y A3 — Duplicados y conversión

```
funcion asesorarConversion(lead):
    dup ← socio con mismo tax_id o correo
    si dup ≠ nulo: retornar NO("Duplicado: fusionar")
    si calificar(lead) < 70: retornar NO("Seguir nutriendo")
    si no lead.tiene_contacto: retornar NO("Falta contacto")
    si no lead.tiene_direccion: retornar NO("Falta dirección")
    retornar SÍ("Listo para LEAD_CONVERTED")
```

### A4 — Clientes similares (Jaccard)

Cada socio se conecta a nodos `RecFeature` (industria, ciudad y categorías de producto). Dos socios se parecen más cuanto más rasgos comparten:

$$J(A,B) = \frac{|A \cap B|}{|A \cup B|}$$

```
funcion similares(lead, k):
    para cada cliente c activo:
        sim ← |rasgos(lead) ∩ rasgos(c)| / |rasgos(lead) ∪ rasgos(c)|
    retornar los k clientes con mayor sim (sim > 0)
```

### A5 y A6 — Recomendación y proveedor

```
funcion recomendar(lead, k, top):
    vecinos ← similares(lead, k)
    para cada vecino v, para cada producto p que v compró:
        score[p] += sim(v)
    para los top productos con mayor score:
        proveedor ← entre los V activos y no bloqueados que surten p,
                    el de menor tiempo de entrega y luego menor precio
    retornar productos, score, vecinos que los originaron, proveedor
```

### A7 — Crédito inicial sugerido

$$\text{crédito} = \frac{\sum_i sim_i \cdot límite_i}{\sum_i sim_i}$$

redondeado a cientos de pesos.

## 5. Modelo de grafo en Neo4j

| Elemento | Etiqueta / tipo | Propiedades principales |
|---|---|---|
| Socio (C, V, L) | `RecPartner` | `card_code` (único), `bp_type`, `industry`, `city`, `active`, `blocked_for`, `credit_limit_cents` |
| Producto | `RecProduct` | `sku` (único), `name`, `category` |
| Rasgo | `RecFeature` | `key` (único), p. ej. `industry:EDUCACION`, `cat:LAPTOP` |
| Compra histórica | `(C)-[:REC_BOUGHT]->(RecProduct)` | — |
| Surtido | `(V)-[:REC_SUPPLIES]->(RecProduct)` | `lead_days`, `price_cents` |
| Rasgo del socio | `(RecPartner)-[:REC_HAS_FEATURE]->(RecFeature)` | — |
| Resultado del agente | `(L)-[:REC_RECOMMENDED]->(RecProduct)` | `score` |

```mermaid
graph LR
  L[Prospecto L] -- REC_HAS_FEATURE --> F((Rasgo))
  C[Cliente C] -- REC_HAS_FEATURE --> F
  C -- REC_BOUGHT --> P[Producto]
  V[Proveedor V] -- REC_SUPPLIES --> P
  L -. REC_RECOMMENDED .-> P
```

La recomendación es un **recorrido del grafo**: Prospecto → rasgo compartido → cliente parecido → producto que compró → proveedor permitido. Por eso cada sugerencia se puede explicar con una ruta concreta.

Buenas prácticas usadas (tomadas del tutorial de Neo4j con Python):

- `MERGE` en lugar de `CREATE` para no duplicar nodos.
- `UNWIND $rows` para cargar listas completas en una sola consulta.
- Parámetros (`$lead`, `$k`, `$top`) en lugar de concatenar texto, para evitar inyección de Cypher.
- Restricciones `UNIQUE` sobre `card_code`, `sku` y `key`.
- Credenciales leídas de variables de entorno, nunca escritas en el código.
- No se usa `DETACH DELETE` para no borrar datos de otros equipos.

## 6. Flujo del proceso

```mermaid
flowchart TD
  A([Inicio]) --> B[Cargar catálogo simulado]
  B --> C[A2: ¿Prospecto duplicado?]
  C -- Sí --> X[Marcar DUPLICADO y no recomendar]
  C -- No --> D[A1: Calificar 0-100]
  D --> E[A3: ¿Listo para convertir L→C?]
  E --> F[A4: Buscar k clientes similares en el grafo]
  F --> G[A5: Puntuar productos de los vecinos]
  G --> H[A6: Elegir proveedor activo y no bloqueado]
  H --> I[A7: Sugerir crédito inicial]
  I --> J[Guardar resultados en Neo4j con MERGE]
  X --> J
  J --> K{¿Cypher = Python y carga idempotente?}
  K -- Sí --> L([OK])
  K -- No --> M([Falla el workflow])
```

## 7. Escenarios de ejemplo (resultado real del script)

**A. Colegio Bilingüe (`BP-L-101`)** — industria educación, 80 empleados, con contacto y dirección.
Calificación 100/100 (HOT) y conversión sugerida. Sus clientes más parecidos son `BP-C-101` (0.8), `BP-C-104` (0.5) y `BP-C-102` (0.29). Se recomiendan Monitor 27", Laptop educativa y Kit de periféricos. Para el monitor, el proveedor más rápido (`BP-V-103`) está **bloqueado para compras**, así que el agente elige `BP-V-104`. Crédito inicial sugerido: $28,600.00 MXN.

**B. Torneos Gamer (`BP-L-102`)** — calificación 70 (HOT) pero **sin dirección**, por lo que no se sugiere convertir todavía. Se recomienda Gaming PC, monitor y tarjeta gráfica.

**C. Notaría Cinco (`BP-L-103`)** — calificación 45 (WARM): se sigue nutriendo. Su vecino más parecido es un despacho contable (similitud 1.0), de ahí la recomendación de PC de oficina y periféricos.

**D. Despacho Contable Sucursal (`BP-L-104`)** — tiene el mismo identificador fiscal que el cliente `BP-C-103`. Se marca como duplicado y no recibe recomendaciones.

## 8. Pruebas

| ID | Escenario | Resultado esperado |
|---|---|---|
| PR-PU01 | Prospecto completo y de industria conocida | Calificación 100, HOT |
| PR-PU02 | Prospecto HOT sin dirección | No se sugiere conversión |
| PR-PU03 | Prospecto con calificación < 70 | No se sugiere conversión |
| PR-PU04 | Prospecto con tax_id de un cliente existente | Duplicado, sin recomendaciones |
| PR-PU05 | Cliente inactivo similar al prospecto | No aparece como vecino |
| PR-PU06 | Producto cuyo mejor proveedor está bloqueado | Se elige el siguiente proveedor válido |
| PR-PU07 | Mismas consultas en Python y en Cypher | Mismos vecinos, scores y proveedores |
| PR-PU08 | Cargar el grafo dos veces | Mismo número de nodos y relaciones |
| PR-PU09 | Prospecto inexistente como entrada | El script termina con error controlado |

PR-PU07 y PR-PU08 se comprueban automáticamente: si alguna falla, el script termina con código 1 y el workflow se marca en rojo.

## 9. Ejecución

**Sin servidor (solo Python):**

```bash
python src/neo4j_179997.py --offline
python src/neo4j_179997.py --offline --lead BP-L-102 --top 2
```

**Con Neo4j local o en GitHub Actions:**

```bash
pip install -r requirements.txt
export NEO4J_HOST=localhost NEO4J_PORT=7687 NEO4J_USER=neo4j NEO4J_PASSWORD=password
python src/neo4j_179997.py
```

**Workflow:** `.github/workflows/179997_neo4j.yml` levanta un contenedor `neo4j:5.26-community`, instala dependencias, corre el modo offline, espera a que Neo4j responda y ejecuta el script contra la base. Se dispara con un `push` a la rama `feature/179997` o manualmente desde la pestaña Actions, eligiendo el prospecto (`lead_code`) y cuántos productos recomendar (`top_k`).

## 10. Conclusión

Esta aportación conecta la parte de Inteligencia Artificial con el módulo Business Partners del grupo de ERP: los agentes de prospectos deciden a quién atender y cuándo convertirlo en cliente, y los agentes de recomendación usan un grafo para explicar qué ofrecer, con qué proveedor y con cuánto crédito. Todo se valida dos veces (Python y Cypher) y se ejecuta de forma automática en GitHub Actions sin credenciales reales ni datos de clientes reales.
