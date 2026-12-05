# 📊 KPIs — Integridad de las transacciones

> **ERP MRP Demo \| TechAssembly S.A.**  
> Métricas para evaluar el desempeño del proceso empresarial.

## 1. Objetivo

Evaluar la confiabilidad, eficiencia y consistencia de las operaciones del ERP durante la planificación de requerimientos de materiales (MRP) para la fabricación de Gaming PC. Los indicadores permiten detectar fallos, verificar las propiedades ACID locales y evaluar la consistencia entre PostgreSQL, MongoDB y Neo4j.

**Alcance:** propuesta académica de medición. Las metas son iniciales, no resultados observados ni garantías de producción. No se ha inspeccionado el código fuente.

## 2. Catálogo de indicadores

| ID     | Indicador                          | Unidad | Meta     | Frecuencia            |
|--------|------------------------------------|--------|----------|-----------------------|
| KPI-01 | Tasa de transacciones exitosas     | %      | ≥ 99 %   | Por ejecución         |
| KPI-02 | Tasa de transacciones fallidas     | %      | ≤ 1 %    | Por ejecución         |
| KPI-03 | Efectividad del ROLLBACK           | %      | 100 %    | Por prueba            |
| KPI-04 | Consistencia entre bases de datos  | %      | 100 %    | Por conciliación      |
| KPI-05 | Tiempo promedio de transacción     | ms     | ≤ 500 ms | Por ejecución         |
| KPI-06 | Tasa de errores de integridad      | %      | 0 %      | Por ejecución         |
| KPI-07 | Exactitud del cálculo MRP          | %      | 100 %    | Por prueba            |
| KPI-08 | Tasa de pruebas unitarias exitosas | %      | 100 %    | Por workflow          |
| KPI-09 | Disponibilidad de bases de datos   | %      | ≥ 99.9 % | Por periodo observado |
| KPI-10 | Trazabilidad de transacciones      | %      | 100 %    | Por ejecución         |
| KPI-11 | Tasa de transacciones duplicadas   | %      | 0 %      | Por ejecución         |
| KPI-12 | Tiempo promedio de recuperación    | s      | ≤ 5 s    | Por prueba de fallo   |

## 3. Fichas técnicas

### KPI-01 — Tasa de transacciones exitosas

Mide la capacidad de completar operaciones válidas.

- **Fórmula:** `Transacciones técnicas confirmadas / intentos elegibles × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** ≥ 99 %.
- **Frecuencia:** Por ejecución.
- **Fuente propuesta:** Registro de transacciones.

### KPI-02 — Tasa de transacciones fallidas

Detecta fallos técnicos; excluye rechazos de negocio esperados.

- **Fórmula:** `Intentos con fallo técnico / intentos elegibles × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** ≤ 1 %.
- **Frecuencia:** Por ejecución.
- **Fuente propuesta:** Registro de errores.

### KPI-03 — Efectividad del ROLLBACK

Comprueba que no persistan cambios parciales locales.

- **Fórmula:** `Reversiones verificadas / reversiones requeridas × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** 100 %.
- **Frecuencia:** Por prueba.
- **Fuente propuesta:** PostgreSQL y pytest.

### KPI-04 — Consistencia entre bases de datos

Compara datos equivalentes después de la ventana de sincronización definida.

- **Fórmula:** `Registros concordantes / registros comparados × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** 100 %.
- **Frecuencia:** Por conciliación.
- **Fuente propuesta:** PostgreSQL, MongoDB y Neo4j.

### KPI-05 — Tiempo promedio de transacción

Mide desde el inicio hasta el resultado local definitivo.

- **Fórmula:** `Suma de duraciones / transacciones medidas`
- **Unidad:** ms.
- **Meta y criterio de aceptación:** ≤ 500 ms.
- **Frecuencia:** Por ejecución.
- **Fuente propuesta:** Temporizador de aplicación.

