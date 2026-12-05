# Documentación Final — Business Partners
---
Closes #216
---

## 1. Información General

- **Tema del Proyecto:** Gestión Integral de Datos Maestros de Socios de Negocio (Business Partners — `OCRD`) en SAP Business One.
- **Alcance del Proceso:** Ciclo de vida de Clientes (`CardType = 'C'`), Proveedores (`CardType = 'P'`) y Leads (`CardType = 'L'`), incluyendo alta, validación fiscal/crediticia, mantenimiento de direcciones (`CRD1`), contactos (`OCPR`) y cuentas bancarias (`OCRB`), bloqueo/desbloqueo y baja lógica.
- **Objetivo:** Asegurar la unicidad, integridad y trazabilidad de los datos maestros en SAP Business One, reduciendo tiempos de alta, errores de captura y riesgos financieros mediante controles nativos del ERP, consultas/validaciones de base de datos y apoyo de agentes inteligentes.

---

## 2. Actores y Responsabilidades

| Rol / Actor | Responsabilidad Principal en el Proceso |
|---|---|
| **Ventas / Ejecutivos Comerciales** | Solicitan el alta o actualización de Clientes y Leads y reúnen la documentación comercial inicial. |
| **Compras / Abastecimiento** | Solicitan el alta de Proveedores, negocian condiciones comerciales y recaban datos bancarios. |
| **Agente Inteligente (OCR / Validación)** | Extrae datos de documentos adjuntos, verifica similitud de nombres/RFC y señala posibles duplicados o campos faltantes. |
| **Finanzas / Crédito y Cobranza** | Evalúan solvencia, definen límite de crédito (`CreditLine`) y plazos (`GroupNum`), aprueban cambios sensibles y gestionan bloqueos. |
| **Administración de Datos Maestros / TI** | Revisa excepciones, valida reglas del ERP y ejecuta la activación o inactivación definitiva del `CardCode`. |

---

## 3. Reglas de Negocio

- **RN-01 (Nomenclatura de `CardCode`):** Asignación automática mediante series con prefijo `C-` para Clientes, `P-` para Proveedores y `L-` para Leads.
- **RN-02 (Unicidad Fiscal):** Prohibición de registrar dos socios del mismo `CardType` con el mismo identificador fiscal (`LicTradNum`) activo en `OCRD` (salvo excepciones fiscales autorizadas).
- **RN-03 (Control de Duplicidad por Nombre):** Verificación de similitud sobre `CardName` y `CardFName`; coincidencias mayores o iguales al 85% requieren revisión de Datos Maestros.
- **RN-04 (Campos Obligatorios):** Exigencia de `CardName`, `GroupCode`, `LicTradNum`, `Currency`, `GroupNum`, correo electrónico y teléfono antes de guardar.
- **RN-05 (Formato Fiscal):** Validación de longitud y estructura oficial del identificador fiscal (`LicTradNum`) según tipo de contribuyente.
- **RN-06 (Direcciones en `CRD1`):** Dirección fiscal (`AdresType = 'B'`) y de entrega (`AdresType = 'S'`) completas para Clientes; dirección fiscal (`AdresType = 'B'`) para Proveedores.
- **RN-07 (Contacto Principal en `OCPR`):** Registro de al menos una persona de contacto con datos válidos vinculada en `OCRD.CntctPrsn`.
- **RN-08 (Datos Bancarios en `OCRB`):** Exigencia de banco, cuenta y CLABE interbancaria validada para habilitar pagos electrónicos a Proveedores.
- **RN-09 (Alta Inicial sin Crédito):** Los clientes nuevos inician en condición de contado y con `CreditLine = 0` hasta contar con aprobación financiera.
- **RN-10 (Autorización de Crédito):** Asignación o incremento de `CreditLine` o cambios de plazo a crédito pasan por procedimiento de autorización (`OWDD` / `WDD1`).
- **RN-11 (Límite de Crédito en Operaciones):** Bloqueo de documentos comerciales (`ODLN`, `OINV`) cuando `Balance + OrdersBal` más el documento supera `CreditLine`.
- **RN-12 (Segregación de Funciones):** Restricción de permisos para que solo los roles autorizados modifiquen crédito, cuentas bancarias o activen socios.
- **RN-13 (Bloqueo por Morosidad):** Marcado de bloqueo (`frozenFor = 'Y'`) ante cartera vencida fuera de política.
- **RN-14 (Restricción en Inactivos/Bloqueados):** Prohibición de nuevas operaciones en socios con `validFor = 'N'` o `frozenFor = 'Y'`.
- **RN-15 (Baja Lógica):** Prohibición de borrado físico cuando existen movimientos históricos; se aplica inactivación (`validFor = 'N'`) con saldo en cero.
- **RN-16 (Auditoría de Cambios):** Registro histórico de modificaciones en campos críticos mediante `ACRD`.

---

## 4. Casos de Uso

