# Documentación Técnica: ISA-95 / B2MML Transaction Integrity & Genealogy Agent

- **Alumno:** Matrícula 182068
- **Rama de trabajo:** `feature/182068`
- **Issue asociado:** #341
- **Archivo fuente:** `Agente_Integridad_Transacciones-182068.py`
- **Grafo Knowledge Graph:** `grafo_isa95-182068.cypher`

---

## 1. Propósito y Alcance
Agente de inteligencia artificial simbólica especializado en la validación transaccional ACID, control de sincronización temporal, verificación de no repudio y trazabilidad genealógica de manufactura dentro del ecosistema integrado MES–ERP bajo el estándar **ANSI/ISA-95** y mensajería **B2MML** (*Business To Manufacturing Markup Language*). Opera sobre toda la pirámide de automatización (Niveles `L0`–`L4` e interoperabilidad transversal `X`) para garantizar que cada evento operativo proveniente de piso de planta cumpla con las reglas de idempotencia, causalidad estricta, calidad de lotes y compuertas de liberación antes de persistirse en la base de datos transaccional y proyectarse en el grafo de conocimiento (`Neo4j`).

---

## 2. Arquitectura y Algoritmos Implementados

### 2.1. Control de Concurrencia Exclusivo y Pipeline de Validación Atómica (`ACID`)
- **Modelo Transaccional:** Encapsula cada evento B2MML en una unidad atómica de trabajo aislada mediante bloqueo inmediato de escritura (`BEGIN IMMEDIATE`) en SQLite (`isolation_level=None`).
- **Funcionamiento:** Ejecuta un *pipeline* secuencial de 5 compuertas antes de emitir `COMMIT`:
  1. **Filtro de Idempotencia ($O(1)$ por índice primario):** Consulta `isa95_event_log` por `event_id`; si el identificador ya fue confirmado, ejecuta `ROLLBACK` preventivo y retorna estado `idempotente` sin mutar inventarios ni estados.
  2. **Auditoría de Sincronización Temporal (`NTP`/`PTP`):** Evalúa la causalidad física entre marca de origen y recepción.
  3. **Monotonía Secuencial (`EV-X-002`):** Verifica que el número de secuencia del mensaje sea estrictamente mayor al máximo histórico registrado ($\text{secuencia}_{\text{actual}} > \max(\text{secuencia})$).
  4. **Despacho de Reglas de Dominio ISA-95:** Ejecuta la operación transaccional correspondiente al verbo de acción (`CONSUMIR_COMPONENTE_SERIE`, `BLOQUEAR_LOTE`, `REGISTRAR_TEST_BURNIN`, `LIBERAR_EMPAQUE`).
  5. **Sellado Criptográfico (`SHA-256`):** Calcula la huella digital del evento y registra la traza inmutable antes de confirmar en disco.

### 2.2. Evaluación de Causalidad Temporal y Tolerancia Jerárquica
- **Fórmula Matemática de Latencia:**
  $$\Delta t_{\text{ms}} = \left\lfloor (t_{\text{recepcion}} - t_{\text{origen}}) \times 1000 \right\rfloor$$
  Donde $t_{\text{origen}}$ y $t_{\text{recepcion}}$ corresponden a marcas de tiempo normalizadas en formato ISO-8601 UTC.
- **Reglas de Decisión Temporal:**
  - **Violación de Causalidad ($\Delta t_{\text{ms}} < 0$):** Indica un reloj maestro adelantado en la fuente origen respecto al receptor; aborta inmediatamente con `ErrorSincronizacionReloj` y ejecuta `ROLLBACK`.
  - **Umbral Jerárquico ($\Delta t_{\text{ms}} > \tau_{\text{nivel}}$):** Compara la latencia contra el diccionario de tolerancias por nivel ISA-95 ($\tau = \{\text{L0}: 1000, \text{L1}: 10, \text{L2}: 50, \text{L3}: 500, \text{L4}: 1000, \text{X}: 500\}\text{ ms}$). Si excede el umbral, incrementa `alertas_desfase_reloj` y etiqueta la transacción como `"revisar_sincronizacion"` sin detener el flujo operativo.

