# Integridad de inventarios

**Matrícula:** 185122  
**Materia:** Bases de Datos  
**Proyecto:** ERP Simulator

## 1. Objetivo

La integridad de inventarios permite mantener información confiable sobre las existencias de materiales dentro del ERP. Para lograrlo, es necesario controlar las cantidades disponibles y validar que las entradas, salidas y transferencias se realicen correctamente.

El propósito de este apartado es revisar las condiciones actuales del inventario e identificar algunas medidas que pueden ayudar a prevenir cantidades negativas y errores en los movimientos.

## 2. Estructura actual del inventario

En el esquema principal, definido en el archivo `sql/init.sql`, el inventario se administra mediante la tabla `inventory`.

| Campo | Tipo de dato | Descripción |
|---|---|---|
| `material_id` | INTEGER | Identificador del material. |
| `stock` | INTEGER | Cantidad disponible. |

El campo `material_id` funciona como clave primaria y como clave foránea hacia `materials(id)`. Esto permite relacionar cada registro de inventario con un material existente.

Actualmente, el campo `stock` tiene la restricción `NOT NULL`, pero no cuenta con una validación que impida guardar cantidades negativas.

## 3. Validación de las existencias

Para evitar que se registren cantidades negativas, se propone agregar una restricción `CHECK` a la tabla `inventory`.

```sql
ALTER TABLE inventory
ADD CONSTRAINT chk_inventory_stock_nonnegative
CHECK (stock >= 0);
```

Con esta condición, PostgreSQL rechazará cualquier registro o actualización que intente establecer un valor menor que cero en el campo `stock`.

Antes de agregar la restricción, es conveniente revisar si existen registros con cantidades negativas:

```sql
SELECT material_id, stock
FROM inventory
WHERE stock < 0;
```

Si la consulta no devuelve resultados, se puede agregar la restricción sin que existan registros que la incumplan.

## 4. Control de los movimientos de inventario

Los movimientos de inventario pueden clasificarse en entradas, salidas, transferencias y ajustes. Para llevar un control adecuado, cada movimiento debe identificar el material, la cantidad, el tipo de operación y la fecha en que se realizó.

Durante la revisión del repositorio se encontró el archivo `sql/Inventory_transsction.sql`, en el que se define una tabla llamada `Inventory_Transaction`. Esta estructura contempla información sobre los movimientos, cantidades, almacenes de origen y destino, lotes y estados.

También se identificaron archivos relacionados con existencias, almacenes y lotes, como `sql/Inventory_Stock.sql`, `sql/Warehouse.sql` y `sql/Item_Batch`.

Estas estructuras utilizan tablas como `Item_Master`, `Warehouse` e `Item_Batch`, mientras que el esquema principal de `sql/init.sql` trabaja con `materials` e `inventory`. Por esta razón, no se plantea crear otra tabla de movimientos, ya que primero sería necesario definir cómo se relacionarían ambos modelos.

## 5. Validaciones en las operaciones

Para mantener las existencias actualizadas, se deben considerar las siguientes validaciones:

- **Entradas:** la cantidad recibida debe ser mayor que cero y debe sumarse a las existencias del material.
- **Salidas:** antes de descontar material, se debe comprobar que el stock disponible sea suficiente.
- **Transferencias:** se debe verificar que el almacén de origen cuente con las existencias necesarias y que el almacén de destino pueda recibir el material.
- **Ajustes:** cualquier modificación manual de las existencias debe estar justificada y registrarse correctamente.

Estas validaciones ayudan a evitar que las cantidades almacenadas en la base de datos sean diferentes de las que realmente se encuentran disponibles.

## 6. Uso de transacciones y bloqueos

Las operaciones que modifican el inventario deben ejecutarse mediante transacciones para evitar que la base de datos conserve cambios incompletos.

Si una operación se realiza correctamente, los cambios se confirman con `COMMIT`. Si ocurre algún error, se utiliza `ROLLBACK` para cancelar las modificaciones realizadas durante esa operación.

También se pueden utilizar bloqueos de registros mediante `SELECT ... FOR UPDATE`. Este mecanismo permite controlar el acceso a una existencia mientras se realiza una modificación y ayuda a evitar problemas cuando varios procesos intentan actualizar el mismo inventario al mismo tiempo.

En el caso de las transferencias, la salida del almacén de origen y la entrada al almacén de destino deben formar parte de una misma transacción. De esta manera, ambas operaciones se completan juntas o se cancelan si ocurre algún problema.

## 7. Pruebas para comprobar la integridad

Se proponen las siguientes pruebas para verificar las restricciones y validaciones del inventario:

| Prueba | Operación | Resultado esperado |
|---|---|---|
| Existencia válida | Registrar un stock igual o mayor que cero. | La operación se acepta. |
| Existencia negativa | Registrar `stock = -1`. | La base de datos rechaza la operación. |
| Valor nulo | Registrar `stock = NULL`. | La base de datos rechaza la operación por la restricción `NOT NULL`. |
| Salida con stock suficiente | Descontar una cantidad menor o igual a la disponible. | La operación puede realizarse. |
| Salida sin stock suficiente | Descontar una cantidad mayor a la disponible. | La operación se rechaza. |
| Error en una transferencia | Provocar un error durante la transferencia. | Los cambios se cancelan mediante `ROLLBACK`. |

Estas pruebas permiten revisar tanto las restricciones de la tabla como las validaciones que deben aplicarse durante las operaciones.

## 8. Observaciones sobre el repositorio

En la revisión de los archivos se encontró que el proyecto cuenta con diferentes estructuras relacionadas con el inventario. Algunas manejan almacenes, lotes y movimientos, pero no utilizan las mismas tablas que el esquema principal definido en `sql/init.sql`.

Por esta razón, la mejora que se puede relacionar directamente con el esquema principal es agregar la restricción `CHECK (stock >= 0)` a la tabla `inventory`. Para integrar las demás estructuras sería necesario revisar y acordar las relaciones entre ambos modelos, evitando crear tablas duplicadas o referencias incompatibles.

Las transacciones, los bloqueos y las validaciones de movimientos descritas en este documento corresponden a medidas propuestas para mejorar el control del inventario. Su descripción no significa que ya estén implementadas en el sistema.

## 9. Conclusión

El control de inventarios es importante para mantener información confiable sobre los materiales disponibles y evitar problemas en los procesos de producción y ventas. Una de las mejoras identificadas es agregar la restricción `CHECK (stock >= 0)` a la tabla `inventory`, ya que actualmente no existe una condición que impida guardar cantidades negativas.

Además, el uso de transacciones, la validación del stock antes de realizar salidas y los bloqueos de registros pueden ayudar a prevenir inconsistencias cuando se realizan varias operaciones al mismo tiempo. La revisión también permitió identificar otras estructuras de inventario dentro del repositorio, cuya integración debe realizarse considerando las relaciones que ya existen en el proyecto.
