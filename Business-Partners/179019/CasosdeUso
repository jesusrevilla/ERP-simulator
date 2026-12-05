# Casos de Uso — Business Partners
---
closes #216
---

## CU-01: Alta de Socio de Negocio (Cliente / Proveedor) con Asistencia de Agente Inteligente y Validación de Duplicidad

- **Actor Principal:** Ejecutivo de Ventas / Comprador.
- **Actores Secundarios:** Agente de Extracción y Validación, Finanzas (Crédito y Cobranza), Administrador de Datos Maestros / TI, SAP Business One (`OCRD`, `CRD1`, `OCPR`).
- **Precondiciones:**
  1. El usuario cuenta con acceso al flujo de solicitud y permisos de lectura/registro en SAP Business One.
  2. Se dispone de la documentación base del socio (Constancia de Situación Fiscal / RFC, comprobante de domicilio y, si aplica, carátula bancaria).
- **Flujo Principal:**
  1. El actor principal carga los documentos del socio (Cliente o Proveedor) y los datos comerciales iniciales.
  2. El agente inteligente extrae los campos clave (razón social, identificador fiscal, domicilio, contacto y datos bancarios) y estructura el borrador.
  3. El sistema verifica en `OCRD` que no exista un socio activo con el mismo identificador fiscal o similitud alta de nombre/razón social.
  4. Si el socio es Cliente y solicita crédito, la solicitud pasa a evaluación de Finanzas para definir límite de crédito (`CreditLine`) y condición de pago (`GroupNum`).
  5. El Administrador de Datos Maestros revisa y confirma el alta en SAP Business One (`OCRD`), asignando el `CardCode` estandarizado, direcciones en `CRD1` y contactos en `OCPR`.
  6. El sistema registra el socio como activo y notifica al solicitante el `CardCode` asignado.
- **Flujos Alternos:**
  - **FA-01 (Posible Duplicado Detectado):** Si se encuentra coincidencia en `OCRD`, se detiene el alta automática y se envía el registro a revisión de Datos Maestros para confirmar si es duplicado o sucursal/razón social distinta.
  - **FA-02 (Datos Fiscales o Documentos Incompletos):** Si falta información obligatoria o el formato fiscal es inválido, el sistema rechaza el envío y solicita la corrección antes de llegar a `OCRD`.
  - **FA-03 (Crédito Rechazado o Condicionado):** Si Finanzas no aprueba el límite solicitado, el socio puede darse de alta de contado (`GroupNum` de contado) o con límite ajustado.
- **Postcondiciones:**
  - Registro creado en `OCRD` (y tablas relacionadas `CRD1`/`OCPR`) con estatus válido y trazabilidad de aprobación.

---

## CU-02: Modificación de Límite de Crédito y Condiciones Comerciales

- **Actor Principal:** Analista de Finanzas / Crédito y Cobranza.
- **Actores Secundarios:** Gerente de Finanzas, SAP Business One (`OCRD`).
- **Precondiciones:**
  1. El Socio de Negocio (`CardCode`) existe en `OCRD` como Cliente.
  2. Se cuenta con historial de comportamiento de pago, antigüedad o estados financieros actualizados.
- **Flujo Principal:**
  1. El analista consulta el expediente del cliente en `OCRD` (saldo actual, saldo en documentos abiertos, historial de cobranza y límite vigente).
  2. El analista propone el nuevo límite de crédito y/o nueva condición de pago.
  3. Si el incremento supera el umbral permitido para el analista, el sistema activa un procedimiento de autorización hacia Gerencia de Finanzas.
  4. Una vez autorizado, se actualiza el registro en `OCRD` y queda asentado en el historial de modificaciones.
- **Flujos Alternos:**
  - **FA-01 (Autorización Denegada):** Si Gerencia rechaza el incremento, se mantiene el límite de crédito anterior y se notifica al analista.
  - **FA-02 (Cliente con Morosidad Crítica):** Si el cliente presenta cartera vencida fuera de política, el sistema bloquea el aumento de crédito y sugiere revisión de cobranza.
- **Postcondiciones:**
  - Límite de crédito y condiciones comerciales actualizadas en `OCRD` y aplicadas en futuras operaciones.

---

## CU-03: Bloqueo y Desbloqueo de Socio de Negocio por Riesgo o Incumplimiento

- **Actor Principal:** Finanzas / Crédito y Cobranza (o regla automática del sistema).
- **Actores Secundarios:** Administrador de Datos Maestros, Ventas / Compras, SAP Business One (`OCRD`).
- **Precondiciones:**
  1. El Socio de Negocio (`CardCode`) está registrado en `OCRD`.
  2. Existe un motivo documentado (exceso de crédito, cartera vencida, inconsistencia fiscal, auditoría o solicitud de suspensión).
