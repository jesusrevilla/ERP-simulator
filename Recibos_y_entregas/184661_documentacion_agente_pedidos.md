# Agente de Pedidos, Stock y Picking (184661)

| | |
| --- | --- |
| **Matrícula** | 184661 |
| **Materia** | Inteligencia Artificial I |
| **Tema asignado** | Recibos y entregas (Integrante 3) |
| **Issue** | #213 |
| **Rama** | `feature/184661` |

---

## 1. Resumen

El agente revisa los eventos de salida de un pedido de venta y decide si se puede surtir. Aplica reglas de un **sistema experto** (RN-01, RN-02 y DI-01) sobre un **Knowledge Graph en Neo4j** y, si el pedido cumple, **reserva el stock con bloqueo** para que no se asigne al mismo tiempo a otro pedido. Si no cumple, lo rechaza con retroalimentación estructurada (regla fallida, motivo y acción sugerida).

Se ejecuta de forma **manual** en GitHub Actions, con el mismo Neo4j que define `ci.yml` (no AuraDB).

---

## 2. Arquitectura

```mermaid
flowchart LR
    A["eventos.json<br/>(ISA-95)"] --> B["agente_pedidos_184661.py"]
    B -->|Cypher| C[("Neo4j<br/>Knowledge Graph")]
    B --> D["Retroalimentación<br/>JSON por evento"]
    C --> E["184661_consultas_agente_pedidos.cypher<br/>(análisis)"]
```

| Archivo | Función |
| --- | --- |
| `Recibos_y_entregas/eventos.json` | Eventos del flujo de recibos y entregas (fuente de datos) |
| `Recibos_y_entregas/agente_pedidos_184661.py` | El agente: lee los eventos, aplica las reglas y escribe el grafo |
| `Recibos_y_entregas/184661_consultas_agente_pedidos.cypher` | Consultas Cypher de análisis del grafo |
| `Recibos_y_entregas/ejecutar_consultas_cypher_184661.py` | Ejecuta el archivo `.cypher` e imprime los resultados |
| `.github/workflows/agente_pedidos_184661.yml` | Levanta Neo4j, corre el agente y las consultas |
| `.github/workflows/flujo_recibos_entregas_184661.yml` | Flujo manual: lanza `ci.yml` y después el agente |

---

## 3. Eventos que atiende (planeación)

El agente sigue una **secuencia fija de pasos**; cada paso solo avanza si el anterior se aprobó.

| Paso | Mensaje | Operación | Acción del agente |
| --- | --- | --- | --- |
| `RF-02` | `MSG-IN-003` | `CAPTURE_TRACEABILITY` | Registra el lote y su caducidad (solo lectura) |
| `RF-05` | `MSG-OUT-001` | `PROCESS_SALES_ORDER` | Recibe el pedido `SO-2026-5511` (20 unidades) |
| `GW_RN01_RN02` | `MSG-OUT-002` | Validación | Aplica RN-02 y RN-01 con el stock disponible (100) |
| `RF-06` | `MSG-OUT-003` | `ROW_LEVEL_LOCK_ALLOCATION` | Reserva 20 unidades de `PROD-FINISHED-01` con bloqueo |

Los pasos `RF-07` y `RF-08` corresponden a otro agente y se ignoran.

---

## 4. Knowledge Graph

```mermaid
graph LR
    P(("Pedido<br/>SO-2026-5511<br/>cantidad: 20<br/>estado: RESERVADO"))
    L(("Lote<br/>L-2026-11-04-X<br/>caducidad: 2028-11-10"))
    A(("Articulo<br/>PROD-FINISHED-01<br/>stock: 100<br/>reservado: 20"))
    P -- SURTE_DE --> L
    P -- "RESERVA {cantidad: 20}" --> A
```

| Nodo | Propiedades |
| --- | --- |
| `Pedido` | `id`, `cantidad`, `estado` (`RECIBIDO` → `VALIDADO` → `RESERVADO`) |
| `Lote` | `id`, `caducidad` |
| `Articulo` | `id`, `stock`, `reservado` |

| Relación | Significado |
| --- | --- |
| `(Pedido)-[:SURTE_DE]->(Lote)` | Lote vigente con el que se surte el pedido |
| `(Pedido)-[:RESERVA {cantidad}]->(Articulo)` | Stock apartado para el pedido |

---

## 5. Reglas del sistema experto

| Regla | Condición | Si no se cumple |
| --- | --- | --- |
| **RN-02** Lote despachable | `caducidad >= fecha del pedido` | `RECHAZAR` – *Lote vencido o bloqueado* |
| **RN-01** Stock no negativo | `stock disponible >= cantidad solicitada` | `RECHAZAR` – *Stock insuficiente* |
| **DI-01** Reserva con bloqueo | La reserva bloquea el nodo del artículo | `RECHAZAR` si otro pedido tomó el stock |