- **CU-01 — Alta de Socio de Negocio:** Recepción documental, extracción asistida por agente, validación de duplicidad, evaluación crediticia (si aplica) y creación del `CardCode` en `OCRD`, `CRD1` y `OCPR`. Incluye validación obligatoria de duplicidad/completitud (`include`) y aprobación financiera condicional (`extend`).
- **CU-02 — Modificación de Límite de Crédito y Condiciones:** Revisión de saldo, historial y cartera del cliente en `OCRD`, aprobación financiera y actualización de `CreditLine` y `GroupNum`.
- **CU-03 — Bloqueo y Desbloqueo de Socio:** Restricción operativa por riesgo, cartera vencida o inconsistencia (`frozenFor = 'Y'`), notificación a áreas involucradas y reactivación tras validación de Finanzas.
- **CU-04 — Actualización de Datos Maestros:** Mantenimiento de direcciones (`CRD1`), contactos (`OCPR`) y cuentas bancarias (`OCRB`) con validación documental y control de cambios sensibles.
- **CU-05 — Inactivación / Baja Lógica:** Verificación de saldos y documentos abiertos y cambio a estatus inactivo (`validFor = 'N'`) preservando el historial.

---

## 5. Diagramas del Proceso

### 5.1 Diagrama BPMN (Flujo de Alta y Validación)

```mermaid
flowchart LR
    subgraph Carril_Comercial ["Ventas / Compras"]
        S1(["Inicio: Solicitud de Alta o Cambio"]) --> T1["Recopilar CSF, Domicilio y Datos Bancarios"]
        T1 --> T2["Enviar Solicitud"]
        T2 --> E1(["Fin: Socio Activo"])
    end

    subgraph Carril_Agente ["Agente Inteligente"]
        T2 -.-> T3["Extraer Datos y Buscar Duplicados"]
        T3 --> G1{"¿Datos válidos y sin duplicado?"}
        G1 -- "No" --> T4["Enviar a Revisión Manual"]
        G1 -- "Sí" --> G2{"¿Solicita crédito?"}
    end

    subgraph Carril_Finanzas ["Finanzas"]
        G2 -- "Sí" --> T5["Evaluar y Aprobar Crédito"]
        G2 -- "No" --> T6["Asignar Contado / Limite 0"]
        T5 --> G3{"¿Aprobado?"}
        G3 -- "No" --> T6
        G3 -- "Sí" --> T7["Definir CreditLine y GroupNum"]
    end

    subgraph Carril_SAP ["SAP Business One / Datos Maestros"]
        T4 --> T8["Validar Reglas y Guardar en OCRD, CRD1, OCPR, OCRB"]
        T6 --> T8
        T7 --> T8
        T8 --> G4{"¿Pasa validaciones?"}
        G4 -- "No" --> T9["Bloquear Registro"]
        G4 -- "Sí" --> T10["Registrar Auditoría en ACRD"]
        T10 --> E1
    end
```
### 5.2 Diagrama de Casos de Uso

```mermaid
flowchart TD
    Vendedor(["Ejecutivo de Ventas / Comprador"])
    Agente(["Agente Inteligente"])
    Finanzas(["Finanzas / Crédito y Cobranza"])
    AdminDM(["Administrador Datos Maestros / TI"])

    subgraph Sistema ["Módulo Socios de Negocio — SAP Business One"]
        UC1(("CU-01: Alta de Socio"))
        UC2(("CU-02: Modificar Crédito"))
        UC3(("CU-03: Bloquear / Desbloquear"))
        UC4(("CU-04: Actualizar Datos Maestros"))
        UC5(("CU-05: Inactivar Socio"))
        SUB1(("SUB-01: Extraer y Validar Duplicidad"))
        SUB2(("SUB-02: Aprobar Condiciones Financieras"))
    end

    Vendedor --> UC1
    Vendedor --> UC4
    Finanzas --> UC2
    Finanzas --> UC3
    Finanzas --> SUB2
    AdminDM --> UC1
    AdminDM --> UC3
    AdminDM --> UC4
    AdminDM --> UC5

    Agente --> SUB1
    SUB1 -.->|"include"| UC1
    SUB1 -.->|"include"| UC4
    SUB2 -.->|"extend: si aplica crédito"| UC1
    SUB2 -.->|"extend"| UC2
```
### 5.3 Diagrama de Flujo de Control Transaccional

```mermaid
flowchart TD
    A(["Operación en SAP Business One"]) --> B{"¿Tipo de operación?"}

    B -- "Alta o Cambio Maestro" --> C{"¿LicTradNum válido y único?"}
    C -- "No" --> D["Bloquear por error fiscal o duplicado"]
    C -- "Sí" --> E{"¿Direcciones CRD1 y contacto OCPR completos?"}
    E -- "No" --> F["Bloquear por datos incompletos"]
    E -- "Sí" --> G{"¿Modifica CreditLine o OCRB?"}
    G -- "Sí" --> H{"¿Aprobación financiera autorizada?"}
    H -- "No" --> I["Disparar Procedimiento de Autorización OWDD"]
    H -- "Sí" --> J["Guardar en OCRD y registrar auditoría en ACRD"]
    G -- "No" --> J

    B -- "Documento Comercial ODLN / OINV" --> K{"¿Socio activo validFor = Y y sin bloqueo frozenFor = N?"}
    K -- "No" --> L["Bloquear por estatus inactivo o congelado"]
    K -- "Sí" --> M{"¿Balance + OrdersBal + Documento <= CreditLine?"}
    M -- "No" --> N["Bloquear por exceso de límite de crédito"]
    M -- "Sí" --> O["Contabilizar documento"]
```
## 6. Indicadores de Desempeño (KPIs)

