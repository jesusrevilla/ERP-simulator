# Casos de uso | Integridad de las transacciones

![ERP](https://img.shields.io/badge/ERP-MRP-blue) ![Módulo](https://img.shields.io/badge/Módulo-Integridad%20transaccional-green) ![Proyecto](https://img.shields.io/badge/Proyecto-Académico-orange)

> **Empresa:** TechAssembly S.A.  
> **Producto:** Gaming PC  
> **Módulo:** Integridad de las transacciones

## 1. Objetivo

Garantizar que las operaciones de planificación de requerimientos de materiales (MRP), inventario y producción respeten las reglas de negocio, evitando registros inconsistentes y modificaciones parciales dentro de una transacción local.

## 2. Interacciones entre actores y ERP

| Actor | Tipo | Responsabilidad |
|---|---|---|
| Operador de producción | Principal | Solicita la fabricación y consulta el resultado. |
| Responsable de inventario | Principal | Consulta existencias y faltantes. |
| Administrador del ERP | Principal | Consulta errores y resultados de integridad. |
| GitHub Actions | Sistema externo | Ejecuta la validación automatizada del módulo. |

PostgreSQL, MongoDB, Neo4j, MRP y Pytest se consideran recursos o componentes técnicos, no actores humanos del proceso.

## 3. Diagrama de casos de uso

```mermaid
flowchart LR
    P[Operador de producción]
    I[Responsable de inventario]
    A[Administrador del ERP]
    G[GitHub Actions]
    subgraph ERP[ERP - Integridad de las transacciones]
        direction TB
        U1([CU-01 Solicitar producción])
        U2([CU-02 Validar materiales MRP])
        U3([CU-03 Procesar transacción])
        U4([CU-04 Confirmar transacción])
        U5([CU-05 Revertir transacción])
        U6([CU-06 Consultar auditoría])
        U7([CU-07 Ejecutar pruebas])
    end
    P --- U1
    I --- U2
    A --- U6
    G --- U7
    U1 -.->|«include»| U2
    U3 -.->|«extend»: materiales suficientes| U1
    U4 -.->|«extend»: operación válida| U3
    U5 -.->|«extend»: error antes de confirmar| U3
    classDef actor fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    classDef usecase fill:#f0fdf4,stroke:#15803d,color:#14532d
    class P,I,A,G actor
    class U1,U2,U3,U4,U5,U6,U7 usecase
```

**Leyenda:** `include` representa un comportamiento obligatorio; `extend` representa un comportamiento condicionado. Mermaid aproxima la notación UML de casos de uso.

## 4. Especificación de casos de uso

| ID | Caso de uso | Actor iniciador | Precondición | Postcondición |
|---|---|---|---|---|
| CU-01 | Solicitar producción | Operador | Producto registrado | Solicitud aceptada o rechazada |
| CU-02 | Validar materiales MRP | Operador / responsable de inventario | BOM e inventario disponibles | Requerimientos y faltantes calculados |
| CU-03 | Procesar transacción | Operador, mediante ERP | Materiales suficientes | Operación confirmada o revertida |
| CU-04 | Confirmar transacción | Operador, mediante ERP | Validaciones correctas | Cambios locales persistidos |
| CU-05 | Revertir transacción | Operador, mediante ERP | Transacción abierta con error | Cambios locales no confirmados revertidos |
| CU-06 | Consultar auditoría | Administrador | Permisos y registros disponibles | Resultado de operaciones consultado |
| CU-07 | Ejecutar pruebas | GitHub Actions | Servicios y entorno disponibles | Resultado de pruebas registrado |

### CU-01 y CU-02 — Solicitud y validación MRP

**Flujo principal**

1. El operador selecciona Gaming PC e indica la cantidad solicitada.
2. El ERP consulta la lista de materiales (BOM) y las existencias.
3. El MRP calcula los requerimientos y compara las cantidades disponibles.
4. Si hay materiales suficientes, continúa con CU-03.

**Flujo alternativo:** si faltan materiales, el ERP informa los faltantes y no autoriza la orden.

### CU-03, CU-04 y CU-05 — Integridad transaccional

**Flujo principal**

1. El ERP inicia una transacción local en PostgreSQL.
2. Revalida y protege las existencias frente a operaciones concurrentes.
3. Registra la orden y actualiza el inventario.
4. Comprueba restricciones y reglas de negocio.
5. Ejecuta `COMMIT` y confirma la orden.

**Flujo alternativo:** ante un error previo al COMMIT, ejecuta `ROLLBACK`, registra el incidente fuera de la transacción revertida y notifica el rechazo.

### CU-06 — Consulta de auditoría

1. El administrador solicita el historial de operaciones.
2. El ERP verifica sus permisos y consulta los registros disponibles.
3. Presenta el identificador, estado y errores de cada operación.

**Flujo alternativo:** si no hay permisos, deniega el acceso; si el servicio no está disponible, informa el error.

### CU-07 — Validación automatizada

1. GitHub Actions inicia PostgreSQL, MongoDB y Neo4j.
2. Espera la disponibilidad de los servicios.
3. Crea el esquema ERP y carga datos semilla.
4. Ejecuta la validación MRP.
5. Ejecuta `pytest` y registra el resultado.

**Flujo alternativo:** si falla una etapa requerida, el workflow informa el fallo y no se considera exitosa la validación.

## 5. Interacción técnica con las bases de datos

| Tecnología | Responsabilidad propuesta |
|---|---|
| PostgreSQL | Órdenes, inventario, restricciones y transacciones locales. |
| MongoDB | Documentos y registros de auditoría. |
| Neo4j | Relaciones entre productos y componentes. |

> **Importante:** un ROLLBACK de PostgreSQL no revierte cambios en MongoDB ni Neo4j. La consistencia entre motores requiere mecanismos adicionales, como Transactional Outbox, reintentos idempotentes y compensaciones cuando corresponda.

## 6. Reglas de negocio y propiedades ACID

| Regla | Descripción |
|---|---|
| RN-01 | No autorizar órdenes sin materiales suficientes. |
| RN-02 | Impedir existencias negativas. |
| RN-03 | Validar referencias a productos y componentes. |
| RN-04 | Confirmar todos los cambios locales o revertirlos. |
| RN-05 | Mantener trazabilidad de los errores. |
| RN-06 | Evitar conflictos por operaciones concurrentes. |

| Propiedad | Aplicación |
|---|---|
| Atomicidad | COMMIT o ROLLBACK de la transacción local. |
| Consistencia | Cumplimiento de restricciones y reglas de negocio. |
| Aislamiento | Protección frente a modificaciones concurrentes. |
| Durabilidad | Persistencia de cambios confirmados. |

## 7. Escenarios de prueba propuestos

| Escenario | Resultado esperado |
|---|---|
| Materiales suficientes | Orden confirmada y existencias actualizadas. |
| Materiales insuficientes | Orden rechazada sin descontar inventario. |
| Error antes del COMMIT | ROLLBACK sin modificaciones parciales. |
| Solicitudes concurrentes | No se generan existencias negativas. |
| Fallo de sincronización entre motores | Incidente detectable y recuperación según el mecanismo implementado. |

```bash
pytest
```

## 8. Conclusión

Los casos de uso describen cómo interactúan los usuarios y los sistemas externos con el ERP para proteger la integridad de las operaciones de producción. La validación MRP y las pruebas automatizadas permiten comprobar las reglas de negocio y detectar inconsistencias.

> **Alcance:** este documento presenta un modelo propuesto. Los actores, las responsabilidades de las bases de datos, los flujos transaccionales y los escenarios de prueba deben contrastarse con el código fuente antes de considerarlos funcionalidades implementadas.
