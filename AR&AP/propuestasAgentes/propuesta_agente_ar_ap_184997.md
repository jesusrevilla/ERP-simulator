# Propuesta de Agente Inteligente: TreasuryShield AR/AP (Matrícula 184997)

## 1. Visión General
**TreasuryShield AR/AP** es un agente inteligente basado en grafos de conocimiento diseñado para fortalecer la tesorería y el control de cartera dentro del módulo de Cuentas por Cobrar (**A/R**) y Cuentas por Pagar (**A/P**) del proyecto `ERP-simulator`.

Mientras que las validaciones relacionales convencionales revisan tablas de forma aislada, este agente modela cuentas bancarias, transferencias SPEI, pagos, facturas y jerarquías corporativas en **Neo4j**, utilizando consultas **Cypher** y lógica en **Python** para ejecutar auditorías financieras automatizadas.

## 2. Alcance y Reglas de Negocio
El agente cubre cuatro controles críticos complementarios al ecosistema existente del módulo `AR&AP`:

1. **Conciliación Bancaria Automatizada (SPEI vs ERP):** Cruza los movimientos reales del estado de cuenta bancario contra los cobros (`CobroAR`) y pagos (`PagoAP`) registrados en el ERP, detectando partidas bancarias sin respaldo documental y diferencias en montos.
2. **Prevención de Fraude y Pagos Duplicados en A/P:**
   * Detecta pares de pagos al mismo proveedor con montos idénticos dentro de una ventana configurable de 5 días.
   * Identifica cuentas bancarias (`CLABE`) compartidas entre dos o más proveedores con distinto RFC (indicador de conflicto de interés o proveedor fantasma).
3. **Antigüedad de Saldos (*Aging*), Escalamiento (*Dunning*) y Reserva Incobrable en A/R:** Clasifica las facturas abiertas vencidas en 4 rangos (`01-30`, `31-60`, `61-90` y `+90` días), asigna la acción escalonada de cobranza correspondiente y calcula la provisión estimada de cartera incobrable.
4. **Control de Exposición por Grupo Corporativo:** Agrega los saldos abiertos de clientes jurídicamente distintos que pertenecen a un mismo grupo corporativo, alertando cuando el riesgo consolidado supera el límite grupal autorizado.

## 3. Arquitectura y Modelo de Grafo (Neo4j)

```mermaid
flowchart TD
    A["Ingesta de Datos AR/AP y Movimientos Bancarios"] --> B["Construccion de Grafo Financiero en Neo4j"]
    B --> C{"Motor de Auditoria Cypher"}
    C --> D["Regla 1: Conciliacion Bancaria SPEI"]
    C --> E["Regla 2: Pagos Duplicados y CLABE Compartida"]
    C --> F["Regla 3: Aging, Dunning y Reserva Incobrable"]
    C --> G["Regla 4: Exposicion por Grupo Corporativo"]
    D --> H["Generacion de Alertas y Evidencia JSON"]
    E --> H
    F --> H
    G --> H
