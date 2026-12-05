# Especificación Funcional y Reglas de Negocio — Gestión de Business Partners

**Matrícula:** 177301  
**Issue vinculado:** `#217` (`[Plan de trabajo] Business Partners - 177301`)  
**Rama de trabajo:** `feature/177301`  
**Tema General:** Proyecto Integrador ERP Inteligente — Gestión Integral de Business Partners

---

### 1. Resumen y Alcance

El presente documento define los requerimientos funcionales, reglas operativas, indicadores de desempeño (KPIs), necesidades de base de datos y capacidades de agentes inteligentes para la **Gestión Integral de Business Partners** (clientes, proveedores y distribuidores) dentro del **ERP Inteligente**.

Su propósito es eliminar la fragmentación de información en hojas de cálculo, correos y archivos sueltos mediante un **repositorio maestro centralizado** con ciclo de vida controlado, validaciones preventivas y trazabilidad completa de crédito, documentos y desempeño.

---

### 2. Actores Involucrados

- **Business Partner** (Cliente / Proveedor / Distribuidor)
- **Ejecutivo Comercial / Comprador**
- **Finanzas y Crédito**
- **Almacén / Logística**
- **Cumplimiento Legal / Calidad**
- **Agente Inteligente de Riesgo y Abastecimiento**
- **Administrador del ERP**

---

### 3. Reglas de Negocio Definidas

- **RN-01 (Unicidad del Expediente):** Ningún Business Partner puede aprobarse ni pasar a estado *Activo* si coincide su identificador fiscal/legal o presenta alta similitud de razón social, contacto o dirección frente a registros existentes en el maestro centralizado sin que se resuelva previamente la posible duplicidad.
- **RN-02 (Completitud y Vigencia Documental):** Un socio de negocio no puede operar como *Activo* si carece de documentación fiscal o legal obligatoria o si alguno de sus documentos requeridos se encuentra vencido.
- **RN-03 (Control Crediticio Basado en Historial Consolidado):** Toda asignación o ajuste de línea de crédito debe evaluar el historial unificado de pagos, antigüedad de saldos, cartera vencida y comportamiento previo; cuando se superen los umbrales definidos, el caso se escala a Finanzas y Crédito.
- **RN-04 (Trazabilidad de Incidencias y Desempeño):** Toda incidencia de entrega, calidad, cobranza o actualización de datos debe registrarse vinculada al identificador único del Business Partner para actualizar su perfil y métricas de desempeño.
- **RN-05 (Bloqueo Preventivo y Escalamiento):** Ante vencimiento documental crítico, riesgo crediticio elevado o caídas relevantes en el desempeño, el ERP restringe operaciones sensibles según el rol del socio y notifica a las áreas responsables.

---

### 4. Indicadores de Desempeño (KPIs)

| KPI | Fórmula | Meta Inicial |
| :--- | :--- | :--- |
| **Tasa de centralización y completitud del maestro** | `(Socios con expediente único y campos/documentos obligatorios completos / Total de socios activos) × 100` | `≥ 95%` |
| **Tiempo de ciclo de alta y consulta** | `Promedio de (Fecha/hora de cierre de alta o consulta − Fecha/hora de solicitud)` | Reducir `≥ 40%` vs. línea base actual |
| **Tasa de duplicidad y error en datos maestros** | `(Registros duplicados o con inconsistencias detectadas / Total de registros en el maestro) × 100` | `< 2%` |
| **Cumplimiento de entregas a tiempo (OTIF)** | `(Entregas completas y a tiempo / Total de entregas programadas) × 100` | `≥ 92%` |
| **Días de cartera vencida y tiempo de evaluación crediticia** | Días promedio de atraso en cuentas por cobrar / Tiempo promedio de dictamen de crédito | Reducir `≥ 25%` días de atraso y `≥ 35%` tiempo de respuesta |

---

### 5. Relación con Inteligencia Artificial

Los agentes inteligentes operan sobre el expediente maestro centralizado para apoyar las decisiones del negocio:

