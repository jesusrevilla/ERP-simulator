# Integrante: Agente de Monitoreo y Alertas de Caducidad de Lotes
**Matrícula:** 181653

## 1. Objetivo del agente

El agente monitorea los lotes registrados en el sistema (provenientes de los eventos de trazabilidad) y genera alertas preventivas según su fecha de caducidad.

Su objetivo es evitar que se despache mercancía próxima a vencer o ya vencida, y dar visibilidad anticipada al área de almacén y calidad.

## 2. Eventos que atiende

Principalmente lee el evento de entrada:

| Código RF | `msg_id` | Tipo de evento | Qué hace el agente |
|-----------|----------|----------------|--------------------|
| `RF-02`   | `MSG-IN-003` | `CAPTURE_TRACEABILITY` | Obtiene el `batch_id` y la `expiry_date` del lote. |

También puede reaccionar cuando se consulta un lote en procesos de salida (relacionado con RN-02).

## 3. Datos que necesita consultar

| Dato              | Campos                     | Origen                  |
|-------------------|----------------------------|-------------------------|
| Lote              | `batch_id`, `expiry_date`  | Evento `CAPTURE_TRACEABILITY` |
| Fecha actual      | Fecha del sistema          | Sistema                 |
| Umbrales de alerta| 30 días, 7 días            | Configuración del agente |

## 4. Reglas que aplica

1. Si el artículo no requiere control de caducidad → `IGNORAR`.
2. Si no existe `expiry_date` → `REVISAR`.
3. Si `expiry_date` < fecha actual → `BLOQUEAR` (lote vencido).
4. Si faltan ≤ 7 días para vencer → `ALERTA_ROJA`.
5. Si faltan ≤ 30 días para vencer → `ALERTA_AMARILLA`.
6. Si faltan más de 30 días → `OK`.

## 5. Decisiones y retroalimentación que devuelve

- `OK`: Lote con caducidad lejana. Sin acción.
- `ALERTA_AMARILLA`: Priorizar salida (FEFO).
- `ALERTA_ROJA`: Revisar urgentemente o bloquear preventivamente.
- `BLOQUEAR`: Marcar como no disponible y escalar a Calidad.
- `REVISAR`: Datos incompletos.
- `IGNORAR`: No aplica control de caducidad.

Cada respuesta incluye `msg_id`, `batch_id`, `decision`, `motivo` y `accion_sugerida`.

## 6. Fragmento de código de ejemplo

*(Aquí irá el código Python en el siguiente archivo)*

## 7. Qué tendría que ampliarse si llegan eventos nuevos

- Recibir eventos periódicos de revisión de inventario.
- Integrar con el estado del lote (bloqueado / cuarentena).
- Recomendar pedidos específicos a los que asignar el lote próximo a vencer.
- Persistir las alertas en Neo4j o PostgreSQL.
