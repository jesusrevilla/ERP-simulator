# Especificacion Funcional y Tecnica: Modulo de Recibos y Entregas

**Empresa:** TechAssembly S.A.  
**Proyecto:** ERP Simulator  
**Matricula:** 181730  
**Issue:** #223  

---

## 1. Diagrama de Flujo del Proceso

```mermaid
flowchart TD
    subgraph Inbound ["Proceso Inbound (Recepcion)"]
        A1[Llegada de Mercancia con OC] --> A2{RN-01: OC Emitida o Aprobada?}
        A2 -- No --> A3[Bloqueo: Rechazar Recibo]
        A2 -- Si --> A4[Registrar Entrada Parcial o Total]
        A4 --> A5{RN-02: Supera Cantidad Pendiente?}
        A5 -- Si --> A6[Bloqueo por Sobre-recepcion]
        A5 -- No --> A7{RF-05: Mercancia Danada o Faltante?}
        A7 -- Si --> A8[Reportar Incidencia y Excluir Danados]
        A7 -- No --> A9[Confirmar Recibo y Sumar Stock]
        A8 --> A9
    end

    subgraph Outbound ["Proceso Outbound (Entrega)"]
        B1[Solicitud de Despacho con OV] --> B2{RN-03: Stock Disponible >= Solicitado?}
        B2 -- No --> B3[Bloqueo: Stock Insuficiente]
        B2 -- Si --> B4[Descontar Inventario]
        B5[Emitir Guia de Despacho]
        B4 --> B5
    end

    subgraph DataIntegrity ["Integridad de Datos y Transaccionalidad"]
        C1[Bloque Transaccional ACID] --> C2{Falla la Operacion?}
        C2 -- Si --> C3[Ejecutar ROLLBACK]
        C2 -- No --> C4[Ejecutar COMMIT y Auditoria]
    end

    A9 --> C1
    B5 --> C1
```

---

## 2. Requerimientos Funcionales

* **RF-01 (Registro de Recepcion - Inbound):** Permitir registrar entradas fisicas y logicas de mercancia vinculadas directamente a una Orden de Compra (OC) aprobada, soportando entregas parciales o totales.
* **RF-02 (Actualizacion Automatica de Stock):** Incrementar automaticamente el stock disponible en la bodega correspondiente al confirmar un recibo.
* **RF-03 (Registro de Entregas - Outbound):** Procesar salidas de mercancia vinculadas a una Orden de Venta (OV) confirmada, descontando el inventario disponible.
* **RF-04 (Generacion de Documentos de Despacho):** Emitir comprobantes de entrega o guias de despacho con el detalle de productos, cantidades y cliente destino.
* **RF-05 (Control de Discrepancias e Incidencias):** Registrar diferencias durante la recepcion (faltantes, sobrantes o productos danados), excluyendo la mercancia defectuosa del stock vendible y generando un reporte de incidencia.

---

## 3. Reglas de Negocio

* **RN-01 (Validacion de Estado de OC):** Solo se permite recibir mercancia si la Orden de Compra esta en estado *Emitida* o *Aprobada*. Se bloquea si esta en *Borrador*, *Cancelada* o *Cerrada*.
* **RN-02 (Control de Sobre-recepcion):** Bloqueo automatico si la cantidad recibida supera la cantidad pendiente de la OC (salvo un margen de tolerancia parametrizado del +5%).
* **RN-03 (Prevencion de Stock Negativo):** Se prohiben entregas si el stock disponible es menor a la cantidad solicitada en la OV.
* **RN-04 (Inmutabilidad de Documentos Confirmados):** Una vez que un recibo o entrega pasa a estado *Completado*, no puede editarse ni eliminarse. Cualquier correccion posterior requiere una nota de credito o documento de ajuste.

---

## 4. Casos de Uso

### CU-01: Registrar Recepcion de Mercancia (Inbound)
* **Actor Principal:** Almacenista.
* **Precondiciones:** Existe una Orden de Compra en estado *Emitida* o *Aprobada*.
* **Flujo Principal:**
  1. El almacenista escanea la mercancia recibida e ingresa el folio de la OC.
  2. El sistema verifica el estado de la OC (RN-01) y valida que la cantidad no exceda lo pendiente (RN-02).
  3. El almacenista confirma las cantidades en buen estado y reporta incidencias si existen danos (RF-05).
  4. El sistema guarda el recibo como inmutable (RN-04) y suma el stock automaticamente (RF-02).