- **Detección preventiva de duplicados e inconsistencias:** Cruza altas y actualizaciones contra el repositorio central antes de guardar o aprobar, alertando sobre posibles duplicados o datos contradictorios.
- **Consolidación automática del perfil del socio:** Agrupa información de pagos, entregas y calidad dentro del perfil único del Business Partner para evitar revisiones manuales dispersas.
- **Alertas tempranas y recomendaciones de decisión:** Genera avisos preventivos por vencimientos documentales, deterioro de desempeño o riesgo crediticio, proponiendo recomendaciones de crédito o abastecimiento y escalando a aprobación humana cuando corresponde.

---

### 6. Relación con Base de Datos

#### Entidades / Tablas principales
- `business_partner`: Identificador único, identificador fiscal/legal, razón social/nombre comercial, rol/tipo (*cliente*, *proveedor*, *distribuidor*) y estado del ciclo de vida.
- `bp_contacto_direccion`: Contactos principales, correos/teléfonos y direcciones vinculadas al socio.
- `bp_documento`: Documentos fiscales, legales y de calidad, fechas de emisión/vigencia y estado de validación.
- `bp_condicion_comercial_credito`: Términos comerciales, límite de crédito, saldo utilizado, días de crédito y estatus crediticio.
- `bp_historial_evento`: Bitácora unificada de pagos, incidencias de entrega/calidad, alertas de IA, cambios de estado y auditoría.

#### Consultas requeridas
- Búsqueda de coincidencias o posibles duplicados por identificador fiscal, razón social o datos clave.
- Consulta integral del expediente de un Business Partner (datos generales, documentos, crédito y métricas de desempeño).
- Listado de socios con documentación vencida o próxima a vencer.
- Identificación de socios con riesgo crediticio, cartera vencida o desempeño por debajo del umbral esperado.


## Diagramas de Proceso BPMN — As-Is y To-Be (Business Partners)

Esta seccion presenta el flujo fragmentado actual (**As-Is**) y el flujo centralizado objetivo (**To-Be**) para la gestión de Business Partners en el ERP Inteligente.

---

### 1. Diagrama As-Is (Flujo Fragmentado Actual)

```mermaid
flowchart TD
    subgraph Solicitante ["Área Solicitante (Comercial / Compras / Otras Áreas)"]
        A([Inicio: Solicitud de alta o actualización de Socio]) --> B[Envía datos y documentos por correo, chat o archivos locales]
    end

    subgraph Registro ["Captura Dispersa sin Fuente Única"]
        B --> C[Analista captura información en hojas de cálculo o módulos aislados]
        C --> D[(Archivos y tablas locales sin sincronización)]
        D --> E[Aparición de duplicados, errores de captura y datos incompletos]
    end

    subgraph Revision ["Validación Manual y Desconectada"]
        E --> F[Finanzas revisa pagos e historial crediticio en múltiples archivos]
        E --> G[Cumplimiento / Calidad valida documentos fiscales y legales manualmente]
        E --> H[Almacén y Compras registran incidencias en notas o tablas separadas]
    end

    subgraph Decision ["Cierre y Operación con Baja Visibilidad"]
        F --> I{¿Información completa y consistente?}
        G --> I
        H --> I
        I -- No --> J[Retrasos, búsquedas manuales y criterios inconsistentes]
        J --> F
        I -- Sí --> K[Aprobación o rechazo tardío sin contexto consolidado]
        K --> L([Fin: Alta/actualización con riesgo operativo y cuellos de botella])
    end

    classDef inicioFin fill:#fef2f2,stroke:#ef4444,stroke-width:2px;
    classDef datos fill:#fffbeb,stroke:#f59e0b,stroke-width:2px;
    classDef alerta fill:#fff1f2,stroke:#e11d48,stroke-width:1.5px;

    class A,L inicioFin;
    class D datos;
    class E,J alerta;
```

---