Se evalúa primero RN-02 y después RN-01, con la función base del agente:

```python
def validar_salida(stock_disponible, cantidad_solicitada, lote_despachable):
    if not lote_despachable:
        return {"decision": "RECHAZAR", "motivo": "Lote vencido o bloqueado"}
    if stock_disponible < cantidad_solicitada:
        return {"decision": "RECHAZAR", "motivo": "Stock insuficiente"}
    return {"decision": "RESERVAR"}
```

---

## 6. Decisiones y acciones

| Tipo de acción | Decisión | Cuándo |
| --- | --- | --- |
| Aprobación | `CONTINUAR` | El pedido es válido |
| Aprobación | `RESERVAR` / `RESERVADO` | Se cumplen RN-01 y RN-02 y se reserva el stock |
| Alerta | `RECHAZAR` (RN-01) | Stock insuficiente |
| Escalamiento | `RECHAZAR` (RN-02) | Lote vencido o bloqueado → revisar con Calidad |
| Recomendación | `accion_sugerida` | *Dejar el pedido pendiente y revisar stock o lote* |

Ejemplo de retroalimentación:

```json
{"msg_id": "MSG-OUT-003", "step_code": "RF-06", "decision": "RESERVADO", "restante": 80}
```

---

## 7. Consultas Cypher

### 7.1 Consultas que usa el agente

**Registrar el lote (RF-02):**
```cypher
MERGE (l:Lote {id: $id}) SET l.caducidad = date($caducidad)
```

**Registrar el pedido (RF-05):**
```cypher
MERGE (pe:Pedido {id: $id}) SET pe.cantidad = $cantidad, pe.estado = 'RECIBIDO'
```

**Ligar el pedido al lote vigente (GW_RN01_RN02):**
```cypher
MATCH (pe:Pedido {id: $pedido}), (l:Lote {id: $lote})
SET pe.estado = 'VALIDADO'
MERGE (pe)-[:SURTE_DE]->(l)
```

**Reservar con bloqueo (RF-06, DI-01):** el primer `SET` escribe en el nodo del artículo; con eso Neo4j toma el bloqueo de escritura y otro pedido tiene que esperar.
```cypher
MATCH (pe:Pedido {id: $pedido})
MERGE (a:Articulo {id: $articulo})
ON CREATE SET a.stock = $stock, a.reservado = 0
SET a.reservado = a.reservado
WITH pe, a WHERE a.stock - a.reservado >= $cantidad
SET a.reservado = a.reservado + $cantidad, pe.estado = 'RESERVADO'
MERGE (pe)-[:RESERVA {cantidad: $cantidad}]->(a)
RETURN a.stock - a.reservado AS restante
```

### 7.2 Consultas de análisis

Están en `184661_consultas_agente_pedidos.cypher` y se ejecutan en el workflow.

| Consulta | Para qué sirve al agente |
| --- | --- |
| K01. Estado de cada pedido | Saber en qué paso quedó cada pedido |
| K02. Stock reservado y disponible por artículo | Verificar RN-01 y DI-01 |
| K03. Lote de cada pedido y días para caducar | Verificar RN-02 |
| K04. Lotes que caducan en 90 días | Alerta preventiva |
| K05. Pedidos validados sin reserva | Incidencia para escalar |
| K06. Trazabilidad lote → pedido → artículo | Auditoría |

---

## 8. Ejecución

El agente se ejecuta de forma manual en GitHub Actions con el workflow **Agente 3 - Pedidos, stock y picking (184661)**, o con **Flujo Recibos y Entregas (184661)**, que además lanza `ci.yml`. El workflow tiene dos pasos principales:

1. Agente de pedidos en Neo4j
2. Consultas Cypher del Knowledge Graph

---

## 9. Pruebas

| Caso | Entrada | Resultado esperado |
| --- | --- | --- |
| Pedido válido | `eventos.json` sin cambios (20 de 100) | `CONTINUAR` → `RESERVAR` → `RESERVADO`, restante 80 |
| Stock insuficiente | `requested_qty` = 120 | `RECHAZAR` con `RN-01`; no se reserva nada |
| Lote vencido | `expiry_date` = 2026-01-01 | `RECHAZAR` con `RN-02`; no se reserva nada |
| Reserva sin validar | `RF-06` después de un rechazo | `RECHAZAR` – *Reserva sin validación aprobada* |

---

## 10. Evidencias

Ejecución en GitHub Actions del workflow **Agente 3 - Pedidos, stock y picking (184661)**: decisiones del agente por evento, grafo resultante y resultados de las consultas Cypher.