### 2.3. Firma Determinista de No Repudio (`SHA-256`) y Propagación Genealógica
- **Serialización Canónica:** Transforma el diccionario del evento mediante ordenamiento lexicográfico estricto de llaves (`json.dumps(payload, sort_keys=True, ensure_ascii=False)`) y aplica la función hash criptográfica `SHA-256` ($\text{H}: \{0,1\}^* \rightarrow \{0,1\}^{256}$) para garantizar integridad e inmutabilidad en `isa95_event_log`.
- **Propagación Inversa en Cascada (`EV-L3-009`):** Ante un evento `BLOQUEAR_LOTE`, recorre la relación genealógica `material_lots` $\leftarrow$ `genealogia_ensamble` $\rightarrow$ `equipos_mes` para transicionar automáticamente el `estado_calidad` de todos los equipos afectados a `'CUARENTENA_LOTE'`, bloqueando su avance hacia empaque.

---

## 3. Integración con Eventos ISA-95 / B2MML y Knowledge Graph

### Eventos Consumidos y Procesados
- **`ProcessProductionPerformance` (`CONSUMIR_COMPONENTE_SERIE` / `EV-L3-003`):** Vincula un componente serializado (`serial_componente`) proveniente de un lote (`lote_proveedor`) a una unidad en línea (`serial_equipo`).
- **`ChangeMaterialLot` (`BLOQUEAR_LOTE` / `EV-L3-009`):** Recibe notificaciones de no conformidad desde ERP/QA (`L4`), invalida el lote e inicia el rastreo genealógico de equipos contaminados.
- **`ConfirmBOD` (`REGISTRAR_TEST_BURNIN` / `EV-L3-006`):** Registra resultados de pruebas térmicas y de encendido (`POST` / *Burn-in*) desde celdas de prueba (`L2`/`L3`).
- **`SyncShipment` (`LIBERAR_EMPAQUE` / `EV-L3-011`):** Valida el cumplimiento integral de calidad antes de asignar el equipo terminado a una unidad logística (`caja_id`).

### Dictámenes Emitidos y Proyección en Neo4j (`grafo_isa95-182068.cypher`)
- **`status: "exito"` (`COMMIT`):** Emite confirmación transaccional con latencia calculada, estado de sincronización y firma `hash_no_repudio` truncada para auditoría.
- **`status: "idempotente"` (`ROLLBACK` preventivo):** Notifica la omisión segura de mensajes B2MML duplicados.
- **`status: "rechazado_rollback"` (`ROLLBACK` por integridad):** Bloquea la operación detallando la regla violada, sincronizándose en el grafo de conocimiento de Neo4j mediante nodos `AlertaIntegridad` (`ALT-ISA95-001`, `ALT-ISA95-002`) vinculados a los nodos `Equipo` y `Lote` afectados.

---

## 4. Manejo de Excepciones y Controles de Integridad

- **`ErrorSincronizacionReloj` (hereda de `ErrorIntegridadISA95`):** Se lanza cuando $\Delta t_{\text{ms}} < 0$ ($t_{\text{origen}} > t_{\text{recepcion}}$), indicando desfase de reloj maestro adelantado en PLCs o nodos de planta (`PLC-DESFASADO-02`) y forzando `ROLLBACK`.
- **`ViolacionTrazabilidadError` (hereda de `ErrorIntegridadISA95`):** Se lanza ante:
  - Referencia a un `lot_id` inexistente en `material_lots` o con estado `'BLOQUEADO'`.
  - Intento de reutilizar un `serial_componente` ya asignado en `genealogia_ensamble`.
  - Intentos de bloqueo o prueba sobre lotes o equipos inexistentes en la base MES.
  - Violación de la compuerta de empaque (`EV-L3-011`) cuando el equipo tiene estado `'EN_ENSAMBLE'`, `'RECHAZADO_PRUEBA'` o `'CUARENTENA_LOTE'` en lugar de `'APROBADO_BURNIN'`.
- **`ErrorIntegridadISA95`:** Se lanza ante violaciones de orden secuencial (`secuencia_actual <= ultima_sec`, regla `EV-X-002`) o recepción de verbos `accion` no soportados por el motor ISA-95.
- **`Exception` (Salvaguarda General ACID):** Ante cualquier fallo imprevisto de base de datos o restricción de integridad referencial (`PRAGMA foreign_keys = ON`), verifica `conn.in_transaction` y garantiza la ejecución de `ROLLBACK` e incremento de `rechazos_integridad`.