### 2. Diagrama To-Be (Flujo Centralizado con ERP Inteligente)
```mermaid
flowchart TD
    subgraph Solicitante ["Solicitante (Comercial / Compras / Business Partner)"]
        A([Inicio: Solicitud de alta o actualización]) --> B[Captura estructurada en portal / módulo único del ERP]
    end

    subgraph IA_ERP ["ERP Inteligente + Agentes de IA"]
        B --> C[Agente IA cruza datos contra el maestro central]
        C --> D{¿Posible duplicado o inconsistencia?}
        D -- Sí --> E[Alerta preventiva y solicitud de revisión/fusión]
        E --> B
        D -- No --> F[Validación automática de campos y vigencia documental]
        F --> G{¿Documentación completa y vigente?}
        G -- No --> H[Retención en estado Pendiente y notificación al solicitante]
        H --> B
        G -- Sí --> I[Agente IA consolida historial de pagos, entregas y calidad]
        I --> J[Evalúa reglas de riesgo crediticio y desempeño]
    end

    subgraph Aprobacion ["Finanzas / Cumplimiento / Administración ERP"]
        J --> K{¿Requiere escalamiento humano?}
        K -- Sí --> L[Revisión y dictamen en expediente único]
        L --> M{¿Aprobado?}
        M -- No --> N[Bloqueo / Rechazo trazable con motivo registrado]
        N --> Z([Fin: Solicitud rechazada])
        M -- Sí --> O[Activar o actualizar expediente maestro único]
        K -- No --> O
    end

    subgraph Maestro ["Repositorio Maestro Centralizado"]
        O --> P[(Base de Datos Única de Business Partners)]
        P --> Q[Disponibilidad inmediata para Ventas, Compras, Almacén y Finanzas]
        Q --> R([Fin: Socio activo con trazabilidad y monitoreo continuo])
    end

    classDef inicioFin fill:#ecfdf5,stroke:#10b981,stroke-width:2px;
    classDef ia fill:#eef2ff,stroke:#6366f1,stroke-width:2px;
    classDef maestro fill:#f0fdfa,stroke:#14b8a6,stroke-width:2px;
    classDef bloqueo fill:#fef2f2,stroke:#ef4444,stroke-width:1.5px;

    class A,R inicioFin;
    class C,F,I,J ia;
    class P,Q maestro;
    class N,Z bloqueo;
```
## Flujo de validacion-excepciones

### Diagrama de Flujo — Validación, Consolidación y Manejo de Excepciones

Este flujo detalla cómo el ERP Inteligente y los agentes de IA validan la información, consolidan el historial del socio y gestionan excepciones (duplicados, documentos incompletos/vencidos y alertas de riesgo).

```mermaid
flowchart TD
    Start([Recepción de registro o actualización de Business Partner]) --> V1[Validar estructura de datos y campos obligatorios]
    V1 --> V2{¿Campos obligatorios completos?}
    V2 -- No --> E1[Excepción 1: Devolver a borrador con detalle de campos faltantes]
    E1 --> EndHold([En espera de corrección del solicitante])

    V2 -- Sí --> V3[Agente IA busca coincidencias por identificador fiscal, nombre o similitud]
    V3 --> V4{¿Existe posible duplicado o inconsistencia?}
    V4 -- Sí --> E2[Excepción 2: Marcar alerta de duplicidad y enviar a revisión de datos]
    E2 --> E2A{¿Se confirma duplicado?}
    E2A -- Sí --> E2B[Vincular o fusionar al expediente existente y cancelar alta duplicada]
    E2B --> EndCancel([Fin: Registro duplicado prevenido])
    E2A -- No --> V5[Registrar excepción descartada con justificación y continuar]

    V4 -- No --> V5
    V5 --> V6[Verificar vigencia y completitud de documentos fiscales/legales/calidad]
    V6 --> V7{¿Documentos completos y vigentes?}
    V7 -- No --> E3[Excepción 3: Mantener estado Restringido/Pendiente y alertar vencimiento]
    E3 --> EndHold

    V7 -- Sí --> C1[Agente IA consolida pagos, entregas OTIF, incidencias y crédito]
    C1 --> C2[Calcular nivel de riesgo y verificar reglas RN-03 / RN-05]
    C2 --> C3{¿Excede umbral automático o presenta riesgo?}
    C3 -- Sí --> E4[Excepción 4: Escalar a Finanzas / Cumplimiento para dictamen o bloqueo]
    E4 --> EndReview([Pendiente de resolución humana])
    C3 -- No --> OK[Guardar/actualizar en Repositorio Maestro y registrar en auditoría]
    OK --> EndOK([Fin: Expediente validado y sincronizado])

    classDef exc fill:#fff1f2,stroke:#e11d48,stroke-width:1.5px;
    classDef ia fill:#eef2ff,stroke:#6366f1,stroke-width:2px;
    classDef ok fill:#ecfdf5,stroke:#10b981,stroke-width:2px;

    class E1,E2,E2A,E2B,E3,E4 exc;
    class V3,C1,C2 ia;
    class OK,EndOK ok;

```

