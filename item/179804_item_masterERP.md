# Documentación Funcional ERP: Gestión del Item Master (Datos Maestros de Artículos)

**Matrícula:** 179804  
**Materia:** Sistemas ERP  
**Proyecto:** ERP Simulator  
**Proceso Asignado:** Gestión y Optimización del Ciclo de Vida del Item Master  

---

## 1. Descripción General, Problema y Objetivo

### 1.1 Alcance del Proceso
El proceso de **Gestión del Item Master** controla la creación, parametrización logística y financiera, validación, actualización y baja lógica de todos los artículos (materias primas, subensambles, productos terminados y refacciones) dentro del ERP. Su correcta administración alimenta directamente la explosión de materiales (BOM), la planeación de requerimientos (MRP), compras, control de inventarios y valuación contable.

### 1.2 Problema de Negocio Actual
Actualmente, el registro y actualización de los datos maestros carece de estandarización y compuertas de validación previas a la activación del artículo. Esto ocasiona SKUs duplicados, artículos activados sin tiempo de entrega (`Lead Time`) o sin método de aprovisionamiento (`Comprar` vs. `Fabricar`), y niveles de inventario desactualizados, provocando recomendaciones erróneas en el MRP, retrasos en abastecimiento y sobrecostos de almacén.

### 1.3 Objetivo
Estandarizar y optimizar el flujo de gobierno del Item Master para asegurar que cada artículo cuente con datos maestros completos, exactos y validados por cada área responsable antes de operar en transacciones del ERP.

---

## 2. Actores Involucrados y Responsabilidades

* **Ingeniero de Datos Maestros / Administrador ERP:** Verifica unicidad de SKU, controla el ciclo de vida del artículo y ejecuta la activación o baja lógica.
* **Comprador (Abastecimiento):** Define proveedores aprobados, tiempo de entrega (`Lead Time`), cantidad mínima de pedido (`MOQ`) y múltiplos de compra.
* **Planeador de Producción / MRP:** Configura el método de aprovisionamiento (`Comprar` o `Fabricar`), políticas de loteo y listas de materiales asociadas.
* **Jefe de Almacén:** Establece unidades de medida de almacenamiento, stock mínimo, punto de reorden y stock máximo.
* **Analista de Costos / Finanzas:** Asigna el costo estándar, moneda y grupo de cuentas contables para valuación.

---

## 3. Modelado del Proceso (Diagramas)

### 3.1 Diagrama de Flujo Actual (As-Is)

~~~mermaid
flowchart TD
    A[Área Solicitante envía correo] --> B[Admin ERP captura SKU manualmente]
    B --> C[Activación inmediata sin validaciones]
    C --> D{¿Datos completos?}
    D -- No --> E[Corrección reactiva tras falla en MRP o Compras]
    D -- Sí --> F[Operación normal]
    E --> F
~~~

### 3.2 Diagrama de Flujo Optimizado con Compuertas (To-Be)

~~~mermaid
flowchart TD
    A[Inicio: Solicitud de Alta de Artículo] --> B[Estado: BORRADOR - Captura Datos Generales]
    B --> C{¿SKU o Descripción duplicada?}
    C -- Sí --> D[Alerta de Duplicidad - Bloquear Alta]
    C -- No --> E[Estado: EN REVISIÓN FUNCIONAL]
    E --> F[Compras: Proveedor, Lead Time, Mínimo y Múltiplo]
    E --> G[Almacén/Prod: Comprar/Fabricar, Stock Min/Max]
    E --> H[Finanzas: Costo Estándar y Cuenta Contable]
    F & G & H --> I{¿Todas las vistas validadas?}
    I -- No --> J[Devolver a área pendiente]
    J --> E
    I -- Sí --> K[Estado: ACTIVO - Disponible para MRP y Transacciones]
~~~

### 3.3 Diagrama de Secuencia Interdepartamental (BPMN)

~~~mermaid
sequenceDiagram
    actor Solicitante
    participant ERP as Sistema ERP (Item Master)
    participant Compras
    participant Almacen as Almacén / Producción
    participant Finanzas

    Solicitante->>ERP: Registra solicitud de nuevo SKU (Estado: Borrador)
    ERP->>ERP: Valida unicidad de código y descripción
    ERP->>Compras: Notifica captura de parámetros de abastecimiento
    Compras-->>ERP: Registra Lead Time, MOQ y Proveedor
    ERP->>Almacen: Notifica parámetros logísticos y MRP
    Almacen-->>ERP: Define Comprar/Fabricar, Stock Mín/Máx y Punto de Reorden
    ERP->>Finanzas: Notifica valuación
    Finanzas-->>ERP: Asigna Costo Estándar y Grupo Contable
    ERP->>ERP: Ejecuta validación integral de reglas de negocio
    ERP-->>Solicitante: Artículo cambia a estado ACTIVO
