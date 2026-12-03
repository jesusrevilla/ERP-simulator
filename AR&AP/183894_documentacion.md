# Entrega Final — Matrícula 183894
**Componente:** Esquema Relacional Transaccional de Cuentas por Cobrar (A/R), Catálogos Maestros y Control de Crédito  
**Agente soportado:** Agente de Riesgo Crediticio y Cobranza

## 1. Resumen y Relación con el Proyecto
Este componente completa el ciclo transaccional de Cuentas por Cobrar (`pedidos_venta`, `pedido_linea`, `facturas_cliente`, `factura_cliente_linea`, `cobros`, `cobro_aplicacion`, `notas_credito_cliente`) integrado con el catálogo de `clientes`, e incorpora reglas de control de crédito, vistas analíticas y una consulta Cypher para detectar clientes con múltiples facturas vencidas.

El **Agente de Riesgo Crediticio y Cobranza** utiliza estas estructuras para:
- Evaluar si un cliente puede recibir crédito o si su saldo se aproxima/excede su límite.
- Priorizar acciones de cobranza según antigüedad de saldos (`vigente`, `1-30`, `31-60`, `+60` días) y cobranza semanal proyectada.
- Detectar patrones de morosidad reiterada mediante múltiples facturas vencidas en el grafo.

## 2. Entidades, Relaciones y Restricciones
- **Relaciones:** `clientes` (1:N) `pedidos_venta`, `pedidos_venta` (1:N) `pedido_linea`, `clientes` (1:N) `facturas_cliente`, `pedidos_venta` (1:N) `facturas_cliente`, `facturas_cliente` (1:N) `factura_cliente_linea`, `cobros` y `facturas_cliente` relacionadas vía `cobro_aplicacion`, y `notas_credito_cliente` vinculada a `clientes` y `facturas_cliente`.
- **Integridad:** Llaves primarias (`SERIAL`), folios únicos (`UNIQUE`), `ON DELETE RESTRICT` en llaves foráneas, `NUMERIC(12,2)` en importes y restricciones `CHECK` en montos, cantidades, fechas y estatus (`'A'`, `'C'`, `'X'`).
- **Control de crédito y cobranza:** Bloqueo de operaciones para clientes con estatus distinto a `'A'`, validación de `limite_credito` y validación de montos aplicados en `cobro_aplicacion` con bloqueo `FOR UPDATE`.

## 3. Vistas Analíticas y Consulta Cypher
- `vw_183894_antiguedad_saldos_cliente`
- `vw_183894_clientes_riesgo_credito`
- `vw_183894_cobranza_proyectada_semanal`
- Consulta Cypher en `AR&AP/183894_riesgo_crediticio.cypher` para clientes con `>= 2` facturas vencidas.

## 4. Pruebas y Evidencias
Las pruebas funcionales y de rechazo por reglas de negocio se encuentran en `AR&AP/183894_pruebas_ar.sql` y las capturas de ejecución en `AR&AP/evidencias_183894/`.