* **Flujo Alterno:** Si la OC no esta aprobada o la cantidad excede el limite permitido, el sistema bloquea el registro.

### CU-02: Procesar Entrega a Cliente (Outbound)
* **Actor Principal:** Operador de Despacho.
* **Precondiciones:** Existe una Orden de Venta confirmada.
* **Flujo Principal:**
  1. El operador selecciona la OV pendiente de surtir.
  2. El sistema consulta el stock disponible y valida que sea mayor o igual a lo solicitado (RN-03).
  3. El operador confirma el surtido; el sistema descuenta el inventario (RF-03) y emite la guia de despacho (RF-04).
* **Flujo Alterno:** Si el stock es insuficiente, el sistema frena el despacho para evitar inventario negativo.

---

## 5. Indicadores de Desempeno (KPIs)

| KPI | Formula / Metrica | Objetivo |
| :--- | :--- | :--- |
| Exactitud de Inventario (IRA) | `(Stock Fisico / Stock en Sistema) * 100` | $\ge 99.5\%$ |
| Nivel de Servicio (OTIF) | `(Pedidos Entregados Completos y a Tiempo / Total Pedidos) * 100` | $\ge 96\%$ |
| Tiempo de Ciclo de Recepcion | `Hora Confirmacion Recibo - Hora Llegada Proveedor` | $< 30 \text{ min}$ |
| Tasa de Incidencias Inbound | `(Recibos con Danos o Faltantes / Total Recibos) * 100` | $< 2\%$ |

---

## 6. Pruebas Unitarias y Funcionales

### Pruebas Unitarias
* **PU-01:** Validacion de sumatoria exacta en `actualizarStockEntrada(stockActual, cantidadRecibida)`.
* **PU-02:** Verificacion de limites comparando `cantidadRecibida <= cantidadPendienteOC`.
* **PU-03:** Comprobacion del descuento exacto en `procesarSalidaInventario(stockActual, cantidadEntregada)`.
* **PU-04:** Bloqueo de cambios en documentos con estado `Completado`.

### Pruebas Funcionales
* **PF-01 (Inbound):** Ciclo completo de OC aprobada -> Recibo parcial -> Aumento de stock -> Segundo recibo -> Cierre de OC.
* **PF-02 (Outbound):** Ciclo completo de OV confirmada -> Validacion de stock -> Descuento de inventario -> Emision de guia de despacho.
* **PF-03 (Excepciones):** Intento de despacho con stock insuficiente -> Bloqueo en pantalla sin afectar inventario.
* **PF-04 (Incidencias):** Recepcion con unidades danadas -> Exclusion del stock disponible y generacion de alerta.

---

## 7. Integridad de Datos y Relacion con Bases de Datos e IA

### Relacion con Bases de Datos
* **Transaccionalidad ACID:** Uso de bloques `BEGIN TRANSACTION`, `COMMIT` y `ROLLBACK`. Si falla la actualizacion de stock o la emision de la guia, se revierte toda la operacion.
* **Restricciones SQL:** Llaves foraneas (`FK`) hacia `productos`, `bodegas`, `ordenes_compra` y `ordenes_venta`, ademas de restricciones `CHECK (stock_actual >= 0)` y `CHECK (cantidad > 0)`.
* **Auditoria:** Registro obligatorio de `usuario_id`, `fecha_hora_creacion` en formato ISO 8601 y `estado_registro`.

### Relacion con Inteligencia Artificial
* **Deteccion de riesgo de desabasto:** Si `stock_actual - cantidad_ov_pendientes < punto_reorden`, el agente emite una alerta antes del despacho y sugiere una orden de compra.
* **Evaluacion de proveedores:** A partir del historial de eventos `Inbound` e incidencias, el agente identifica proveedores con alto porcentaje de danos o retrasos para sugerir una revision de calidad.