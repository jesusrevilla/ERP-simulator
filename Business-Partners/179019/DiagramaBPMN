# Diagrama BPMN — Gestión de Socios de Negocio
---
Closes #216
---

```mermaid
flowchart LR
    subgraph Carril_Comercial ["Piscina: Gestión de Socios de Negocio | Carril: Ventas / Compras"]
        S1((Inicio: Solicitud de Alta/Cambio)) --> T1[Recopilar CSF, Domicilio y Datos Bancarios]
        T1 --> T2[Enviar Solicitud al Flujo de Validación]
        T2 --> E1((Fin: Socio Activo / Notificado))
    end

    subgraph Carril_Agente ["Carril: Agente Inteligente OCR / Duplicidad"]
        T2 -.->|Mensaje / Carga de Datos| T3[Extraer Datos Fiscales y Bancarios]
        T3 --> G1{¿Datos Válidos y Sin Duplicidad >= 85%?}
        G1 -- No --> T4[Rechazar / Enviar a Revisión Manual]
        G1 -- Sí --> G2{¿Solicita Crédito?}
    end

    subgraph Carril_Finanzas ["Carril: Finanzas / Crédito y Cobranza"]
        G2 -- Sí --> T5[Evaluar Crédito y Aprobar Condiciones]
        G2 -- No --> T6[Asignar Contado / Límite $0]
        T5 --> G3{¿Aprobado?}
        G3 -- No --> T6
        G3 -- Sí --> T7[Registrar CreditLine y GroupNum]
    end

    subgraph Carril_SAP ["Carril: SAP Business One / Datos Maestros"]
        T4 --> T8[Resolver Excepción en OCRD]
        T6 --> T8
        T7 --> T8
        T8 --> G4{¿Pasa TransactionNotification?}
        G4 -- No --> T9[Bloquear Registro y Notificar Error]
        G4 -- Sí --> T10[Crear CardCode en OCRD, CRD1, OCPR, OCRB]
        T10 --> T11[Registrar Auditoría en ACRD]
        T11 --> E1
    end
```