- **Flujo Principal:**
  1. Se identifica el motivo de bloqueo (manual por Finanzas/Datos Maestros o disparo automático por regla de crédito/saldo).
  2. Se actualiza el estatus/bloqueo del socio en `OCRD` para impedir nuevas operaciones restringidas (entregas, órdenes o pagos según aplique).
  3. Se notifica a Ventas, Compras y Datos Maestros indicando el `CardCode`, el motivo y las acciones requeridas para regularizar.
  4. Para el desbloqueo, Finanzas valida la regularización (pago, aclaración o validación documental) y aprueba la reactivación en `OCRD`.
- **Flujos Alternos:**
  - **FA-01 (Excepción Temporal Autorizada):** Si se requiere liberar una operación puntual con autorización formal, se registra la excepción aprobada sin alterar permanentemente la política general.
- **Postcondiciones:**
  - Estatus de bloqueo o reactivación reflejado en `OCRD` con registro del motivo y usuario responsable.

---

## CU-04: Actualización de Datos Maestros (Direcciones, Contactos y Cuentas Bancarias)

- **Actor Principal:** Ejecutivo de Ventas / Comprador / Socio de Negocio.
- **Actores Secundarios:** Agente de Validación, Administración de Datos Maestros / Finanzas, SAP Business One (`OCRD`, `CRD1`, `OCPR`, `OCRB`).
- **Precondiciones:**
  1. El Socio de Negocio (`CardCode`) existe en `OCRD`.
  2. Se cuenta con el soporte del cambio (nueva dirección de entrega/facturación, nuevo contacto o nueva cuenta bancaria).
- **Flujo Principal:**
  1. Se solicita la actualización de direcciones (`CRD1`), personas de contacto (`OCPR`) o datos bancarios (`OCRB`).
  2. El sistema valida completitud de campos y coherencia fiscal/bancaria (apoyado por el agente si se adjuntan comprobantes).
  3. Los cambios en datos sensibles (como cuentas bancarias o datos fiscales) pasan por validación de Finanzas / Datos Maestros.
  4. Se actualizan las tablas correspondientes en SAP Business One y se confirma la disponibilidad del cambio.
- **Flujos Alternos:**
  - **FA-01 (Documentación Bancaria o Fiscal Inválida):** Se rechaza la actualización y se solicita documento legible o vigente.
- **Postcondiciones:**
  - Información de direcciones, contactos o cuentas actualizada y consistente en SAP Business One.

---

## CU-05: Inactivación / Baja Lógica de Socio de Negocio

- **Actor Principal:** Administrador de Datos Maestros / Finanzas.
- **Actores Secundarios:** Compras / Ventas, SAP Business One (`OCRD`).
- **Precondiciones:**
  1. El Socio de Negocio (`CardCode`) existe en `OCRD`.
  2. Se verifica que no existan documentos abiertos críticos o saldos pendientes sin resolver (o se gestiona su cierre previo).
- **Flujo Principal:**
  1. Se solicita la inactivación del socio por cese de relación comercial, inactividad prolongada o depuración del catálogo.
  2. El sistema revisa saldos abiertos y movimientos pendientes asociados al `CardCode`.
  3. Se marca el socio como inactivo en `OCRD` en lugar de eliminar físicamente el registro, preservando la integridad histórica.
- **Flujos Alternos:**
  - **FA-01 (Documentos o Saldos Abiertos Pendientes):** Si existen operaciones abiertas que impiden la baja, el sistema avisa para atenderlas o cerrarlas antes de inactivar.
- **Postcondiciones:**
  - Socio marcado como inactivo en `OCRD`, sin posibilidad de nuevas operaciones y conservando su historial intacto.

```mermaid
flowchart TD
    Vendedor([Ejecutivo de Ventas / Comprador])
    Agente([Agente Inteligente])
    Finanzas([Finanzas / Crédito y Cobranza])
    AdminDM([Administrador Datos Maestros / TI])

    subgraph Sistema ["Módulo Socios de Negocio — SAP Business One"]
        UC1((CU-01: Alta de Socio de Negocio))
        UC2((CU-02: Modificar Límite de Crédito))
        UC3((CU-03: Bloquear / Desbloquear Socio))
        UC4((CU-04: Actualizar Direcciones y Bancos))
        UC5((CU-05: Inactivar Socio Baja Lógica))

        SUB1((SUB-01: Extraer Datos y Validar Duplicidad))
        SUB2((SUB-02: Aprobar Condiciones Financieras))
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

    SUB1 -.->|include| UC1
    SUB1 -.->|include| UC4

    SUB2 -.->|extend: Si aplica crédito| UC1
    SUB2 -.->|extend| UC2

    Agente --> SUB1