| KPI | Fórmula | Meta | Fuente de Datos en SAP B1 |
|---|---|---|---|
| **Tiempo de ciclo de alta** | Promedio de (`Fecha_Activación - Fecha_Solicitud`) | Menor o igual a 4 horas | `OCRD` (`CreateDate`, `CreateTS`), `ACRD` y bitácora de solicitud |
| **Tasa de duplicidad** | (`Registros_Duplicados / Total_Socios_Activos`) x 100 | 0% en nuevas altas | `OCRD` (`CardCode`, `CardName`, `CardType`, `LicTradNum`) |
| **Exactitud fiscal y bancaria** | (`Altas_Sin_Errores / Total_Altas_Periodo`) x 100 | Mayor o igual a 99.5% | `OCRD`, `CRD1`, `OCRB` y log de correcciones en `ACRD` |
| **Cumplimiento de límites de crédito** | (`Clientes_Dentro_De_Límite / Total_Clientes_Con_Crédito`) x 100 | 100% | `OCRD` (`CreditLine`, `Balance`, `OrdersBal`, `frozenFor`) |
| **Tiempo de respuesta en crédito** | Promedio de (`Fecha_Dictamen - Fecha_Envío_Finanzas`) | Menor o igual a 2 horas hábiles | `OWDD` y `WDD1` (procedimientos de autorización) |
| **Saneamiento de catálogo activo** | (`Socios_Con_Movimientos_12M / Total_Socios_Activos`) x 100 | Mayor o igual a 90% | `OCRD` (`validFor = 'Y'`) y documentos/asientos (`OINV`, `OPCH`, `JDT1`) |

---

## 7. Relación con Agentes Inteligentes y Base de Datos

### Agentes Inteligentes
- **Extracción documental:** Lectura automática de constancias fiscales, comprobantes de domicilio y carátulas bancarias para prellenar datos y detectar omisiones o formatos inválidos antes de la captura.
- **Detección de duplicidad:** Búsqueda de similitud textual y fonética frente a socios existentes para alertar posibles duplicados antes de emitir un `CardCode`.
- **Soporte a evaluación financiera:** Organización de antecedentes y señales de alerta para acelerar el dictamen de Finanzas, conservando la decisión formal y el control transaccional en el ERP.

### Base de Datos y Consultas Clave
- **Tablas involucradas:** `OCRD` (maestro de socios), `CRD1` (direcciones), `OCPR` (contactos), `OCRB` (cuentas bancarias), `OCRG` (grupos), `ACRD` (historial de auditoría) y `OWDD` / `WDD1` (autorizaciones).
- **Consultas y validaciones requeridas:**
  1. Búsqueda de duplicados por `LicTradNum` y similitud de `CardName` sobre `OCRD`.
  2. Cálculo de exposición crediticia (`Balance + OrdersBal` frente a `CreditLine`) y detección de socios con `frozenFor = 'Y'` o `validFor = 'N'`.
  3. Identificación de socios activos (`validFor = 'Y'`) sin transacciones en los últimos 12 meses para depuración/inactivación lógica.
  4. Validaciones en `SBO_SP_TransactionNotification` para impedir registros duplicados, incompletos o fuera de política.

---

## 8. Evidencias y Casos de Prueba Funcionales

| ID Caso | Escenario de Prueba | Entrada / Condición | Resultado Esperado | Estado |
|---|---|---|---|---|
| **CP-01** | Alta válida de Cliente de contado | CSF válida, `CRD1` fiscal/entrega y `OCPR` completos, sin duplicados | Se crea `CardCode` (`C-...`) en `OCRD` con `CreditLine = 0` | Pendiente de ejecución |
| **CP-02** | Bloqueo por RFC duplicado | Intento de alta con `LicTradNum` ya existente en `OCRD` (`CardType` igual) | Transacción bloqueada por regla de unicidad y agente/ERP | Pendiente de ejecución |
| **CP-03** | Bloqueo por datos incompletos | Alta de socio sin dirección fiscal o sin contacto principal | Transacción rechazada por regla de completitud | Pendiente de ejecución |
| **CP-04** | Exceso de límite de crédito | Emisión de entrega/factura donde `Balance + OrdersBal + Monto > CreditLine` | Documento bloqueado hasta regularización o autorización | Pendiente de ejecución |
| **CP-05** | Baja lógica de socio con historial | Inactivación de socio con documentos pasados y `Balance = 0` | `validFor` cambia a `'N'` conservando historial y bloqueando nuevas operaciones | Pendiente de ejecución |