### KPI-06 — Tasa de errores de integridad

Detecta violaciones persistentes de reglas de negocio.

- **Fórmula:** `Transacciones confirmadas con violaciones / transacciones confirmadas × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** 0 %.
- **Frecuencia:** Por ejecución.
- **Fuente propuesta:** Restricciones y auditoría.

### KPI-07 — Exactitud del cálculo MRP

Compara requerimientos y faltantes con resultados independientes esperados.

- **Fórmula:** `Casos MRP con resultado esperado / casos MRP evaluados × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** 100 %.
- **Frecuencia:** Por prueba.
- **Fuente propuesta:** Fixtures y pytest.

### KPI-08 — Tasa de pruebas unitarias exitosas

Las pruebas omitidas o no ejecutadas no cuentan como aprobadas.

- **Fórmula:** `Pruebas aprobadas / pruebas planificadas × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** 100 %.
- **Frecuencia:** Por workflow.
- **Fuente propuesta:** Reporte pytest.

### KPI-09 — Disponibilidad de bases de datos

Mide disponibilidad conjunta; CI solo permite medir su propia ventana.

- **Fórmula:** `Tiempo con los tres servicios disponibles / tiempo observado × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** ≥ 99.9 %.
- **Frecuencia:** Por periodo observado.
- **Fuente propuesta:** Sondas de salud.

### KPI-10 — Trazabilidad de transacciones

Exige identificador, fecha, resultado y actor o servicio.

- **Fórmula:** `Operaciones con registro completo / operaciones evaluadas × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** 100 %.
- **Frecuencia:** Por ejecución.
- **Fuente propuesta:** Registros de auditoría.

### KPI-11 — Tasa de transacciones duplicadas

Detecta efectos duplicados no autorizados por reintentos.

- **Fórmula:** `Operaciones de negocio duplicadas confirmadas / operaciones confirmadas × 100`
- **Unidad:** %.
- **Meta y criterio de aceptación:** 0 %.
- **Frecuencia:** Por ejecución.
- **Fuente propuesta:** Identificadores de operación.

### KPI-12 — Tiempo promedio de recuperación

Mide desde la detección hasta la recuperación verificada; reportar pendientes por separado.

- **Fórmula:** `Suma de tiempos de recuperación / incidentes recuperados`
- **Unidad:** s.
- **Meta y criterio de aceptación:** ≤ 5 s.
- **Frecuencia:** Por prueba de fallo.
- **Fuente propuesta:** Registro de incidentes.

## 4. Proceso de evaluación

``` mermaid
flowchart TD
    A([Inicio]) --> B[GitHub Actions inicia servicios]
    B --> C[Esperar servicios y preparar datos]
    C --> D[Ejecutar validación MRP y pytest]
    D --> E[Recopilar resultados y tiempos]
    E --> F[Calcular KPIs disponibles]
    F --> G{¿Datos suficientes?}
    G -->|No| H[Marcar indicador no evaluable]
    G -->|Sí| I{¿Cumple la meta?}
    I -->|Sí| J[Registrar cumplimiento]
    I -->|No| K[Registrar desviación e investigar]
    H --> L([Publicar reporte])
    J --> L
    K --> L
