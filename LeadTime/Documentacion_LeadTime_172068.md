# Documentación Funcional y Técnica: Lead Time de Materiales Comprados

* **Alumno / Matrícula:** 172068
* **Módulo ERP:** Planificación de Requerimientos de Materiales (MRP) y Compras
* **Subproceso:** Cálculo y control del tiempo de entrega (*Lead Time*) de materiales adquiridos
* **Rama de trabajo:** `feature/172068`

---

## 1. Análisis Funcional del Proceso

### 1.1 Descripción General
El subproceso de cálculo y control de Lead Time de materiales comprados determina el tiempo total necesario desde que el MRP detecta una necesidad bruta y se emite una orden de compra, hasta que el material está disponible en inventario listo para consumo o producción. 
Este proceso integra tiempos externos de tránsito del proveedor, tiempos internos de recepción, inspección de calidad y almacenamiento seguro, la aplicación de un margen de tiempo de seguridad para artículos con alta variabilidad y la validación continua contra tiempos reales registrados en entradas de mercancía.

### 1.2 Actores Involucrados
* **Comprador:** Gestiona los tiempos de tránsito de proveedores, asigna márgenes de seguridad a artículos variables y revisa alertas de desviación.
* **Proveedor:** Cumple con el envío y entrega de los materiales dentro del tiempo de tránsito acordado.
* **Almacén y Calidad:** Ejecutan la descarga en muelle, inspección de calidad y almacenamiento seguro, registrando los eventos de entrada real.
* **Gerente de Operaciones:** Aprueba modificaciones manuales o sugeridas que incrementen el Lead Time maestro en más de un 15%.
* **Sistema ERP / Agente Inteligente:** Calcula el tiempo de entrega compuesto, valida integridad de datos, registra cambios en bitácora de auditoría y detecta desviaciones recurrentes entre tiempos teóricos y reales.

---

## 2. Requerimientos Funcionales y Reglas de Negocio

### 2.1 Requerimientos Funcionales (RF)
* **RF-01 (Cálculo Compuesto):** El ERP debe calcular automáticamente el Lead Time Total de Compra sumando tránsito, recepción, inspección de calidad, almacenamiento y margen de seguridad.
* **RF-02 (Gestión de Variabilidad):** El sistema debe permitir marcar artículos con alta variabilidad para sumar el parámetro `safety_lead_time` al cálculo del MRP.
* **RF-03 (Validación de Integridad):** El sistema debe rechazar la captura de tiempos negativos, nulos o no numéricos en los parámetros de compra.
* **RF-04 (Auditoría de Cambios):** Toda modificación a los tiempos de entrega debe quedar registrada automáticamente en una bitácora inmutable con usuario, fecha/hora, valor anterior y valor nuevo.
* **RF-05 (Cálculo de Lead Time Real):** A partir de los eventos de entrada de mercancía (`lead_time_events.json`), el sistema debe calcular los tiempos reales por etapa interna y total.
* **RF-06 (Detección de Desviaciones):** El sistema y el Agente Inteligente deben contrastar tiempos teóricos contra reales para alertar desviaciones recurrentes.

### 2.2 Reglas de Negocio (RN)
* **RN-01 (Lead Time Base):** Todo material comprado debe calcular su tiempo de entrega base mediante la suma:
  Lead Time Base = transit_time + receiving_time + inspection_time + storage_time
* **RN-02 (Margen de Seguridad por Variabilidad):** Si `is_high_variability = TRUE`, el tiempo total para el MRP suma el margen de seguridad:
  Lead Time Total = Lead Time Base + safety_lead_time
  *(Si `is_high_variability = FALSE`, entonces `safety_lead_time = 0`)*.
* **RN-03 (Dominio de Datos):** Los parámetros `transit_time`, `receiving_time`, `inspection_time`, `storage_time` y `safety_lead_time` deben ser enteros mayores o iguales a cero y obligatorios (`NOT NULL`).
* **RN-04 (Inspección Obligatoria):** Si un material requiere control de calidad (`requiere_qa = TRUE`), su `inspection_time` debe ser estrictamente mayor a cero ($> 0$).
* **RN-05 (Gobernanza de Cambios):** Cualquier incremento manual o sugerido mayor al 15% en el Lead Time maestro requiere aprobación digital del Gerente de Operaciones.
* **RN-06 (Umbral de Desviación Recurrente):** Se activa una alerta crítica cuando el *Lead Time Real* promedio de las últimas 3 entregas supera en más de un 15% al Lead Time Total teórico.

---

## 3. Modelado del Proceso

Los diagramas correspondientes a este subproceso se encuentran modelados en formato Mermaid dentro de esta carpeta:
* **Diagrama de Flujo del Proceso (Cálculo Preventivo en MRP + Validación Cruzada Post-Entrega):** `LeadTimeCompras_Proceso_172068.mmd`
* **Diagrama de Casos de Uso (Interacción de Actores y Agente IA con el ERP):** `LeadTimeCompras_CasosUso_172068.mmd`

