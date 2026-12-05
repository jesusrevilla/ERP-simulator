# Diagramas de Flujo – Hojas de Ruta (Rutas) · 172122

Diagramas del proceso de hojas de ruta del módulo MRP, en Mermaid (GitHub los renderiza directamente). Cada diagrama indica los requerimientos (RF) y reglas de negocio (RN) que cubre.

## 1. Estatus de la hoja de ruta

```mermaid
stateDiagram-v2
  direction LR
  state "En revisión" as EnRevision
  [*] --> Borrador
  Borrador --> EnRevision : Enviar a revisión
  EnRevision --> Borrador : Rechazar
  EnRevision --> Liberada : Liberar
  Liberada --> Bloqueada : Bloquear con motivo
  Bloqueada --> Liberada : Desbloquear
  Liberada --> Obsoleta : Obsoletar con motivo
  Obsoleta --> [*]
```

Una hoja liberada no se edita; para modificarla se crea una nueva versión en Borrador (RN-13).

## 2. Creación y validación de la hoja (RF-01, RF-02, RF-03)

Reglas: RN-01 a RN-10.

```mermaid
flowchart TD
  A(["Inicio"]) --> B[/"Capturar material, descripción, unidad,<br/>cantidad base, lote mín/máx y vigencia"/]
  B --> C{"¿Faltan datos<br/>obligatorios?"}
  C -->|"Sí"| C1["Mostrar: Faltan datos obligatorios"] --> B
  C -->|"No"| D{"¿Cantidad base<br/>mayor que 0?"}
  D -->|"No"| D1["Mostrar: La cantidad base debe ser mayor que 0"] --> B
  D -->|"Sí"| E{"¿Lote mínimo menor<br/>o igual al máximo?"}
  E -->|"No"| E1["Mostrar: El lote mínimo no puede ser mayor al máximo"] --> B
  E -->|"Sí"| F{"¿Fecha final no anterior<br/>a la inicial?"}
  F -->|"No"| F1["Mostrar: La fecha final es anterior a la inicial"] --> B
  F -->|"Sí"| G["Asignar número único de hoja"]
  G --> H["Guardar hoja en Borrador"]
  H --> I[/"Agregar operación: número,<br/>centro de trabajo y tiempos"/]
  I --> J{"¿Número de operación<br/>repetido?"}
  J -->|"Sí"| J1["Mostrar: La operación ya existe"] --> I
  J -->|"No"| K{"¿Centro de trabajo<br/>activo?"}
  K -->|"No"| K1["Mostrar: El centro está bloqueado"] --> I
  K -->|"Sí"| L{"¿Tiempos no<br/>negativos?"}
  L -->|"No"| L1["Mostrar: El tiempo no puede ser negativo"] --> I
  L -->|"Sí"| M["Guardar operación"]
  M --> N{"¿Agregar otra<br/>operación?"}
  N -->|"Sí"| I
  N -->|"No"| O[/"Asignar hoja a material<br/>y rango de lote"/]
  O --> P{"¿Material de<br/>fabricación propia?"}
  P -->|"No"| P1["Mostrar: El material es de compra"] --> O
  P -->|"Sí"| Q{"¿Rango sin cruce con otra<br/>hoja vigente del material?"}
  Q -->|"No"| Q1["Mostrar: El rango se cruza con otra hoja"] --> O
  Q -->|"Sí"| R["Guardar asignación y registrar en historial"]
  R --> S(["Fin: hoja en Borrador lista para revisión"])
```

## 3. Revisión y liberación (RF-05, RF-07)

Reglas: RN-11, RN-12.

