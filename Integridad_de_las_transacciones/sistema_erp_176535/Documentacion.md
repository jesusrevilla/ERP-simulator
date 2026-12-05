# Documentación funcional | Integridad de las transacciones

> **ERP MRP Demo — TechAssembly S.A.**  
> Proyecto académico · Versión 1.0 · Especificación funcional propuesta

## 1. Introducción

TechAssembly S.A. es la empresa del caso académico dedicada al ensamblaje de Gaming PC. El ERP integra la planificación de requerimientos de materiales (MRP) con la gestión de información en PostgreSQL, MongoDB y Neo4j. El módulo de integridad de las transacciones busca impedir que operaciones incompletas, duplicadas o inválidas comprometan la información empresarial.

La descripción distingue el workflow declarado del proyecto de las funcionalidades propuestas. No se ha inspeccionado el código fuente; por tanto, los requisitos de esta especificación no constituyen evidencia de implementación.

## 2. Objetivos

**Objetivo general:** garantizar que las operaciones empresariales respeten las reglas de negocio y preserven la consistencia de los datos.

- Validar solicitudes de producción y disponibilidad de materiales.
- Evitar modificaciones parciales del inventario.
- Confirmar operaciones válidas y revertir operaciones locales fallidas.
- Detectar discrepancias entre bases de datos y facilitar su recuperación.
- Evaluar el comportamiento mediante pruebas automatizadas e indicadores.

## 3. Alcance funcional

| Incluido | Fuera del alcance propuesto |
|---|---|
| Validación MRP e inventario | Contabilidad y facturación |
| Registro y validación de órdenes | Nómina y recursos humanos |
| Control de transacciones locales | Gestión comercial completa |
| Auditoría y reconciliación | Garantía de atomicidad distribuida sin mecanismos adicionales |

**Actores:** operador de producción, responsable de inventario, administrador del ERP y GitHub Actions como actor técnico de validación.

## 4. Arquitectura funcional

Distribución propuesta de responsabilidades:

```mermaid
flowchart TD
    A[Operador de producción] --> B[ERP]
    B --> C[Módulo MRP]
    C --> D[Integridad de transacciones]
    D --> E[(PostgreSQL: órdenes e inventario)]
    D --> F[(MongoDB: auditoría documental)]
    C --> G[(Neo4j: relaciones de componentes)]
    H[GitHub Actions] --> I[Pytest y validación MRP]
    I --> B
```

| Tecnología | Responsabilidad propuesta |
|---|---|
| PostgreSQL | Fuente de verdad de órdenes e inventario; transacciones ACID locales. |
| MongoDB | Documentos de auditoría y eventos. |
| Neo4j | Relaciones y dependencias de la lista de materiales. |
| GitHub Actions | Preparación de servicios y ejecución automatizada de validaciones. |
| Pytest | Verificación de resultados esperados y manejo de errores. |

## 5. Requerimientos funcionales

| ID | Requerimiento | Resultado esperado |
|---|---|---|
| RF-01 | Recibir solicitud con producto y cantidad | Solicitud identificada y validada |
| RF-02 | Consultar lista de materiales (BOM) | Componentes y cantidades identificados |
| RF-03 | Calcular requerimientos MRP | Necesidades y faltantes determinados |
| RF-04 | Verificar existencias dentro de la transacción | Sin consumo superior al disponible |
| RF-05 | Registrar orden y movimientos de inventario | Cambios locales atómicos |
| RF-06 | Confirmar operación válida | COMMIT exitoso |
| RF-07 | Revertir operación local fallida | ROLLBACK sin cambios parciales |
| RF-08 | Registrar resultado y errores | Trazabilidad por identificador |
| RF-09 | Detectar solicitudes duplicadas | Sin efectos empresariales repetidos |
| RF-10 | Reconciliar información entre almacenes | Discrepancias detectadas y recuperables |
| RF-11 | Ejecutar validaciones automatizadas | Evidencia de resultados de pruebas |

## 6. Requerimientos no funcionales

