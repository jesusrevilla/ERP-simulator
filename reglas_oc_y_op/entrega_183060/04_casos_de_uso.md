# Casos de Uso y Segregación de Funciones (RBAC)

## 1. Diagrama de Casos de Uso por Actor

```mermaid
flowchart LR
    subgraph Actores
        COM[Comprador]
        PLN[Planeador de Producción]
        ALM[Almacenista]
        FIN[Finanzas / CxP]
        OPE[Operador de Línea]
    end

    subgraph Sistema_MRP [Módulo MRP - Control RBAC]
        UC1("CU-01: Gestionar Órdenes de Compra Pendientes")
        UC2("CU-02: Planear y Liberar Órdenes de Producción")
        UC3("CU-03: Confirmar Recepción Física de OC")
        UC4("CU-04: Ejecutar Manufactura en Estación")
        UC5("CU-05: Reportar Cierre de OP e Ingreso PT")
        UC6("CU-06: Autorizar Pago de OC Recibida")
    end

    COM --> UC1
    PLN --> UC2
    ALM --> UC3
    OPE --> UC4
    ALM --> UC5
    FIN --> UC6
    FIN -. Consulta Solo Lectura .-> UC3
```

## 2. Especificación de Casos de Uso

* **CU-01 — Gestionar Órdenes de Compra Pendientes**
  * **Actor:** Comprador / Analista de Compras.
  * **Precondición:** Material debajo de `punto_reorden` y `Proveedor` con `activo = true`.
  * **Flujo:** Crea `OC` en estado `Pendiente`, edita cantidades/precios solo mientras siga `Pendiente` o la cancela. No puede aprobar pagos ni modificar inventario.
* **CU-02 — Planear y Liberar Órdenes de Producción**
  * **Actor:** Planeador de Producción.
  * **Precondición:** `ProductoTerminado` con `bom_vigente = true` y stock físico suficiente para todos los componentes del BOM.
  * **Flujo:** Crea `OP` en estado `Planeada` y al cambiarla a `En Proceso`, el sistema transfiere los materiales requeridos a `stock_reservado`. No puede modificar el BOM.
* **CU-03 — Confirmar Recepción Física de OC**
  * **Actor:** Almacenista / Recepcionista de Inventario.
  * **Flujo:** Registra el evento `PO_RECEIVED` en `Muelle-01`. En una misma transacción atómica incrementa `stock_fisico` y cambia el estado de la OC a `Recibida` (o `Parcialmente Recibida`).
* **CU-04 — Ejecutar Manufactura en Estación**
  * **Actor:** Operador de Línea (`Linea-1 / Maquina-A1`).
  * **Precondición:** `OP` en estado `En Proceso`.
  * **Flujo:** Registra el evento `MACHINE_PRODUCTION` con las unidades procesadas en máquina.
* **CU-05 — Reportar Cierre de OP e Ingreso de Producto Terminado**
  * **Actor:** Almacenista.
  * **Flujo:** Registra `WO_COMPLETED` en `Estacion-PT`. Descuenta `stock_reservado` y `stock_fisico` de materias primas, suma `stock_fisico` al producto terminado y marca la OP como `Completada` (inmutable).
* **CU-06 — Autorizar Pago de OC**
  * **Actor:** Finanzas / Cuentas por Pagar.
  * **Precondición:** Estado de la OC estrictamente igual a `Recibida`.
  * **Flujo:** Valida la recepción completa, cambia el estado a `Pagada` y bloquea cualquier edición posterior del documento.