```

## 5. Ejemplo de tablero de desempeño

Datos ficticios para ilustrar el cálculo; no representan una ejecución real.

| Indicador | Datos de ejemplo  | Resultado | Estado          |
|-----------|-------------------|-----------|-----------------|
| KPI-01    | 990 / 1000        | 99 %      | 🟢 Cumple       |
| KPI-02    | 10 / 1000         | 1 %       | 🟢 Cumple       |
| KPI-03    | 10 / 10           | 100 %     | 🟢 Cumple       |
| KPI-04    | 98 / 100          | 98 %      | 🔴 No cumple    |
| KPI-05    | 320000 ms / 1000  | 320 ms    | 🟢 Cumple       |
| KPI-06    | 0 / 990           | 0 %       | 🟢 Cumple       |
| KPI-07    | 20 / 20           | 100 %     | 🟢 Cumple       |
| KPI-08    | 48 / 50           | 96 %      | 🔴 No cumple    |
| KPI-09    | Sin observaciones | N/D       | ⚪ No evaluable |
| KPI-10    | 1000 / 1000       | 100 %     | 🟢 Cumple       |
| KPI-11    | 0 / 990           | 0 %       | 🟢 Cumple       |
| KPI-12    | 12 s / 3          | 4 s       | 🟢 Cumple       |

## 6. Escenarios de validación

| Escenario                                                            | Resultado esperado                                    | KPIs relacionados |
|----------------------------------------------------------------------|-------------------------------------------------------|-------------------|
| Fabricar cinco Gaming PC con solo tres tarjetas RTX (una por equipo) | Rechazo de negocio sin descuentos parciales           | 03, 06, 07        |
| Fallo después de actualizar inventario y antes del COMMIT            | ROLLBACK local y estado original verificado           | 03, 06            |
| Dos solicitudes concurrentes por el último componente                | No se permite inventario negativo                     | 06                |
| Reintento con el mismo identificador de operación                    | Sin efectos duplicados                                | 11                |
| Fallo de sincronización después del COMMIT                           | Registrar pendiente y conciliar mediante recuperación | 04, 12            |
| Ejecución de pruebas automatizadas                                   | Reportar aprobadas, fallidas y omitidas               | 08                |

## 7. Integración con GitHub Actions

El workflow descrito inicia PostgreSQL, MongoDB y Neo4j, espera los servicios, crea el esquema, carga datos semilla y ejecuta la validación MRP y las pruebas. Se propone ampliar la ejecución con un reporte JUnit:

``` bash
pytest --junitxml=reports/pytest.xml
```

El reporte permite obtener resultados de pruebas; los demás KPIs requieren instrumentación adicional, registros de auditoría, sondas de salud o pruebas de conciliación. Se recomienda conservar los reportes como artefactos del workflow, incluso cuando las pruebas fallen.

## 8. Criterios de medición

- Definir una ventana de observación y usar el mismo conjunto de intentos elegibles para KPI-01 y KPI-02. Excluir rechazos esperados por reglas de negocio y reportarlos por separado; identificar también operaciones pendientes.
- Si el denominador es cero o no existen datos suficientes, registrar N/D, nunca 100 % automáticamente.
- Registrar tamaño de muestra, ambiente y versión del código. Complementar los promedios de latencia con percentil 95 cuando haya datos suficientes.
- Una prueba fallida de integridad crítica debe bloquear la aprobación del workflow; un promedio favorable no compensa una violación de atomicidad.
- Un ROLLBACK de PostgreSQL no revierte automáticamente MongoDB ni Neo4j. La consistencia distribuida requiere mecanismos explícitos de sincronización, compensación o recuperación, si se implementan.
- La disponibilidad observada en CI no demuestra disponibilidad mensual de producción.

## 9. Relación con ACID

| Propiedad    | Indicadores relacionados                               |
|--------------|--------------------------------------------------------|
| Atomicidad   | KPI-03, KPI-06                                         |
| Consistencia | KPI-04, KPI-06, KPI-07                                 |
| Aislamiento  | KPI-06, KPI-11 y pruebas concurrentes                  |
| Durabilidad  | KPI-10, KPI-12 y pruebas de persistencia tras reinicio |

Los indicadores son evidencia complementaria; no demuestran por sí solos el cumplimiento de ACID. Se requieren pruebas específicas para cada propiedad.

## 10. Conclusión

La evaluación mediante KPIs permite identificar desviaciones y orientar mejoras en el módulo de integridad de las transacciones. TechAssembly S.A. debe priorizar la ausencia de cambios parciales, la exactitud del MRP y la consistencia de los datos por encima de la velocidad de procesamiento.