---

## 4. Indicadores de Desempeño (KPIs)

| ID | Nombre del KPI | Fórmula de Cálculo | Frecuencia | Meta |
| :--- | :--- | :--- | :--- | :--- |
| **KPI-01** | **Desviación de Lead Time de Compra** | `((Lead Time Real - Lead Time Teórico) / Lead Time Teórico) × 100` | Por entrega / Semanal | Menor o igual a 5% (`<= 5%`) |
| **KPI-02** | **Cumplimiento de Abastecimiento (OTD)** | `(Órdenes disponibles en MRP a tiempo / Total de órdenes de compra recibidas) × 100` | Mensual | Mayor o igual a 95% (`>= 95%`) |
| **KPI-03** | **Cobertura por Safety Lead Time** | `(Entregas tardías absorbidas por margen / Total de entregas con retraso de proveedor) × 100` | Mensual | Mayor o igual a 85% (`>= 85%`) |
| **KPI-04** | **Integridad de Parámetros de Compra** | `(SKUs comprados con tiempos válidos >= 0 / Total de SKUs comprados activos) × 100` | Continua | `100%` |
| **KPI-05** | **Trazabilidad de Modificaciones** | `(Cambios registrados en bitácora completa / Total de modificaciones a Lead Time) × 100` | Continua | `100%` |


---

## 5. Matriz de Pruebas (Unitarias, Funcionales e Integridad)

### 5.1 Pruebas Unitarias (Lógica de Cálculo y Validación)

| ID | Caso de Prueba | Datos de Entrada | Resultado Esperado |
| :--- | :--- | :--- | :--- |
| **PU-01** | Cálculo sin alta variabilidad | `transit=5, receiving=1, inspection=2, storage=1, is_high_variability=False` | Retorna `Lead Time Total = 9` días (`safety_lead_time = 0`). |
| **PU-02** | Cálculo con alta variabilidad | `transit=5, receiving=1, inspection=2, storage=1, is_high_variability=True, safety_lead_time=3` | Retorna `Lead Time Total = 12` días. |
| **PU-03** | Rechazo de valores negativos | Intentar asignar `transit_time = -5` o `storage_time = -1` | El sistema lanza excepción controlada y bloquea el guardado. |
| **PU-04** | Rechazo de nulos o texto | Intentar guardar `receiving_time = NULL` o `"abc"` | Bloqueo por validación de tipo entero y `NOT NULL`. |
| **PU-05** | Disparo de alerta de desviación | `Teórico = 10` días; `Real = 12` días (desviación 20% > 15%) | El evaluador retorna `ALERTA_DESVIACION = TRUE`. |

### 5.2 Pruebas Funcionales (Flujo de Negocio y Roles)

| ID | Caso de Prueba | Acción Ejecutada | Resultado Esperado |
| :--- | :--- | :--- | :--- |
| **PF-01** | Medición real desde eventos JSON | Procesar eventos `EVT-001` (`ARR_MUELLE`) a `EVT-005` (`DISPONIBLE_MRP`) del SKU `MOTHERBOARD-X570`. | Calcula tiempos reales internos: recepción = 60 min, inspección = 90 min, almacenamiento = 30 min. |
| **PF-02** | Flujo extremo a extremo con retraso | Registrar recepción tardía en Orden de Compra y ejecutar análisis del Agente IA. | El agente detecta desviación recurrente y sugiere ajustar `safety_lead_time` en MRP. |
| **PF-03** | Control de acceso por roles | Usuario `Operador` intenta subir el Lead Time en 20% (> 15%). | Acceso denegado; exige aprobación del `Gerente de Operaciones`. |
| **PF-04** | Alertas en tablero principal | Se detecta desviación crítica en `MOTHERBOARD-X570`. | La alerta se despliega en el tablero del Comprador indicando la etapa afectada. |

### 5.3 Pruebas de Integridad de Datos y Auditoría

| ID | Caso de Prueba | Condición Evaluada | Resultado Esperado |
| :--- | :--- | :--- | :--- |
| **PI-01** | Integridad de Entidad | Insertar registro con `SKU = NULL`. | Rechazado por restricción `PRIMARY KEY / NOT NULL`. |
| **PI-02** | Integridad Referencial | Configurar tiempos para un `SKU` inexistente o inactivo. | Rechazado por `FOREIGN KEY` hacia el catálogo maestro activo. |
| **PI-03** | Restricciones `CHECK` en BD | Ejecutar `UPDATE` directo con `inspection_time = -2`. | Bloqueado por `CHECK (inspection_time >= 0)`. |
| **PI-04** | Bitácora de Auditoría | Modificar `safety_lead_time` de `2` a `4` días en `MOTHERBOARD-X570`. | Se crea registro inmutable con usuario, fecha, campo, valor anterior (`2`) y nuevo (`4`). |

---