| ID | Condición propuesta |
|---|---|
| RNF-01 | Aplicar restricciones de integridad y control de concurrencia. |
| RNF-02 | Restringir operaciones según permisos de usuario. |
| RNF-03 | No almacenar credenciales ni secretos en el repositorio o logs. |
| RNF-04 | Medir latencia y recuperación bajo una carga definida. |
| RNF-05 | Mantener registros correlacionables y facilitar diagnóstico. |
| RNF-06 | Permitir pruebas reproducibles con datos semilla controlados. |

## 7. Funcionamiento del módulo

```mermaid
flowchart TD
    A((Inicio)) --> B[Recibir solicitud]
    B --> C[Validar producto y calcular MRP]
    C --> D{Solicitud válida}
    D -->|No| X[Registrar rechazo]
    D -->|Sí| E[Iniciar transacción PostgreSQL]
    E --> F[Verificar y bloquear existencias necesarias]
    F --> G{Materiales suficientes}
    G -->|No| R[ROLLBACK]
    G -->|Sí| H[Registrar orden y movimientos]
    H --> I{Validación local correcta}
    I -->|No| R
    I -->|Sí| J[COMMIT]
    J --> K[Sincronizar información secundaria]
    K --> L{Sincronización correcta}
    L -->|Sí| M((Confirmada))
    L -->|No| N[Registrar pendiente y recuperar]
    N --> O((Pendiente de sincronización))
    R --> X
    X --> P((Rechazada))
```

**Entradas:** identificador de solicitud, producto, cantidad, BOM, existencias y usuario responsable.

**Salidas:** orden confirmada o rechazada, movimientos de inventario, faltantes, resultado de validación y estado de sincronización.

La comprobación definitiva de existencias debe realizarse dentro de la transacción local, mediante bloqueo de filas o actualizaciones condicionales, para impedir que solicitudes concurrentes consuman el mismo inventario.

## 8. Integridad transaccional

| Propiedad ACID | Aplicación |
|---|---|
| Atomicidad | Orden y movimientos locales se confirman juntos o se revierten. |
| Consistencia | Se respetan restricciones, referencias y cantidades no negativas. |
| Aislamiento | Operaciones concurrentes no provocan consumos incompatibles. |
| Durabilidad | Los cambios confirmados permanecen tras fallos según la configuración de persistencia. |

`COMMIT` confirma los cambios locales; `ROLLBACK` revierte cambios aún no confirmados. Un rollback de PostgreSQL no revierte MongoDB ni Neo4j.

Para sincronización entre almacenes se propone Transactional Outbox: guardar el evento junto con la orden en PostgreSQL, publicarlo posteriormente y aplicar consumidores idempotentes con reintentos y reconciliación. Si falla la publicación después del COMMIT, la orden permanece confirmada localmente y la sincronización queda pendiente. Esta estrategia proporciona consistencia eventual, no atomicidad distribuida.

## 9. Integración MRP

Ejemplo académico: fabricar cinco Gaming PC, suponiendo una unidad de cada componente por equipo y sin recepciones programadas ni reservas previas.

| Componente | Por PC | Requerido | Disponible | Faltante |
|---|---:|---:|---:|---:|
| CPU Ryzen 7 | 1 | 5 | 10 | 0 |
| Motherboard B650 | 1 | 5 | 8 | 0 |
| RAM 16GB DDR5 | 1 | 5 | 12 | 0 |
| SSD 1TB NVMe | 1 | 5 | 7 | 0 |
| Power Supply 750W | 1 | 5 | 6 | 0 |
| Graphics Card RTX | 1 | 5 | 3 | 2 |

- Requerimiento bruto = cantidad solicitada × cantidad por producto.
- Faltante = máximo(0, requerimiento bruto − inventario disponible).

**Resultado:** faltan dos tarjetas gráficas. La orden no debe autorizarse ni descontar parcialmente los componentes. El cálculo es una simplificación del MRP; un modelo completo contempla plazos, reservas y recepciones programadas.

## 10. Gestión de errores y estados