---

## Casos de uso

### Casos de Uso — Gestión de Business Partners

A continuación se describen los cuatro casos de uso principales del módulo de Gestión de Business Partners en el ERP Inteligente.

---

#### CU-01: Alta Centralizada de Business Partner

- **Actor principal:** Ejecutivo Comercial / Comprador.
- **Actores secundarios:** Agente Inteligente de Riesgo y Abastecimiento, Cumplimiento Legal / Calidad, Finanzas y Crédito.
- **Precondición:** El usuario cuenta con acceso al módulo de Business Partners del ERP y con los datos/documentos iniciales del socio.
- **Flujo principal:**
  1. El actor inicia el alta seleccionando el rol del socio (cliente, proveedor o distribuidor) y captura los datos generales, fiscales, de contacto y documentos requeridos.
  2. El ERP valida campos obligatorios y vigencia documental.
  3. El Agente Inteligente verifica posibles duplicados o inconsistencias frente al repositorio maestro.
  4. Si aplica, el sistema consolida información crediticia/operativa inicial y enruta a aprobación según las reglas de negocio.
  5. Una vez aprobado, el expediente queda registrado en la base maestra con estado *Activo* y trazabilidad completa.
- **Flujos alternos / excepciones:**
  - Si faltan datos o hay documentos vencidos, el registro queda en estado *Pendiente/Restringido* con notificación al solicitante.
  - Si se detecta posible duplicado, se solicita revisión antes de crear un nuevo registro.

---

#### CU-02: Consulta Integral del Expediente del Socio

- **Actor principal:** Ejecutivo Comercial, Comprador, Finanzas y Crédito, Almacén / Logística o Cumplimiento.
- **Actor secundario:** Agente Inteligente de Riesgo y Abastecimiento.
- **Precondición:** El Business Partner existe en el repositorio maestro centralizado.
- **Flujo principal:**
  1. El actor busca al socio por identificador fiscal, razón social, nombre o rol dentro del ERP.
  2. El sistema consulta la fuente única y despliega el expediente consolidado: datos maestros, contactos/direcciones, estatus documental, condiciones comerciales/crédito e historial de pagos, entregas y calidad.
  3. El Agente Inteligente muestra indicadores resumidos y alertas activas relevantes para el rol que consulta.
- **Flujos alternos / excepciones:**
  - Si no existen coincidencias, el sistema informa el resultado y ofrece iniciar el caso `CU-01` (Alta centralizada).

---

#### CU-03: Evaluación de Riesgo Crediticio y de Desempeño

- **Actor principal:** Finanzas y Crédito / Comprador.
- **Actores secundarios:** Agente Inteligente de Riesgo y Abastecimiento, Almacén / Logística.
- **Precondición:** El socio cuenta con expediente centralizado e historial de operaciones o solicitudes de crédito/abastecimiento.
- **Flujo principal:**
  1. El Agente Inteligente consolida el historial de pagos, cartera vencida, cumplimiento de entregas (OTIF) e incidencias de calidad/operación.
  2. El sistema evalúa las reglas de riesgo y genera un diagnóstico y recomendación (por ejemplo, mantener, ajustar o escalar línea de crédito o evaluar confiabilidad del socio).
  3. El actor revisa el expediente consolidado y la recomendación del agente para emitir un dictamen o aplicar controles/bloqueos cuando corresponda.
  4. El ERP registra la decisión, el responsable y la fecha en el historial del socio.