## 6. Relación con Bases de Datos

### 6.1 Tablas y Restricciones Requeridas
1. **`parametros_lead_time_compra`:**
   * `sku` (VARCHAR, PK, FK -> `catalogo_articulos.sku`, NOT NULL)
   * `proveedor_id` (VARCHAR, FK, NOT NULL)
   * `transit_time` (INT, NOT NULL, DEFAULT 0, `CHECK (transit_time >= 0)`)
   * `receiving_time` (INT, NOT NULL, DEFAULT 0, `CHECK (receiving_time >= 0)`)
   * `inspection_time` (INT, NOT NULL, DEFAULT 0, `CHECK (inspection_time >= 0)`)
   * `storage_time` (INT, NOT NULL, DEFAULT 0, `CHECK (storage_time >= 0)`)
   * `is_high_variability` (BOOLEAN, NOT NULL, DEFAULT FALSE)
   * `safety_lead_time` (INT, NOT NULL, DEFAULT 0, `CHECK (safety_lead_time >= 0)`)
   * `requiere_qa` (BOOLEAN, NOT NULL, DEFAULT TRUE, `CHECK (NOT requiere_qa OR inspection_time > 0)`)
2. **`eventos_recepcion_materiales`:** Almacena las marcas de tiempo reales (`ARR_MUELLE`, `INICIO_ESPERA`, `INICIO_INSPECCION`, `FIN_INSPECCION`, `DISPONIBLE_MRP`) vinculadas a `orden_compra_id` y `sku`.
3. **`auditoria_lead_time`:** Bitácora inmutable (`audit_id`, `sku`, `campo_modificado`, `valor_anterior`, `valor_nuevo`, `usuario_id`, `rol_usuario`, `fecha_modificacion`).

### 6.2 Consultas SQL Requeridas

* **Consulta 1 (Cálculo de Lead Time Total para MRP):**
```sql
SELECT 
    sku,
    (transit_time + receiving_time + inspection_time + storage_time) AS lead_time_base,
    CASE WHEN is_high_variability = TRUE THEN safety_lead_time ELSE 0 END AS margen_seguridad,
    (transit_time + receiving_time + inspection_time + storage_time + 
     CASE WHEN is_high_variability = TRUE THEN safety_lead_time ELSE 0 END) AS lead_time_total_mrp
FROM parametros_lead_time_compra;
```

* **Consulta 2 (Cálculo de Tiempos Reales Internos desde Eventos):**
```sql
SELECT 
    orden_compra_id,
    sku,
    EXTRACT(EPOCH FROM (
        MAX(CASE WHEN tipo_evento = 'INICIO_INSPECCION' THEN timestamp_evento END) -
        MAX(CASE WHEN tipo_evento = 'ARR_MUELLE' THEN timestamp_evento END)
    )) / 60 AS receiving_real_min,
    EXTRACT(EPOCH FROM (
        MAX(CASE WHEN tipo_evento = 'FIN_INSPECCION' THEN timestamp_evento END) -
        MAX(CASE WHEN tipo_evento = 'INICIO_INSPECCION' THEN timestamp_evento END)
    )) / 60 AS inspection_real_min,
    EXTRACT(EPOCH FROM (
        MAX(CASE WHEN tipo_evento = 'DISPONIBLE_MRP' THEN timestamp_evento END) -
        MAX(CASE WHEN tipo_evento = 'FIN_INSPECCION' THEN timestamp_evento END)
    )) / 60 AS storage_real_min
FROM eventos_recepcion_materiales
GROUP BY orden_compra_id, sku;
```

---

## 7. Relación con Inteligencia Artificial (Agentes Inteligentes)

El equipo de IA implementará un **Agente de Monitoreo y Optimización de Abastecimiento** basado en las siguientes reglas de decisión:

* **Regla IA-01 (Detección de Cuellos de Botella Internos):**
  * **SI** el tiempo real de recepción, inspección o almacenamiento supera en más de un **20%** al tiempo teórico durante **2 recepciones consecutivas** del mismo SKU,
  * **ENTONCES** el agente diagnostica la etapa exacta del retraso y notifica preventivamente al Comprador y al área de Almacén/Calidad.
* **Regla IA-02 (Ajuste Dinámico de Safety Lead Time):**
  * **SI** el *Lead Time Real* promedio de las últimas **3 órdenes de compra** supera en más de un **15%** al *Lead Time Total* teórico,
  * **ENTONCES** el agente calcula la desviación histórica, activa la bandera `is_high_variability = TRUE` y propone un nuevo valor de `safety_lead_time`.
* **Regla IA-03 (Control de Aprobación Humana):**
  * **SI** la propuesta del agente implica un aumento mayor al **15%** sobre el tiempo maestro vigente,
  * **ENTONCES** el agente bloquea la actualización automática y envía la solicitud a aprobación del **Gerente de Operaciones**, registrando el resultado en `auditoria_lead_time`.
