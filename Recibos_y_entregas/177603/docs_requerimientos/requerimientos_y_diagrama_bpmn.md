# Proyecto Simulador-ERP

**Fecha:** 03/11/2026  
**Actualización:** 01/12/2026
**Materia:** Sistemas ERP  
**Institución:** Universidad Politécnica de San Luis Potosí  
**Carrera:** Ingeniería en Tecnologías de la Información  
**Alumno:** Daniel Alejandro Venegas Rivera  
**Matrícula:** 177603  
**Docente:** Mtro. Jesús Alberto Revilla Silva  

Documentación del módulo en esta carpeta:

- Reglas de negocio y KPIs: [reglas_de_negocio.md](./reglas_de_negocio.md)
- Casos de uso: [casos_de_uso.md](./casos_de_uso.md)
- Relación con Inteligencia Artificial y Bases de Datos: [integracion_ia_bd.md](./integracion_ia_bd.md)
- Evidencias y resultados esperados: [evidencias.md](./evidencias.md)

---

## Documento de Requerimientos

### Sistemas Virtuales: Recibos y las entregas

#### 1. Definición de requerimientos funcionales

* **Recepción de Mercancía (Recibos):**
  * **a.** El sistema debe permitir registrar la entrada de productos asociada a una Orden de Compra previa.
  * **b.** El sistema debe permitir ingresar la cantidad física recibida de cada producto.
  * **c.** El sistema debe actualizar automáticamente el inventario (aumentando el stock) al confirmar el recibo.

* **Entrega de Mercancía (Entregas):**
  * **a.** El sistema debe permitir registrar la salida de productos asociada a una Orden de Venta o Pedido.
  * **b.** El sistema debe verificar la disponibilidad de stock antes de autorizar la salida.
  * **c.** El sistema debe actualizar automáticamente el inventario (disminuyendo el stock) al confirmar la entrega.

#### 2. Descripción de las reglas de negocio que aplican

La definición completa, con condición y efecto, está en [reglas_de_negocio.md](./reglas_de_negocio.md). Resumen:

* **Recibos**
  * **RN-REC-01.** No se recibe mercancía sin una orden de compra previa aprobada.
  * **RN-REC-02.** El proveedor de esa orden debe estar activo.
  * **RN-REC-03.** La cantidad útil recibida, más lo ya recibido, no supera el tope de la orden de compra. El exceso no entra al stock.
  * **RN-REC-04.** De la cantidad física, solo la útil aumenta el stock. Lo dañado y lo faltante quedan como incidencia.
* **Entregas**
  * **RN-ENT-01.** Solo se surte un pedido pagado o aprobado.
  * **RN-ENT-02.** No se confirma la entrega si el stock actual es menor que la cantidad pedida.
  * **RN-ENT-03.** Al confirmar, el stock se descuenta de inmediato.
* **Integridad**
  * **RN-INT-01.** Por producto, entradas útiles menos salidas confirmadas es igual al stock actual.
  * **RN-INT-02.** Un registro cerrado no se modifica ni se borra. La corrección es una cancelación o una nota de crédito.
  * **RN-INT-03.** Recibo y entrega son una sola transacción: si falla a la mitad, se revierte movimiento, stock y comprobante.
  * **RN-INT-04.** Movimientos cerrados y stock se respaldan y se restauran sin romper el cuadre.
  * **RN-INT-05.** Las cantidades no son negativas y todo movimiento está ligado a una orden existente.

#### 3. Pruebas unitarias

* Validar proveedor activo, OC aprobada y tope acumulado por producto.
* Comprobar que daño, faltante y excedente se registren como incidencias y no aumenten el stock disponible.
* Verificar elegibilidad del pedido, stock suficiente y descuento por entrega.
* Verificar el cuadre, la atomicidad ante fallos, la inmutabilidad de registros cerrados y la restauración de un respaldo.

#### 4. Pruebas funcionales

* **Flujo de Recepción Exitosa:**
  * **a.** Crear una Orden de Compra de 10 piezas del producto "Lápiz".
  * **b.** Ir al módulo de Recibos, seleccionar la Orden de Compra y registrar la recepción de las 10 piezas.
* **Flujo de recepción con diferencias:** proveedor activo y OC aprobada; registrar unidades útiles, dañadas, faltantes y excedentes, verificando el tope y las incidencias.
* **Flujo de rechazo de recibo:** intentar recibir contra un proveedor inactivo y verificar que no cambie el stock.
* **Flujo de entrega elegible:** confirmar pedido pagado o aprobado con stock suficiente y verificar comprobante y descuento.

* **Flujo de Bloqueo por Stock Insuficiente (Entrega):**
  * **a.** Intentar registrar una entrega de 50 piezas de un producto del cual solo hay 5 en inventario.
* **Flujo de integridad:** provocar un error en la confirmación y verificar rollback completo; restaurar un respaldo y verificar el cuadre.

#### 5. Integridad de los datos