- **Flujos alternos / excepciones:**
  - Si el historial es insuficiente (socio nuevo), el sistema aplica criterios iniciales y marca seguimiento reforzado en sus primeras operaciones.

---

#### CU-04: Actualización Controlada de Datos y Vigencia Documental

- **Actor principal:** Solicitante (Comercial / Compras / Business Partner) o Administrador del ERP.
- **Actores secundarios:** Agente Inteligente de Riesgo y Abastecimiento, Cumplimiento Legal / Calidad, Finanzas y Crédito.
- **Precondición:** El Business Partner ya está registrado en el maestro centralizado.
- **Flujo principal:**
  1. El actor selecciona el expediente del socio y solicita la actualización de datos generales, contactos, condiciones o renovación de documentos.
  2. El ERP valida formato, obligatoriedad y vigencia de los nuevos documentos, y el Agente Inteligente verifica inconsistencias o posibles duplicidades.
  3. Si el cambio afecta campos críticos, vigencia documental o crédito, se solicita validación o aprobación del área correspondiente.
  4. Una vez validado, el sistema actualiza el expediente maestro y conserva el registro histórico del cambio.
- **Flujos alternos / excepciones:**
  - Si un documento crítico está vencido o no es aprobado, se mantiene o activa la restricción operativa correspondiente hasta su regularización.

---

## Proceso MRP y Socios de Negocio (BPMN)

Este diagrama representa el flujo de interacción entre los **Socios de Negocio**, el **Motor de MRP** y el **Planificador**, basado en la notación BPMN (*Business Process Model and Notation*).

```mermaid
graph TD
    subgraph Planificador ["Rol: Planificador / Usuario"]
        A([Inicio: Definir Pedidos y Previsiones]) --> B[Ejecutar Asistente de MRP]
        G[Revisar Informe de Recomendaciones] --> H{¿Aprobar Recomendaciones?}
        H -- Sí --> I[Convertir Recomendaciones a Órdenes de Compra]
    end

    subgraph MRP ["Rol: Sistema / Motor de MRP"]
        B --> C{¿Socio de Negocio Activo / No Bloqueado?}
        C -- No --> C1[Excluir automáticamente de cálculos de demanda/abastecimiento]
        C -- Sí --> D[Consolidar Demanda Bruta:<br/>- Sales Orders<br/>- Forecasts]
        D --> E[Aplicar Reglas de Negocio de Proveedores:<br/>- Asignar Proveedor Preferente<br/>- Calcular Lead Time y Fechas de Liberación<br/>- Ajustar por Múltiplos y MOQ]
        E --> F[Agrupar Recomendaciones por Proveedor]
        F --> G
        I --> J[Generar Documentos Preliminares / Órdenes de Compra<br/>Heredando precios y acuerdos marco]
    end

    subgraph BPF ["Rol: Socios de Negocio (Proveedores / Clientes)"]
        J --> K([Fin: Envío de Órdenes de Compra al Proveedor])
    end

    classDef planificador stroke:#818cf8,fill:#eef2ff;
    classDef mrp stroke:#2dd4bf,fill:#f0fdfa;
    classDef bpf stroke:#a78bfa,fill:#f5f3ff;
    
    class Planificador planificador;
    class MRP mrp;
    class BPF bpf;
```

---

## JSON en ISA95

