# Reglas de negocio

> **TechAssembly S.A. | ERP MRP Demo**  
> Módulo: Integridad de las transacciones  
> Alcance: Condiciones operativas del proceso empresarial

## 1. Objetivo

Establecer las condiciones, restricciones y políticas que deben cumplirse durante la planificación de requerimientos de materiales (MRP) y el procesamiento de transacciones del ERP, evitando inconsistencias en el inventario y las órdenes de producción.

Este documento constituye una especificación académica propuesta; no certifica que las reglas estén implementadas en el código fuente.

## 2. Contexto empresarial

TechAssembly S.A. fabrica computadoras Gaming PC. Para autorizar una orden de producción, el ERP debe verificar la estructura del producto, las existencias y la integridad de las operaciones.

| Componente | Cantidad ilustrativa por PC |
|---|---:|
| CPU Ryzen 7 | 1 |
| Motherboard B650 | 1 |
| RAM 16GB DDR5 | 1 |
| SSD 1TB NVMe | 1 |
| Power Supply 750W | 1 |
| Graphics Card RTX | 1 |

Las cantidades son supuestos del ejemplo; la lista de materiales (BOM) registrada en el ERP determina las cantidades reales.

## 3. Catálogo de reglas de negocio

### 3.1. Producción y MRP

| ID | Regla | Condición operativa | Acción ante incumplimiento |
|---|---|---|---|
| RN-01 | Producto válido | El producto solicitado debe existir. | Rechazar solicitud. |
| RN-02 | Cantidad válida | La cantidad a fabricar debe ser un entero positivo. | Rechazar solicitud. |
| RN-03 | Estructura válida | La BOM debe estar completa, con cantidades positivas y sin dependencias cíclicas. | Detener cálculo MRP. |
| RN-04 | Disponibilidad | Todos los componentes deben estar disponibles para autorizar la producción. | Registrar faltantes y no autorizar la orden. |

### 3.2. Inventario

| ID | Regla | Condición operativa | Acción ante incumplimiento |
|---|---|---|---|
| RN-05 | Existencias no negativas | El saldo resultante no puede ser menor que cero. | Revertir operación. |
| RN-06 | Descuento correcto | La cantidad reservada o descontada debe coincidir con los requerimientos autorizados. | Revertir operación. |
| RN-07 | Componentes registrados | Todo movimiento debe referenciar un componente existente. | Rechazar movimiento. |
| RN-08 | Concurrencia | Dos órdenes simultáneas no pueden consumir las mismas existencias disponibles. | Bloquear, reintentar o rechazar según disponibilidad. |

### 3.3. Integridad transaccional (ACID)

| ID | Regla | Condición operativa | Acción ante incumplimiento |
|---|---|---|---|
| RN-09 | Atomicidad | La orden y sus movimientos locales deben confirmarse como una unidad. | Ejecutar ROLLBACK. |
| RN-10 | Consistencia | Las restricciones y reglas de negocio deben cumplirse antes del COMMIT. | Ejecutar ROLLBACK. |
| RN-11 | Aislamiento | La concurrencia no debe producir actualizaciones perdidas ni sobreasignación. | Abortar o reintentar la transacción. |
| RN-12 | Durabilidad | Una transacción confirmada debe persistir conforme a las garantías de almacenamiento configuradas. | Registrar incidente y activar recuperación. |

### 3.4. Integridad entre bases de datos

| ID | Regla | Condición operativa | Acción ante incumplimiento |
|---|---|---|---|
| RN-13 | Integridad relacional | PostgreSQL debe preservar claves, referencias y restricciones del esquema. | Rechazar escritura inválida. |
| RN-14 | Integridad documental | Los documentos de MongoDB deben cumplir la estructura requerida y referenciar operaciones identificables. | Rechazar documento o registrar error de sincronización. |
| RN-15 | Integridad del grafo | Neo4j debe representar componentes y dependencias válidos, sin ciclos en la BOM. | Rechazar relación inválida. |
| RN-16 | Consistencia distribuida | Las operaciones compartidas deben poder correlacionarse y reconciliarse entre bases de datos. | Marcar sincronización pendiente y reintentar o compensar. |

### 3.5. Auditoría y trazabilidad

| ID | Regla | Condición operativa | Acción ante incumplimiento |
|---|---|---|---|
| RN-17 | Identificación | Cada operación debe contar con un identificador único y estado identificable. | Rechazar o recuperar la identificación. |
| RN-18 | Registro de eventos | Los resultados y errores deben registrarse con fecha, operación y causa cuando corresponda. | Registrar incidente de auditoría y recuperar el registro. |

### 3.6. Validación automatizada

| ID | Regla | Condición operativa | Acción ante incumplimiento |
|---|---|---|---|
| RN-19 | Servicios disponibles | PostgreSQL, MongoDB y Neo4j deben estar disponibles antes de preparar el entorno de pruebas. | Marcar ejecución CI como fallida. |
| RN-20 | Pruebas satisfactorias | La validación MRP y las pruebas unitarias deben finalizar correctamente. | Marcar ejecución CI como fallida y reportar errores. |

## 4. Condiciones operativas del proceso

| Etapa | Condición de entrada | Resultado esperado |
|---|---|---|
| Solicitud | Producto existente y cantidad positiva. | Solicitud válida. |
| Cálculo MRP | BOM válida y datos de inventario disponibles. | Requerimientos y faltantes calculados. |
| Autorización | Disponibilidad suficiente, comprobada nuevamente dentro de la transacción con control de concurrencia. | Orden autorizada o rechazada. |
| Registro | Transacción local activa. | Orden y movimientos registrados provisionalmente. |
| Validación | Restricciones y saldos correctos. | COMMIT o ROLLBACK. |
| Sincronización | Transacción local confirmada. | Datos secundarios sincronizados o pendientes de recuperación. |
| Auditoría | Resultado de la operación conocido. | Evidencia trazable. |

