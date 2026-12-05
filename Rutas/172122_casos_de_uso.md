# Casos de Uso – Hojas de Ruta (Rutas) · 172122

Módulo de Hojas de Ruta del MRP. Los casos de uso se derivan de los requerimientos funcionales (RF-01 a RF-16) y de las reglas de negocio (RN-01 a RN-18). El control de acceso por rol (RF-10) es transversal: cada usuario solo ve las acciones que su rol permite.

## 1. Actores

| Actor | Descripción |
|---|---|
| Ingeniero de procesos (Creador) | Crea y modifica hojas de ruta y las envía a revisión |
| Jefe de producción (Aprobador) | Revisa, libera o rechaza hojas; bloquea u obsoleta hojas liberadas |
| Planeación de la producción | Crea órdenes de producción y consulta tiempos |
| Usuario de Consulta | Acceso de solo lectura |
| Finanzas / Costos | Consulta la estimación de costo (usuarios autorizados) |
| Sistema MRP | Valida reglas, asigna números, calcula tiempos y registra el historial |

## 2. Diagrama de casos de uso

```mermaid
flowchart LR
  CRE(["Ingeniero de procesos<br/>(Creador)"])
  APR(["Jefe de producción<br/>(Aprobador)"])
  PLA(["Planeación de<br/>la producción"])
  CON(["Usuario de<br/>Consulta"])
  FIN(["Finanzas / Costos"])

  subgraph SIS["ERP – Módulo de Hojas de Ruta (MRP)"]
    CU01(["CU-01 Crear hoja de ruta"])
    CU02(["CU-02 Gestionar operaciones"])
    CU03(["CU-03 Asignar a materiales y lotes"])
    CU04(["CU-04 Calcular tiempo total"])
    CU05(["CU-05 Enviar a revisión"])
    CU06(["CU-06 Liberar o rechazar hoja"])
    CU07(["CU-07 Crear nueva versión"])
    CU08(["CU-08 Consultar historial"])
    CU09(["CU-09 Seleccionar hoja en la orden"])
    CU10(["CU-10 Buscar hojas de ruta"])
    CU11(["CU-11 Bloquear u obsoletar hoja"])
    CU12(["CU-12 Copiar hoja de ruta"])
    CU13(["CU-13 Asignar componentes"])
    CU14(["CU-14 Exportar a PDF o Excel"])
    CU15(["CU-15 Estimar costo (Baja)"])
    CU16(["CU-16 Rutas alternativas (Baja)"])
  end

  CRE --- CU01
  CRE --- CU02
  CRE --- CU03
  CRE --- CU05
  CRE --- CU07
  CRE --- CU12
  CRE --- CU13
  CRE --- CU16
  APR --- CU06
  APR --- CU11
  PLA --- CU09
  PLA --- CU04
  PLA --- CU10
  CON --- CU08
  CON --- CU10
  CON --- CU14
  FIN --- CU15
  APR --- CU08
  CRE --- CU08

  CU09 -.->|"incluye"| CU04
  CU15 -.->|"incluye"| CU04
  CU05 -.->|"extiende a"| CU06
  CU12 -.->|"incluye"| CU01
```

## 3. Resumen de casos de uso

| ID | Caso de uso | Actor principal | RF | Reglas | Prioridad |
|---|---|---|---|---|---|
| CU-01 | Crear hoja de ruta | Creador | RF-01 | RN-01 a RN-05 | Alta |
| CU-02 | Gestionar operaciones (agregar, ordenar, eliminar) | Creador | RF-02 | RN-06 a RN-08 | Alta |
| CU-03 | Asignar hoja a materiales y rango de lote | Creador | RF-03 | RN-09, RN-10 | Alta |
| CU-04 | Calcular tiempo total de fabricación | Planeación | RF-04 | RN-18 | Alta |
| CU-05 | Enviar hoja a revisión | Creador | RF-05 | RN-11 | Alta |
| CU-06 | Liberar o rechazar hoja | Aprobador | RF-05 | RN-12 | Alta |
| CU-07 | Crear nueva versión de una hoja liberada | Creador | RF-06 | RN-13, RN-15 | Alta |
| CU-08 | Consultar historial de cambios | Consulta, Creador, Aprobador | RF-07 | RN-16 | Alta |
| CU-09 | Seleccionar hoja al crear una orden de producción | Planeación | RF-08 | RN-14, RN-15 | Alta |
| CU-10 | Buscar hojas por material, centro de trabajo o estatus | Planeación, Consulta | RF-09 | – | Alta |
| CU-11 | Bloquear u obsoletar hoja indicando el motivo | Aprobador | RF-11 | RN-16, RN-17 | Media |
| CU-12 | Copiar una hoja existente como base | Creador | RF-12 | RN-01 | Media |
| CU-13 | Asignar componentes a la operación donde se consumen | Creador | RF-13 | – | Media |
| CU-14 | Imprimir o exportar la hoja a PDF o Excel | Consulta, Creador, Aprobador | RF-14 | – | Media |
| CU-15 | Estimar costo de fabricación a partir de los tiempos | Finanzas | RF-15 | – | Baja |
| CU-16 | Definir rutas alternativas | Creador | RF-16 | – | Baja |