```json
{
  "estandar": "ANSI/ISA-95 (IEC 62264)",
  "titulo": "Actividades de Business Partners en ISA-95 (Integración ERP - MRP - MES)",
  "descripcion": "Resumen simplificado de las actividades, reglas y pruebas para la interacción de socios de negocio entre Nivel 4 (ERP) y Nivel 3 (MES).",
  "niveles_isa95": {
    "nivel_4_erp": "Gestión Comercial y Planificación (Ventas, Compras, MRP)",
    "nivel_3_mes": "Ejecución de Planta y Almacén (Producción, Calidad, Inventarios)"
  },
  "socios_de_negocio": [
    {
      "rol": "Cliente (Customer)",
      "actividades": [
        {
          "id": "BP-CUST-01",
          "nombre": "Generación de Demanda (Pedidos y Pronósticos)",
          "descripcion": "Envío de pedidos de venta y pronósticos que alimentan la demanda del MRP.",
          "regla_clave": "Excluir clientes bloqueados o inactivos.",
          "prueba": "Verificar que los pedidos pendientes aparezcan como necesidad en la fecha pactada."
        },
        {
          "id": "BP-CUST-02",
          "nombre": "Especificaciones del Producto y Empaque",
          "descripcion": "Definición de requisitos técnicos y tolerancias de calidad para la fabricación.",
          "regla_clave": "Vincular acuerdos comerciales y precios especiales.",
          "prueba": "Validar que la orden de producción herede las especificaciones del cliente."
        },
        {
          "id": "BP-CUST-03",
          "nombre": "Seguimiento y Trazabilidad",
          "descripcion": "Consulta del estado del pedido y genealogía de lotes.",
          "regla_clave": "Mantener vínculo directo entre pedido del cliente y orden de compra/producción.",
          "prueba": "Comprobar la trazabilidad desde la venta hasta el certificado de calidad final."
        }
      ]
    },
    {
      "rol": "Proveedor (Supplier / Vendor)",
      "actividades": [
        {
          "id": "BP-SUPP-01",
          "nombre": "Configuración de Parámetros de Compra (MRP)",
          "descripcion": "Definición de Lead Time (tiempo de entrega), MOQ (mínimo de compra) y Múltiplos.",
          "regla_clave": "El MRP resta el Lead Time para sugerir la fecha de emisión y ajusta a MOQ/Múltiplos.",
          "prueba": "Si se necesitan 15 unidades y el múltiplo es 50, el MRP debe sugerir 50."
        },
        {
          "id": "BP-SUPP-02",
          "nombre": "Recomendación y Generación de Órdenes de Compra",
          "descripcion": "Agrupación de necesidades por Proveedor Preferente y conversión a Orden de Compra.",
          "regla_clave": "Asignación predeterminada al Proveedor Preferente activo.",
          "prueba": "Verificar que las sugerencias muestren el nombre del Proveedor Preferente."
        },
        {
          "id": "BP-SUPP-03",
          "nombre": "Calidad y Certificados de Análisis (CoA)",
          "descripcion": "Entrega de certificados de calidad para liberar insumos en almacén.",
          "regla_clave": "No consumir material en planta sin la aprobación de calidad (CoA).",
          "prueba": "Confirmar que el sistema bloquee insumos sin certificado liberado."
        }
      ]
    },
    {
      "rol": "Subcontratista / Maquilador (Subcontractor)",
      "actividades": [
        {
          "id": "BP-SUBC-01",
          "nombre": "Procesamiento Externo de Materiales",
          "descripcion": "Envío de materiales a un tercero para ejecutar fases externas de fabricación.",
          "regla_clave": "Validar el inventario en custodia del proveedor antes de liberar la orden.",
          "prueba": "Confirmar la transferencia física de inventario al subcontratista."
        },
        {
          "id": "BP-SUBC-02",
          "nombre": "Reporte de Consumo, Mermas y Retorno",
          "descripcion": "Notificación de insumos consumidos, mermas y reingreso del producto procesado.",
          "regla_clave": "Ajustar mermas obligatoriamente contra la orden de subcontratación.",
          "prueba": "Comprobar el cálculo de rendimiento (yield) y retorno al almacén."
        }
      ]
    },
    {
      "rol": "Socio Logístico (3PL)",
      "actividades": [
        {
          "id": "BP-LOGI-01",
          "nombre": "Despacho y Carga Física",
          "descripcion": "Coordinación de transporte, cartas porte (BOL) y manifiestos de salida.",
          "regla_clave": "El manifiesto debe requerir la liberación previa de Calidad.",
          "prueba": "Verificar la actualización del estado de entrega en el ERP al despachar."
        }
      ]
    }
  ]
}
