# Especificacion Funcional y Tecnica: Gestion de Andenes, Embarques y Logistica Inversa

**Empresa:** TechAssembly S.A.  
**Proyecto:** ERP Simulator  
**Matricula:** 179800  
**Modulo:** Recibos y Entregas (Andenes y Devoluciones)  

---

## 1. Diagramas de Flujo del Proceso (To-Be)

### Subproceso A: Gestion de Andenes y Validacion de Embarques

```mermaid
flowchart TD
    A1[Llegada de Transportista con Cita] --> A2{RN-01: Cita Agendada y Vigente?}
    A2 -- No --> A3[Enviar a Patio de Espera / Reagendar]
    A2 -- Si --> A4[Asignar Anden Disponible (RF-01)]
    A4 --> A5[Carga de Mercancia y Escaneo RFID/Barcode (RF-02)]
    A5 --> A6{RN-02: Escaneo 100% Coincidente con Orden?}
    A6 -- No --> A7[Bloqueo de Salida: Alerta de Discrepancia]
    A6 -- Si --> A8[Confirmar Embarque y Descontar Stock (RF-03)]
    A8 --> A9[Emitir Guia Digital y Liberar Anden]
```

### Subproceso B: Gestion de Devoluciones (Logistica Inversa)

```mermaid
flowchart TD
    B1[Solicitud de Devolucion de Cliente] --> B2{RN-03: Factura Original Valida y En Garantia?}
    B2 -- No --> B3[Rechazar Devolucion / Fuera de Politica]
    B2 -- Si --> B4[Generar Folio RMA Digital (RF-04)]
    B4 --> B5[Recepcion Fisica y Clasificacion Inicial (RF-05)]
    B5 --> B6{Estado del Producto Devuelto?}
    B6 -- Apto para Reventa --> B7[Reingresar a Stock Disponible]
    B6 -- Requiere Revision --> B8[Enviar a Cuarentena / Inspeccion Calidad]
    B6 -- Danado / Merma --> B9[Registrar Baja / Merma]
    B7 --> B10[Emitir Nota de Credito o Reposicion (RF-06)]
    B8 --> B10
    B9 --> B10
```

---

## 2. Requerimientos Funcionales

### Subproceso A: Andenes y Embarques
* **RF-01 (Agendamiento y Asignacion de Andenes):** Permitir reservar horarios de carga/descarga y asignar muelles disponibles de forma automatica segun prioridad y volumen del transporte.
* **RF-02 (Validacion de Embarques por Escaneo):** Validar mediante lectura de codigos de barras o RFID cada bulto cargado contra la orden de entrega antes de autorizar la salida del camion.
* **RF-03 (Cierre Digital de Embarque):** Actualizar el inventario en tiempo real al confirmar la salida, emitir la guia digital y liberar el anden en el sistema.

### Subproceso B: Logistica Inversa (Devoluciones)
* **RF-04 (Generacion de Folio RMA):** Crear un folio digital de autorizacion de devolucion (RMA) vinculado directamente a la factura original y al motivo reportado por el cliente.
* **RF-05 (Clasificacion y Ubicacion de Devoluciones):** Registrar el ingreso fisico del paquete devuelto separandolo del stock regular hacia zonas de inspeccion, merma o reingreso.
* **RF-06 (Resolucion Contable y de Inventario):** Disparar de forma automatica la nota de credito en Finanzas o la orden de reposicion una vez dictaminado el estado del producto.

---

## 3. Reglas de Negocio

* **RN-01 (Control de Acceso a Andenes):** Ningun transporte podra ocupar un anden de carga/descarga sin una cita registrada en el sistema o asignacion explicita del Coordinador de Trafico.
* **RN-02 (Bloqueo por Escaneo Incompleto):** Se prohibe cerrar un embarque o liberar un vehiculo si el conteo escaneado (RFID/Barcode) no coincide exactamente al 100% con los articulos y cantidades de la orden de salida.
* **RN-03 (Validacion de Politica de Devolucion):** Todo folio RMA debe estar vinculado a una factura emitida previamente y cumplir con el plazo de garantia vigente; no se reciben paquetes sin folio autorizado.
* **RN-04 (Segregacion de Inventario Devuelto):** La mercancia recibida por devolucion nunca podra sumarse directamente al stock vendible hasta contar con la clasificacion aprobada por el sistema o Calidad.
* **RN-05 (Inmutabilidad de Registros Confirmados):** Una vez cerrada una guia de embarque o emitida una nota de credito por devolucion, el registro queda bloqueado contra ediciones manuales.

---

## 4. Casos de Uso