~~~

---

## 4. Casos de Uso

### CU-01: Alta y Activación de Artículo en Item Master
* **Actor Principal:** Ingeniero de Datos Maestros / Administrador ERP.
* **Actores Secundarios:** Comprador, Planeador MRP, Analista de Costos.
* **Precondiciones:** El usuario cuenta con permisos de creación de datos maestros; existe el catálogo de unidades de medida y categorías.
* **Flujo Principal:**
  1. El actor inicia la creación del artículo ingresando SKU, descripción corta/larga, categoría y unidad de medida base.
  2. El sistema verifica que no exista un SKU idéntico o con descripción duplicada.
  3. El artículo se guarda en estado `BORRADOR` y pasa a `EN REVISIÓN`.
  4. Cada área funcional completa sus atributos obligatorios (aprovisionamiento, tiempos de entrega, niveles de stock y costo estándar).
  5. El sistema valida las reglas de negocio (`RN-01` a `RN-05`).
  6. El artículo cambia a estado `ACTIVO`.
* **Postcondiciones:** El artículo queda habilitado para usarse en listas de materiales (BOM), órdenes de compra, órdenes de venta y corridas de MRP.

### CU-02: Modificación de Parámetros Logísticos (Lead Time / Lotes)
* **Actor Principal:** Comprador / Planeador de Producción.
* **Precondiciones:** El artículo existe en estado `ACTIVO`.
* **Flujo Principal:**
  1. El actor consulta el artículo por SKU.
  2. Modifica el tiempo de entrega (`lead_time_days`), cantidad mínima de pedido (`min_order_qty`) o múltiplo (`order_multiple`).
  3. El sistema valida que los valores sean enteros positivos y que `stock_maximo > stock_minimo`.
  4. El sistema registra el cambio en la bitácora de auditoría (usuario, fecha, valor anterior y valor nuevo).
* **Postcondiciones:** La siguiente ejecución del MRP utiliza los parámetros actualizados.

### CU-03: Baja Lógica (Obsolescencia de Artículo)
* **Actor Principal:** Administrador ERP.
* **Precondiciones:** El artículo no debe tener órdenes de compra abiertas, órdenes de producción activas ni inventario físico disponible mayor a cero.
* **Flujo Principal:**
  1. El actor solicita cambiar el estatus del artículo a `OBSOLETO`.
  2. El sistema verifica existencia en almacén y documentos abiertos.
  3. Si no hay compromisos pendientes, el sistema bloquea el artículo para futuras compras o ventas manteniendo su historial.
* **Postcondiciones:** El artículo queda inactivo para nuevas operaciones.

---

## 5. Reglas de Negocio e Indicadores (KPIs)

### 5.1 Reglas de Negocio Operativas

| ID | Nombre de la Regla | Condición (SI...) | Acción / Resultado (ENTONCES...) |
| :--- | :--- | :--- | :--- |
| **RN-01** | **Unicidad de SKU** | Se intenta registrar un SKU ya existente o con descripción idéntica dentro de la misma categoría. | El ERP bloquea la creación y muestra el SKU existente para evitar duplicados. |
| **RN-02** | **Completitud para Activación** | Un artículo tiene `costo_estandar <= 0`, `unidad_medida` nula o falta el método de aprovisionamiento. | Se prohíbe el cambio de estado a `ACTIVO`; permanece en `BORRADOR` o `EN REVISIÓN`. |
| **RN-03** | **Coherencia de Niveles de Stock** | Se configura `stock_maximo <= stock_minimo` o `punto_reorden < stock_minimo`. | El sistema rechaza la parametrización y exige corregir los umbrales de inventario. |
| **RN-04** | **Validación de Aprovisionamiento** | El método de aprovisionamiento es `COMPRAR` y no tiene proveedor principal ni `lead_time_days > 0`. | El artículo no puede incluirse en recomendaciones automáticas de compra del MRP. |
| **RN-05** | **Restricción de Obsolescencia** | Se intenta marcar como `OBSOLETO` un artículo con `stock_actual > 0` u órdenes abiertas. | Se bloquea la baja y se notifica la necesidad de liquidar stock o cerrar documentos. |

### 5.2 Indicadores de Desempeño (KPIs)

| KPI | Fórmula de Cálculo | Frecuencia | Meta Objetivo |
| :--- | :--- | :--- | :--- |
| **Exactitud del Item Master** | `(Artículos activos sin errores de parámetros / Total de artículos activos) * 100` | Mensual | >= 98% |
| **Tiempo de Ciclo de Alta** | `Promedio(Fecha_Activación - Fecha_Solicitud)` en horas hábiles | Semanal | <= 24 horas |
| **Tasa de Prevención de Duplicados** | `(Solicitudes duplicadas bloqueadas / Total de solicitudes de alta) * 100` | Mensual | Detección total |
| **Confiabilidad de Parámetros MRP** | `(Recomendaciones MRP ejecutadas sin ajuste manual de lote/LT / Total recomendaciones) * 100` | Quincenal | >= 95% |