## 5. Diagrama de validación de reglas

```mermaid
flowchart TD
    A((Inicio)) --> B[Recibir solicitud de producción]
    B --> C{Producto y cantidad válidos?}
    C -->|No| X[Registrar rechazo]
    C -->|Sí| D[Validar BOM y calcular MRP]
    D --> E{BOM válida?}
    E -->|No| X
    E -->|Sí| F[Iniciar transacción local]
    F --> G[Verificar existencias con control de concurrencia]
    G --> H{Materiales suficientes?}
    H -->|No| R[ROLLBACK]
    H -->|Sí| I[Registrar orden y movimientos]
    I --> J{Restricciones satisfechas?}
    J -->|No o error| R
    J -->|Sí| K[COMMIT]
    K --> L[Sincronizar datos secundarios]
    L --> M{Sincronización correcta?}
    M -->|Sí| N[Registrar éxito]
    M -->|No| P[Registrar pendiente y programar recuperación]
    R --> X
    X --> Z((Fin rechazado))
    N --> Y((Fin exitoso))
    P --> W((Fin local confirmado, sincronización pendiente))
    classDef ok fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef bad fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    classDef decision fill:#fef3c7,stroke:#d97706,color:#78350f
    class K,N,Y ok
    class R,X,Z bad
    class C,E,H,J,M decision
```

## 6. Cálculo de requerimientos MRP

Para cada componente:

- **Requerimiento bruto** = cantidad de PC solicitadas × cantidad del componente por PC.
- **Disponibilidad** = existencias físicas − cantidades ya reservadas.
- **Requerimiento neto** = máximo entre cero y (requerimiento bruto − disponibilidad).

Este modelo simplificado no contempla recepciones futuras, tiempos de entrega ni inventario de seguridad.

### Ejemplo: fabricación de 5 Gaming PC

| Componente | Requerimiento | Disponible | Faltante |
|---|---:|---:|---:|
| CPU Ryzen 7 | 5 | 10 | 0 |
| Motherboard B650 | 5 | 8 | 0 |
| RAM 16GB DDR5 | 5 | 12 | 0 |
| SSD 1TB NVMe | 5 | 7 | 0 |
| Power Supply 750W | 5 | 6 | 0 |
| Graphics Card RTX | 5 | 3 | 2 |

**Resultado:** la orden no puede autorizarse porque faltan dos tarjetas gráficas. No se deben descontar parcialmente los demás componentes.

## 7. Consistencia entre PostgreSQL, MongoDB y Neo4j

Como arquitectura propuesta, PostgreSQL administra órdenes e inventario, MongoDB conserva documentos y auditoría, y Neo4j representa relaciones entre productos y componentes.

> [!IMPORTANT]
> Un ROLLBACK de PostgreSQL no revierte automáticamente escrituras en MongoDB o Neo4j. Las propiedades ACID locales no implican atomicidad distribuida. Se recomienda Transactional Outbox, consumidores idempotentes y mecanismos de reconciliación o compensación. Un fallo posterior al COMMIT debe tratarse como sincronización pendiente, no como una reversión local automática.

## 8. Matriz de pruebas y criterios de aceptación

| Prueba | Reglas | Escenario | Resultado esperado |
|---|---|---|---|
| CP-01 | RN-01, RN-02 | Producto inexistente o cantidad cero. | Solicitud rechazada. |
| CP-02 | RN-03, RN-15 | BOM incompleta o cíclica. | MRP rechazado. |
| CP-03 | RN-04, RN-05 | Inventario insuficiente. | Sin descuentos ni orden autorizada. |
| CP-04 | RN-06, RN-07, RN-10, RN-13 | Orden válida con existencias suficientes. | Movimientos correctos y COMMIT. |
| CP-05 | RN-09 | Fallo después de registrar la orden y antes del COMMIT. | ROLLBACK de todos los cambios locales. |
| CP-06 | RN-08, RN-11 | Dos solicitudes concurrentes sobre stock limitado. | Sin inventario negativo ni sobreasignación. |
| CP-07 | RN-12 | Reinicio posterior al COMMIT. | Datos confirmados recuperables. |
| CP-08 | RN-14, RN-16 | Fallo de sincronización secundaria. | Pendiente identificable y recuperación sin duplicados. |
| CP-09 | RN-17, RN-18 | Operación rechazada. | Error trazable mediante identificador. |
| CP-10 | RN-19 | Servicio de base de datos no disponible. | Workflow fallido. |
| CP-11 | RN-20 | Prueba automatizada fallida. | Workflow fallido. |

Los casos anteriores son criterios propuestos, no resultados de pruebas ejecutadas. Las pruebas de concurrencia, persistencia y múltiples bases de datos requieren pruebas de integración además de pruebas unitarias.

## 9. Validación mediante GitHub Actions

El workflow descrito para el proyecto realiza las siguientes operaciones:

1. Iniciar PostgreSQL, MongoDB y Neo4j.
2. Esperar la disponibilidad de los servicios.
3. Crear el esquema ERP.
4. Cargar datos semilla.
5. Ejecutar la validación MRP.
6. Ejecutar las pruebas automatizadas.

```bash
pytest
```

## 10. Conclusión

Las reglas de negocio definen cuándo una operación puede ser aceptada, rechazada, revertida o recuperada. Su aplicación permite proteger las existencias, preservar la integridad transaccional y establecer criterios verificables para el funcionamiento del ERP de TechAssembly S.A.