### CU-01: Asignacion de Anden y Validacion de Salida
* **Actor Principal:** Personal de Andenes / Operador de Transporte.
* **Precondiciones:** El transportista cuenta con una cita agendada y una orden de embarque activa.
* **Flujo Principal:**
  1. El operador registra su llegada y el sistema le asigna un anden disponible (RF-01).
  2. El personal de anden escanea cada bulto al cargar la unidad (RF-02).
  3. El sistema verifica la coincidencia total contra la orden (RN-02).
  4. Al completar el escaneo, el ERP confirma la salida, descuenta inventario y libera el anden (RF-03).
* **Flujo Alterno:** Si falta un bulto o se escanea un producto incorrecto, el sistema bloquea el cierre del embarque y alerta al operador.

### CU-02: Recepcion y Clasificacion de Devolucion (RMA)
* **Actor Principal:** Personal de Recepcion / Calidad.
* **Precondiciones:** Existe una factura previa del cliente dentro del periodo de garantia.
* **Flujo Principal:**
  1. Ventas o el portal genera un folio RMA vinculado a la factura (RF-04).
  2. Al llegar el paquete a planta, recepcion escanea el folio RMA y registra el estado fisico (RF-05).
  3. Segun las reglas de clasificacion, el sistema reingresa el producto a stock, lo envia a cuarentena de calidad o lo registra como merma (RN-04).
  4. El ERP notifica a Finanzas para emitir la nota de credito correspondiente (RF-06).
* **Flujo Alterno:** Si el paquete llega sin folio RMA valido, el sistema rechaza el ingreso al inventario regular.

---

## 5. Indicadores de Desempeno (KPIs)

| KPI | Formula / Metrica | Meta |
| :--- | :--- | :--- |
| Tiempo de Espera en Anden (Dock Waiting Time) | `Hora Inicio Carga/Descarga - Hora Llegada a Planta` | $< 30 \text{ min}$ |
| Turnaround Time (Ciclo en Anden) | `Hora Liberacion Anden - Hora Asignacion Anden` | $< 60 \text{ min}$ |
| Tasa de Precision en Embarques | `(Embarques sin Discrepancias / Total Embarques) * 100` | $\ge 99.5\%$ |
| Tiempo de Procesamiento de Devoluciones | `Fecha Nota de Credito - Fecha Recepcion Devolucion` | $< 48 \text{ horas}$ |
| Indice de Recuperacion de Inventario | `(Unidades Reincorporadas a Venta / Total Unidades Devueltas) * 100` | $\ge 75\%$ |

---

## 6. Pruebas Unitarias y Funcionales

### Pruebas Unitarias
* **PU-01:** Validar que `asignarAndenDisponible()` no asigne un muelle cuyo estado sea `Ocupado` o `Mantenimiento`.
* **PU-02:** Comprobar que `validarEscaneoEmbarque()` retorne error si `bultosEscaneados != bultosOrden`.
* **PU-03:** Verificar que `generarFolioRMA()` rechace facturas con fecha superior al limite de garantia configurado.
* **PU-04:** Confirmar que `procesarDevolucion()` mantenga el stock vendible intacto cuando el estado sea `Cuarentena` o `Merma`.

### Pruebas Funcionales
* **PF-01 (Embarque Exitoso):** Cita agendada -> Asignacion de anden -> Escaneo completo de bultos -> Descuento de stock y liberacion de muelle.
* **PF-02 (Bloqueo en Anden):** Intento de cierre de embarque con 1 caja faltante -> Bloqueo en sistema hasta corregir carga.
* **PF-03 (Logistica Inversa):** Creacion de RMA -> Recepcion fisica -> Clasificacion como apto para reventa -> Reingreso a inventario y generacion de nota de credito.

---

## 7. Integridad de Datos y Relacion con Bases de Datos e IA

### Integridad de Datos y Base de Datos
* **Transaccionalidad ACID:** Uso de bloques `BEGIN TRANSACTION`, `COMMIT` y `ROLLBACK` al confirmar embarques y al ejecutar notas de credito/reingresos por devolucion, evitando inventarios fantasma.
* **Integridad Referencial (FK):** Enlace obligatorio entre `citas_andenes`, `ordenes_embarque`, `folios_rma`, `facturas` y `movimientos_inventario`.
* **Restricciones y Auditoria:** Validacion `CHECK (stock_disponible >= 0)` y `CHECK (stock_cuarentena >= 0)`, ademas de registro de `usuario_id`, `timestamp` (ISO 8601) y `estado_anden`.

### Relacion con Inteligencia Artificial
* **Agente Inteligente de Trafico y Andenes:** Analiza tiempos historicos de carga/descarga y prioridades de entrega para asignar dinamicamente los andenes y evitar saturacion en patios.
* **Agente de Clasificacion de Devoluciones:** Evalua el tipo de producto, motivo de devolucion y historial del cliente para decidir automaticamente si el articulo pasa directo a stock disponible, requiere inspeccion de calidad o se envia a merma.