| Escenario | Respuesta esperada |
|---|---|
| Cantidad inválida o producto inexistente | Rechazar sin modificar inventario. |
| Materiales insuficientes | Registrar faltantes y rechazar. |
| Fallo antes del COMMIT | Revertir la transacción local. |
| Fallo de sincronización posterior al COMMIT | Mantener orden local y reintentar sincronización. |
| Solicitud repetida | Recuperar resultado previo sin duplicar efectos. |
| Conflicto concurrente | Revalidar o reintentar de forma controlada. |

Estados propuestos: recibida, en validación, rechazada, confirmada localmente, pendiente de sincronización y sincronizada. Los registros de auditoría deben distinguir el resultado local del distribuido y no incluir secretos.

## 11. Pruebas automatizadas

El workflow declarado utiliza GitHub Actions para levantar PostgreSQL, MongoDB y Neo4j, esperar servicios, crear el esquema ERP, cargar datos semilla, ejecutar validación MRP y ejecutar pruebas unitarias.

```bash
pytest
```

| Prueba propuesta | Resultado esperado |
|---|---|
| Producción con existencias suficientes | Orden y movimientos confirmados |
| Faltantes de materiales | Inventario intacto |
| Error inducido antes del COMMIT | Reversión completa local |
| Dos solicitudes concurrentes | Sin inventario negativo |
| Repetición de solicitud | Sin movimientos duplicados |
| Fallo de sincronización | Evento pendiente recuperable |
| Reinicio tras confirmación | Persistencia de datos confirmados |

Las pruebas que interactúan con bases de datos reales son pruebas de integración, aunque se ejecuten con Pytest junto con las unitarias.

## 12. Indicadores de desempeño

| Indicador | Meta propuesta |
|---|---:|
| Transacciones elegibles exitosas | ≥ 99 % |
| Efectividad del ROLLBACK | 100 % |
| Consistencia entre bases tras reconciliación | 100 % |
| Errores persistentes de integridad | 0 % |
| Tiempo promedio de transacción local | ≤ 500 ms |
| Exactitud MRP y pruebas exitosas | 100 % |
| Transacciones duplicadas | 0 % |

Las metas son referencias académicas, no resultados medidos. Los rechazos correctos por reglas de negocio deben distinguirse de los fallos técnicos; la consistencia distribuida debe evaluarse tras una ventana de sincronización definida.

## 13. Documentación relacionada

| Documento | Descripción |
|---|---|
| [BPMN](BPMN.md) | Modelado del proceso empresarial. |
| [Casos de uso](CASOS_DE_USO.md) | Interacciones entre actores y ERP. |
| [Reglas de negocio](REGLAS_DE_NEGOCIO.md) | Condiciones operativas del proceso. |
| [KPIs](KPIS.md) | Métricas para evaluar el desempeño. |

Los enlaces suponen que los documentos se encuentran en la misma carpeta `docs/`.

## 14. Criterios de aceptación

- [ ] Una solicitud válida genera una orden y movimientos coherentes.
- [ ] Una solicitud inválida no modifica las existencias.
- [ ] Un fallo local inducido no deja cambios parciales.
- [ ] Las solicitudes concurrentes no generan inventario negativo.
- [ ] Una solicitud duplicada no repite sus efectos.
- [ ] Las discrepancias entre bases se detectan y recuperan.
- [ ] Las pruebas automatizadas producen evidencia reproducible.
- [ ] Los indicadores cuentan con datos suficientes para su evaluación.

Lista de verificación pendiente de contrastar con el código y los resultados de ejecución.

## 15. Conclusiones

El módulo de integridad de las transacciones constituye un mecanismo de control para proteger las operaciones de producción e inventario de TechAssembly S.A. La combinación de validación MRP, transacciones locales, control de concurrencia, trazabilidad y pruebas automatizadas permite definir un proceso empresarial confiable y verificable. La consistencia entre tecnologías requiere mecanismos explícitos de sincronización y recuperación, cuya implementación deberá comprobarse antes de considerar satisfechos los requisitos.

---

**TechAssembly S.A. | ERP MRP Demo | Documentación académica**