## 4. Especificación de los casos de uso principales

### CU-01 Crear hoja de ruta

| Campo | Descripción |
|---|---|
| Actor | Ingeniero de procesos (Creador) |
| Precondición | Usuario con rol Creador |
| Flujo principal | 1. El creador captura material, descripción, unidad, cantidad base, rango de lote (mínimo y máximo) y vigencia. 2. El sistema valida los datos. 3. El sistema asigna un número único. 4. La hoja se guarda en estatus Borrador. |
| Flujos alternos | Faltan datos obligatorios: "Faltan datos obligatorios: [lista]". Cantidad base menor o igual a 0: "La cantidad base debe ser mayor que 0". Lote mínimo mayor al máximo: "El lote mínimo no puede ser mayor al máximo". Fecha final anterior a la inicial: "La fecha final es anterior a la inicial". En todos los casos no se guarda. |
| Postcondición | Hoja en Borrador con número asignado por el sistema y registro en el historial |

### CU-05 Enviar hoja a revisión

| Campo | Descripción |
|---|---|
| Actor | Creador |
| Precondición | Hoja en Borrador |
| Flujo principal | 1. El creador solicita enviar la hoja a revisión. 2. El sistema verifica que tenga al menos una operación. 3. El estatus cambia a En revisión. |
| Flujos alternos | Sin operaciones: "Agregue al menos una operación". La hoja permanece en Borrador. |
| Postcondición | Hoja En revisión y evento registrado en el historial |

### CU-06 Liberar o rechazar hoja

| Campo | Descripción |
|---|---|
| Actor | Jefe de producción (Aprobador) |
| Precondición | Hoja En revisión; el aprobador no creó ni modificó la hoja |
| Flujo principal | 1. El aprobador revisa la hoja. 2. Decide liberarla. 3. El sistema verifica que sea una persona distinta a quien la creó o modificó. 4. El estatus cambia a Liberada. |
| Flujos alternos | Rechazo: la hoja regresa a Borrador. Mismo usuario que creó o modificó: "No puede liberar una hoja que usted modificó". |
| Postcondición | Hoja Liberada (disponible para planeación y órdenes) o de vuelta en Borrador; evento en el historial |

### CU-07 Crear nueva versión

| Campo | Descripción |
|---|---|
| Actor | Creador |
| Precondición | Hoja en estatus Liberada |
| Flujo principal | 1. El creador intenta modificar la hoja. 2. El sistema indica que una hoja liberada no se edita directamente. 3. El creador solicita una nueva versión. 4. El sistema crea la versión siguiente en Borrador. 5. La versión anterior queda en el historial. |
| Flujos alternos | El creador cancela: la hoja liberada no cambia. |
| Postcondición | Nueva versión en Borrador; las órdenes existentes conservan su copia de la versión original (RN-15) |

### CU-09 Seleccionar hoja en la orden de producción

| Campo | Descripción |
|---|---|
| Actor | Planeación de la producción |
| Precondición | Orden de producción en creación con material y cantidad |
| Flujo principal | 1. Planeación captura material y cantidad. 2. El sistema busca la hoja Liberada y vigente cuyo rango de lote incluye la cantidad. 3. El sistema copia la hoja a la orden. 4. El sistema calcula el tiempo total (CU-04). |
| Flujos alternos | No existe hoja: "No existe hoja liberada para [material]". Hojas Bloqueadas u Obsoletas nunca se seleccionan. |
| Postcondición | Orden con su propia copia de la hoja y tiempo total calculado |

### CU-11 Bloquear u obsoletar hoja

| Campo | Descripción |
|---|---|
| Actor | Aprobador (usuario autorizado) |
| Precondición | Hoja Liberada |
| Flujo principal | 1. El usuario elige Bloquear u Obsoletar. 2. Indica el motivo. 3. El sistema cambia el estatus y registra el motivo en el historial. 4. La hoja deja de usarse en órdenes nuevas. |
| Flujos alternos | Sin motivo: "Indique el motivo del bloqueo". Intento de eliminar una hoja con historial u órdenes: "No se puede eliminar; márquela obsoleta". |
| Postcondición | Hoja Bloqueada u Obsoleta. Una hoja Bloqueada puede volver a Liberada; una Obsoleta no regresa |