```mermaid
flowchart TD
  A(["Inicio: hoja en Borrador"]) --> B["Creador solicita enviar a revisión"]
  B --> C{"¿Tiene al menos<br/>una operación?"}
  C -->|"No"| C1["Mostrar: Agregue al menos una operación"] --> Z1(["Fin: sigue en Borrador"])
  C -->|"Sí"| D["Estatus: En revisión"]
  D --> E["Aprobador revisa la hoja"]
  E --> F{"¿Aprueba la hoja?"}
  F -->|"No"| F1["Estatus: Borrador (rechazada)"]
  F1 --> F2["Registrar rechazo en historial"] --> Z2(["Fin: regresa al creador"])
  F -->|"Sí"| G{"¿Aprobador distinto a quien<br/>creó o modificó la hoja?"}
  G -->|"No"| G1["Mostrar: No puede liberar una hoja que usted modificó"] --> Z3(["Fin: no se libera"])
  G -->|"Sí"| H["Estatus: Liberada"]
  H --> I["Registrar liberación en historial<br/>(quién, qué, cuándo)"]
  I --> Z4(["Fin: hoja disponible para planeación y órdenes"])
```

## 4. Nueva versión de una hoja liberada (RF-06)

Reglas: RN-13, RN-15.

```mermaid
flowchart TD
  A(["Inicio"]) --> B["Usuario intenta modificar una hoja"]
  B --> C{"¿Estatus Liberada?"}
  C -->|"No"| C1["Editar hoja en Borrador"] --> Z1(["Fin"])
  C -->|"Sí"| D["Mostrar: Hoja liberada, cree una nueva versión"]
  D --> E{"¿Crear nueva versión?"}
  E -->|"No"| Z2(["Fin: sin cambios"])
  E -->|"Sí"| F["Crear versión siguiente en Borrador"]
  F --> G["Versión anterior queda en historial"]
  G --> H["Órdenes existentes conservan<br/>su copia de la versión original"]
  H --> I["Editar la nueva versión"]
  I --> J(["Fin: continúa en revisión y liberación"])
```

## 5. Selección de hoja y cálculo del tiempo total (RF-08, RF-04)

Reglas: RN-14, RN-15, RN-18.

```mermaid
flowchart TD
  A(["Inicio: crear orden de producción"]) --> B[/"Capturar material y cantidad"/]
  B --> C["Buscar hojas Liberadas y vigentes<br/>del material cuyo rango de lote incluya la cantidad"]
  C --> D{"¿Existe una hoja?"}
  D -->|"No"| D1["Mostrar: No existe hoja liberada para el material"] --> Z1(["Fin: no se crea la orden"])
  D -->|"Sí"| E["Seleccionar la hoja<br/>(las Bloqueadas u Obsoletas no se usan)"]
  E --> F["Copiar la hoja a la orden"]
  F --> G["Calcular tiempo por operación:<br/>preparación + (cantidad / cantidad base × tiempo de proceso)"]
  G --> H["Sumar el tiempo de todas las operaciones"]
  H --> I["Mostrar tiempo total de fabricación"]
  I --> J(["Fin: orden creada con su hoja y tiempo total"])
```

Ejemplo de la regla de cálculo: preparación de 45 min y proceso de 120 min por 100 piezas. Para 500 piezas: 45 + (500 / 100 × 120) = 645 min. Para 1000 piezas: 45 + 1200 = 1245 min (la preparación no se multiplica).

## 6. Bloqueo, obsolescencia y baja (RF-11)

Reglas: RN-16, RN-17.

```mermaid
flowchart TD
  A(["Inicio"]) --> B["Usuario autorizado selecciona una hoja"]
  B --> C{"¿Acción solicitada?"}
  C -->|"Bloquear u obsoletar"| D[/"Indicar el motivo"/]
  D --> E{"¿Se indicó el motivo?"}
  E -->|"No"| E1["Mostrar: Indique el motivo del bloqueo"] --> D
  E -->|"Sí"| F["Cambiar estatus a Bloqueada u Obsoleta"]
  F --> G["Registrar motivo en historial"]
  G --> H["La hoja deja de usarse en órdenes nuevas"]
  H --> Z1(["Fin"])
  C -->|"Eliminar"| I{"¿Tiene historial<br/>u órdenes?"}
  I -->|"Sí"| I1["Mostrar: No se puede eliminar, márquela obsoleta"] --> Z2(["Fin: no se elimina"])
  I -->|"No"| I2["Permitir eliminar solo una hoja en Borrador sin historial"] --> Z3(["Fin"])
```