* **Relaciones:** Un recibo o una entrega siempre debe estar ligado obligatoriamente a una orden de compra o venta existente.
* **Restricciones de valores:** Las cantidades de los productos en recibos, entregas e inventarios nunca pueden ser negativas.
* **Transaccionalidad:** Si al registrar una entrega ocurre un error de red o de sistema a mitad del proceso, la base de datos debe revertir todo para evitar que se descuente el inventario sin que se haya generado correctamente el comprobante de entrega.

---

## Diagramas BPMN

Estos diagramas representan el proceso operativo real, no el seguimiento semanal del grupo. Son BPMN esquemáticos expresados en Mermaid: los subgrafos representan carriles, los rombos compuertas y los nodos redondeados eventos de inicio/fin. Los documentos de casos de uso y sus flujos detallados están en [casos_de_uso.md](./casos_de_uso.md).

### Recibo de mercancía

```mermaid
flowchart TD
    inicio([Llegada de mercancía])
    finRechazo([Recibo rechazado; stock sin cambios])
    finRollback([Transacción revertida; stock sin cambios])
    finOk([Recibo cerrado e inmutable])

    subgraph Almacen["Carril: Almacén"]
        identificar[Identificar proveedor, OC y productos]
        contar[Contar unidades físicas útiles y dañadas]
        informar[Reportar faltantes y excedentes]
    end
    subgraph Compras["Carril: Compras"]
        revisarOC[Revisar vigencia, estado y cantidades de la OC]
        resolver[Resolver incidencia sin modificar el recibo cerrado]
    end
    subgraph ERP["Carril: ERP"]
        validarOC{¿OC de compra aprobada?}
        validarProveedor{¿Proveedor activo?}
        validarTope{¿Hay saldo disponible en la OC?}
        registrarIncidencias[Registrar daño, faltante y excedente]
        aplicarTope[Limitar cantidad útil al saldo autorizado]
        notificarCompras[Notificar excedente para resolución posterior]
        confirmar[Guardar recibo, comprobante, movimiento y stock en una transacción]
        transaccion{¿Transacción y cuadre correctos?}
        cerrar[Cerrar recibo y registrar auditoría]
    end

    inicio --> identificar --> revisarOC --> validarOC
    validarOC -- No --> finRechazo
    validarOC -- Sí --> validarProveedor
    validarProveedor -- No --> finRechazo
    validarProveedor -- Sí --> contar --> informar --> registrarIncidencias --> validarTope
    validarTope -- Sí --> confirmar
    validarTope -- No --> aplicarTope --> notificarCompras --> confirmar
    confirmar --> transaccion
    transaccion -- No --> finRollback
    transaccion -- Sí --> cerrar --> finOk
    finOk -. Excedente pendiente .-> resolver
```

### Entrega de mercancía

```mermaid
flowchart TD
    inicio([Pedido listo para surtir])
    finRechazo([Entrega rechazada; stock sin cambios])
    finRollback([Transacción revertida; stock sin cambios])
    finOk([Entrega cerrada e inmutable])

    subgraph Almacen["Carril: Almacén"]
        preparar[Recibir pedido y preparar productos]
        entregar[Entregar mercancía y comprobante]
        compensar[Solicitar cancelación o nota de crédito]
    end
    subgraph Finanzas["Carril: Finanzas"]
        verificarPago[Verificar aprobación del pedido o pago]
        autorizarPago{¿Pedido aprobado o pagado?}
    end
    subgraph ERP["Carril: ERP"]
        consultarStock[Consultar stock disponible por producto]
        validarStock{¿Stock suficiente para todas las líneas?}
        confirmar[Guardar entrega, comprobante, movimiento y stock en una transacción]
        transaccion{¿Transacción y cuadre correctos?}
        cerrar[Cerrar entrega y registrar auditoría]
        registrarCompensacion[Registrar movimiento compensatorio auditado]
    end

    inicio --> preparar --> verificarPago --> autorizarPago
    autorizarPago -- No --> finRechazo
    autorizarPago -- Sí --> consultarStock --> validarStock
    validarStock -- No --> finRechazo
    validarStock -- Sí --> confirmar --> transaccion
    transaccion -- No --> finRollback
    transaccion -- Sí --> cerrar --> entregar --> finOk
    finOk -. Corrección autorizada .-> compensar --> registrarCompensacion
```

### Transacción y cuadre

```mermaid
flowchart TD
    inicio([Inicia la confirmación])
    validar[Validar orden, proveedor o pedido, cantidades y stock]
    rechazo([Rechazo sin movimientos ni cambios de stock])
    escribir[Escribir comprobante, incidencias, movimiento y saldo]
    cuadre{¿Entradas útiles - salidas = stock actual?}
    commit([Confirmar transacción y cerrar el registro])
    rollback([Revertir todos los cambios])
    respaldo[Ejecutar respaldo periódico de datos cerrados]
    restaurar[Restaurar en entorno controlado y recalcular cuadre]
    verificado([Restauración verificada])

    inicio --> validar
    validar -- Regla incumplida --> rechazo
    validar -- Reglas cumplidas --> escribir --> cuadre
    cuadre -- No --> rollback
    cuadre -- Sí --> commit
    respaldo -. Ciclo periódico independiente .-> restaurar --> verificado
```