---

## 6. Relación con Otras Materias

### 6.1 Requerimientos para Bases de Datos
* **Entidad Principal:** `item_master`
* **Atributos requeridos:** `item_id` (PK), `sku` (UNIQUE), `descripcion`, `categoria`, `unidad_medida`, `metodo_aprovisionamiento` (`COMPRAR` | `FABRICAR`), `lead_time_dias`, `cantidad_minima_pedido`, `multiplo_pedido`, `stock_minimo`, `punto_reorden`, `stock_maximo`, `costo_estandar`, `estatus` (`BORRADOR` | `REVISION` | `ACTIVO` | `OBSOLETO`), `fecha_creacion`, `ultima_modificacion`.
* **Consultas clave requeridas:**
  1. Listado de artículos activos con campos críticos nulos o en cero (auditoría de calidad).
  2. Artículos cuyo inventario disponible sea menor o igual a su `punto_reorden`.
  3. Búsqueda de similitud de texto en `descripcion` para alertas de duplicidad.

### 6.2 Requerimientos para Inteligencia Artificial
* **Automatización de decisiones:**
  1. **Detección semántica de duplicados:** Comparar nuevas solicitudes contra el catálogo existente antes de asignar un nuevo SKU.
  2. **Ajuste dinámico de Lead Time y Punto de Reorden:** Analizar desviaciones reales entre el tiempo de entrega prometido por proveedores y el real recibido para sugerir actualizaciones automáticas en el Item Master.

---

## 7. Prueba Funcional: Validación de Parámetros Maestros del Artículo y MRP

### 7.1 Objetivo de la Prueba
Verificar que el ERP respete correctamente la configuración de los Datos Maestros del Artículo (`Item Master`) —específicamente el método de aprovisionamiento (`Comprar` vs. `Fabricar`), la cantidad mínima de pedido, el múltiplo de pedido y el tiempo de entrega (`Lead Time`)— al momento de ejecutar el asistente de Planeación de Requerimientos de Materiales (MRP).

### 7.2 Precondiciones
1. Contar con dos artículos registrados en estado `ACTIVO` dentro del **Item Master**:
   * **Artículo A (`SKU-CMP-001`):** Método de aprovisionamiento = `Comprar`, Cantidad mínima de pedido = `50`, Múltiplo de pedido = `10`, Lead Time = `5 días`, Stock actual = `0`.
   * **Artículo B (`SKU-FAB-001`):** Método de aprovisionamiento = `Fabricar`, Cantidad mínima de pedido = `20`, Múltiplo de pedido = `5`, Lead Time = `3 días`, Stock actual = `0`.
2. No existir órdenes de compra ni órdenes de fabricación abiertas para ninguno de los dos artículos.

### 7.3 Pasos de Ejecución
1. Ingresar al módulo de **Ventas** y registrar un pedido de cliente para el **Artículo A (`SKU-CMP-001`)** por una cantidad de **53 unidades** con fecha de entrega a 10 días.
2. Registrar una demanda para el **Artículo B (`SKU-FAB-001`)** por una cantidad de **22 unidades** con fecha de entrega a 10 días.
3. Abrir el asistente de **Ejecución de MRP**, seleccionar ambos artículos dentro del horizonte de planificación y ejecutar el cálculo.
4. Revisar la ventana de **Recomendaciones de MRP** generadas por el sistema.

### 7.4 Resultado Esperado
* Para el **Artículo A (`SKU-CMP-001`)**, el sistema genera una recomendación de **Solicitud/Orden de Compra** (`Comprar`) por **60 unidades** (cumpliendo el mínimo de 50 y redondeando al siguiente múltiplo de 10 para cubrir las 53 unidades requeridas), programando su inicio 5 días antes de la fecha de entrega.
* Para el **Artículo B (`SKU-FAB-001`)**, el sistema genera una recomendación de **Orden de Fabricación** (`Fabricar`) por **25 unidades** (cumpliendo el mínimo de 20 y redondeando al múltiplo de 5 para cubrir las 22 unidades requeridas), programando su inicio 3 días antes de la fecha de entrega.

### 7.5 Criterios de Aceptación
- [x] El sistema diferencia correctamente entre órdenes de compra y órdenes de fabricación según el atributo maestro del artículo.
- [x] Las cantidades sugeridas cumplen simultáneamente las restricciones de mínimo y múltiplo configuradas en el Item Master.
- [x] Las fechas sugeridas descuentan exactamente los días de `Lead Time` definidos en el maestro de artículos.
