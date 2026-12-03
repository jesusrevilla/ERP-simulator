
# Agente Inteligente de Verificación de BOM y Disponibilidad de Materiales

## 1. Información general

| Campo | Información |
|---|---|
| Matrícula | 179996 |
| Proyecto | ERP-simulator |
| Módulo | BOM / IA |
| Agente | BOMAvailabilityAgent |
| Lenguaje | Python |
| Base de datos | PostgreSQL 16 |
| Tipo de agente | Agente basado en reglas |
| Rama de desarrollo | feature/179996-bom |

## 2. Introducción

En un sistema ERP, la planificación de la producción requiere
verificar que los materiales necesarios para fabricar un producto
se encuentren disponibles en el inventario.

Una planificación incorrecta puede ocasionar interrupciones
en la producción, retrasos en las entregas y problemas de
abastecimiento.

El agente BOMAvailabilityAgent fue desarrollado para evaluar
la viabilidad de una orden de producción mediante el análisis
de la lista de materiales (Bill of Materials), las existencias
y la disponibilidad de los componentes.

El agente utiliza un motor de inferencia basado en reglas
para generar decisiones, identificar restricciones y emitir
recomendaciones que apoyen la planificación de la producción.

## 3. Objetivo general

Desarrollar un agente inteligente capaz de verificar la
disponibilidad de los materiales requeridos por una orden
de producción, identificar faltantes y cuellos de botella,
calcular la capacidad máxima de fabricación y generar
recomendaciones justificadas.

## 4. Objetivos específicos

- Consultar los productos, materiales y existencias del ERP.
- Calcular las cantidades necesarias para una orden.
- Implementar la fórmula de disponibilidad ATP.
- Detectar materiales insuficientes.
- Identificar cuellos de botella.
- Calcular la capacidad máxima de producción.
- Evaluar la viabilidad mediante reglas de inferencia.
- Generar recomendaciones de abastecimiento.
- Validar el funcionamiento mediante pruebas automatizadas.
- Generar informes estructurados en formato JSON.

## 5. Alcance del agente

El agente se especializa en la evaluación de disponibilidad
de materiales.

A diferencia del agente de grafo y explosión BOM existente,
cuya función consiste en descomponer una estructura de
producto en sus componentes, este agente analiza los
requerimientos de materiales y las existencias para
determinar la viabilidad de producción.

Ambos agentes tienen funciones complementarias.

La versión actual trabaja con una BOM plana obtenida
del esquema original del ERP.

El agente realiza consultas de solo lectura y no modifica
las existencias, genera órdenes de compra ni reserva
materiales automáticamente.

## 6. Arquitectura del sistema

El agente se divide en tres capas:

1. Obtención de datos.
2. Motor de razonamiento.
3. Generación de resultados.

```mermaid
flowchart TD
    A[Solicitud de produccion] --> B[Adaptador PostgreSQL]
    B --> C[(Base de datos ERP)]
    C --> D[Requerimientos BOM e inventario]
    D --> E[Motor de inferencia]
    E --> F[Calculo de disponibilidad]
    F --> G[Deteccion de faltantes]
    G --> H[Capacidad maxima]
    H --> I{Evaluacion}
    I --> J[Viable]
    I --> K[Condicionada]
    I --> L[No viable]
    I --> M[Indeterminada]
    J --> N[Informe JSON]
    K --> N
    L --> N
    M --> N
```

## 7. Estructura de archivos

```text
ERP-simulator/
├── BOM/
│   └── IA/
│       ├── bom_agent_179996.py
│       ├── bom_database_179996.py
│       └── Documentacion_BOM_179996.md
├── tests/
│   └── test_bom_agent_179996.py
└── .github/
    └── workflows/
        └── bom_agent_179996.yml
```

| Archivo | Responsabilidad |
|---|---|
| bom_agent_179996.py | Motor de inferencia y evaluación |
| bom_database_179996.py | Integración con PostgreSQL |
| test_bom_agent_179996.py | Pruebas unitarias |
| bom_agent_179996.yml | Automatización e integración continua |
| Documentacion_BOM_179996.md | Documentación técnica |

## 8. Modelo matemático

### 8.1. Requerimiento de materiales

La cantidad requerida de cada material se obtiene mediante:

$$R_i = Q \times B_i$$

Donde:

- R_i: cantidad requerida del material i.
- Q: cantidad solicitada del producto.
- B_i: consumo unitario del material i.

### 8.2. Disponibilidad ATP

De acuerdo con la regla RN01 del módulo de inventario:

$$ATP_i = S_i + P_i - C_i$$

Donde:

- S_i: stock físico.
- P_i: compras pendientes.
- C_i: cantidades comprometidas.

### 8.3. Stock físico libre

$$SL_i = \max(0,S_i-C_i)$$

### 8.4. Faltante inmediato

$$F_i = \max(0,R_i-SL_i)$$

### 8.5. Faltante considerando ATP

$$FA_i = \max(0,R_i-ATP_i)$$

### 8.6. Capacidad máxima inmediata

$$CM = \min_i \left\lfloor \frac{SL_i}{B_i} \right\rfloor$$

La capacidad máxima corresponde al menor número de
productos completos que permite fabricar cada material.

Los materiales que alcanzan este mínimo se identifican
como cuellos de botella.

### 8.7. Capacidad máxima considerando ATP

$$CMA = \min_i \left\lfloor \frac{\max(0,ATP_i)}{B_i} \right\rfloor$$

Esta capacidad es una estimación que depende de la
recepción de las compras pendientes.

## 9. Motor de inferencia

El agente utiliza reglas de decisión deterministas
para evaluar los datos disponibles.

| Regla | Condición | Acción |
|---|---|---|
| R01 | Información incompleta | Emitir decisión indeterminada |
| R02 | Stock libre suficiente | Determinar producción viable |
| R03 | Stock insuficiente y ATP suficiente | Determinar producción condicionada |
| R04 | ATP insuficiente | Determinar producción no viable |
| R05 | Datos completos | Calcular capacidad máxima |
| R06 | Capacidad máxima calculada | Identificar cuellos de botella |
| R07 | Capacidad positiva menor a la demanda | Recomendar producción parcial |
| R08 | Capacidad inmediata igual a cero | Recomendar no iniciar producción |

## 10. Estados de decisión

| Estado | Descripción |
|---|---|
| VIABLE | Los materiales físicos libres son suficientes |
| CONDICIONADA | Se requiere confirmar la recepción de compras pendientes |
| NO_VIABLE | La disponibilidad calculada es insuficiente |
| INDETERMINADA | No existe información suficiente para decidir |

La producción condicionada no constituye una autorización
automática para iniciar la fabricación.

## 11. Integración con PostgreSQL

El adaptador BOMDatabase consulta las siguientes tablas
del esquema original del ERP:

- products
- materials
- inventory
- bill_of_materials

La conexión utiliza variables de entorno:

- POSTGRES_HOST
- POSTGRES_PORT
- POSTGRES_DB
- POSTGRES_USER
- POSTGRES_PASSWORD

Se utilizan consultas SQL parametrizadas y una sesión
de solo lectura.

El adaptador valida la existencia del producto y de su
BOM, detecta registros de inventario faltantes y cierra
la conexión al finalizar.

## 12. Instrucciones de ejecución

### 12.1. Instalar dependencias

```bash
python -m pip install pytest psycopg2-binary
```

### 12.2. Ejecutar el modo demostración

```bash
python BOM/IA/bom_agent_179996.py
```

El programa solicita la cantidad de Gaming PCs
que se desea fabricar.

### 12.3. Ejecutar con PostgreSQL

Con PostgreSQL iniciado, las variables de entorno
configuradas y los archivos sql/init.sql y sql/seeds.sql
cargados, ejecutar:

```bash
python BOM/IA/bom_database_179996.py --producto PC001 --cantidad 30
```

### 12.4. Ejecutar las pruebas unitarias

```bash
python -m pytest tests/test_bom_agent_179996.py -vv
```

## 13. Pruebas unitarias

Se implementaron 16 funciones de prueba que generan
20 casos de evaluación.

| Prueba | Resultado |
|---|---|
| Cálculo ATP | PASSED |
| Producción viable | PASSED |
| Producción no viable | PASSED |
| Producción condicionada | PASSED |
| Identificación de cuello de botella | PASSED |
| Cálculo de materiales faltantes | PASSED |
| Stock comprometido | PASSED |
| Datos incompletos | PASSED |
| Stock cero | PASSED |
| Demanda inválida: 0 | PASSED |
| Demanda inválida: -5 | PASSED |
| Demanda inválida: 2.5 | PASSED |
| Demanda inválida: abc | PASSED |
| Demanda inválida: None | PASSED |
| BOM vacía | PASSED |
| Stock negativo | PASSED |
| Producción parcial | PASSED |
| Precisión decimal | PASSED |
| Múltiples cuellos de botella | PASSED |
| Demanda igual a capacidad máxima | PASSED |

Resultados obtenidos:

- GitHub Codespaces: 20 passed in 0.07s.
- GitHub Actions: 20 passed in 0.05s.
- Casos aprobados: 20 de 20.
- Casos fallidos: 0.

## 14. Integración continua

Se implementó un workflow independiente denominado:

BOM Availability Agent - 179996

El workflow realiza las siguientes actividades:

1. Descarga el repositorio.
2. Configura Python 3.12.
3. Inicializa PostgreSQL 16.
4. Instala las dependencias.
5. Valida la sintaxis de los archivos Python.
6. Ejecuta las pruebas unitarias.
7. Crea el esquema de PostgreSQL.
8. Carga los datos de prueba del ERP.
9. Ejecuta el agente de disponibilidad.
10. Verifica automáticamente los resultados.
11. Genera y almacena el informe JSON.

Resultado de la prueba de integración:

```text
Integration test PASSED
```

Commit verificado: 877a6e1.

## 15. Caso de estudio: fabricación de Gaming PCs

Producto: PC001 - Gaming PC.

Cantidad solicitada: 30 unidades.

| Material | Requerido | Stock | Faltante |
|---|---:|---:|---:|
| CPU001 | 30 | 50 | 0 |
| GPU001 | 30 | 20 | 10 |
| MB001 | 30 | 45 | 0 |
| PSU001 | 30 | 40 | 0 |
| RAM001 | 60 | 200 | 0 |
| SSD001 | 30 | 75 | 0 |

Resultados obtenidos mediante PostgreSQL:

- Decisión: NO_VIABLE.
- Capacidad máxima inmediata: 20 unidades.
- Capacidad ATP estimada: 20 unidades.
- Cuello de botella: GPU001.
- Faltante: 10 tarjetas gráficas.
- Datos incompletos: ninguno de los campos consultados.

Reglas aplicadas:

- R05: capacidad máxima calculada.
- R06: cuellos de botella identificados.
- R04: disponibilidad ATP insuficiente.
- R07: producción parcial posible.

Recomendaciones generadas:

1. Abastecer 10 unidades adicionales de GPU001.
2. Reabastecer materiales o reducir la demanda.
3. Considerar una producción parcial de 20 unidades.

## 16. Informe generado

El agente genera un informe estructurado en formato JSON.

Extracto del resultado obtenido:

```json
{
    "evento": "BOM.AvailabilityEvaluated",
    "agente": "BOMAvailabilityAgent",
    "matricula": "179996",
    "producto": "PC001",
    "cantidad_solicitada": 30,
    "decision": "NO_VIABLE",
    "capacidad_maxima_inmediata": 20,
    "capacidad_maxima_atp": 20,
    "cuellos_de_botella": [
        "GPU001"
    ],
    "fuente_datos": "PostgreSQL",
    "modo_evaluacion": "STOCK_FISICO",
    "atp_verificado": false
}
```

El informe completo se almacena como artefacto de
GitHub Actions con el nombre:

BOM-Availability-Report-179996

## 17. Evidencias de funcionamiento

| Evidencia | Resultado |
|---|---|
| Ejecución en Codespaces | Exitosa |
| Pruebas unitarias locales | 20/20 |
| Pruebas unitarias en GitHub Actions | 20/20 |
| Integración con PostgreSQL | Exitosa |
| Verificación automática de resultados | PASSED |
| Generación del informe JSON | Exitosa |

Las evidencias corresponden a la ejecución del workflow
asociada al commit 877a6e1.

## 18. Limitaciones actuales

- El adaptador utiliza el esquema original del ERP.
- Las compras pendientes y cantidades comprometidas
  se consideran cero en la integración actual.
- El ATP completo está implementado y probado con
  datos controlados, pero no se encuentra verificado
  con datos reales de compras y compromisos.
- El resultado de producción es preliminar y no
  constituye una autorización de fabricación.
- No se realizan reservas ni modificaciones del stock.
- Se utiliza una BOM plana.
- Las cantidades deben estar expresadas en unidades
  de medida compatibles.
- No se consideran fechas de recepción, almacenes
  individuales ni capacidad de maquinaria.

## 19. Trabajo futuro

- Integrar el agente con el módulo actualizado de inventario.
- Consultar compras pendientes y compromisos reales.
- Integrar los resultados del agente de explosión BOM.
- Incorporar conversiones de unidades de medida.
- Evaluar fechas de recepción y disponibilidad por almacén.
- Implementar una interfaz gráfica de resultados.
- Incorporar alertas para el área de abastecimiento.

## 20. Conclusión

El desarrollo del agente BOMAvailabilityAgent permitió
implementar un sistema de apoyo a la toma de decisiones
para la planificación de producción dentro del ERP.

Mediante un motor de inferencia basado en reglas, el
agente identifica materiales insuficientes, calcula
la capacidad máxima de fabricación y genera
recomendaciones justificadas.

La integración con PostgreSQL y la ejecución exitosa
de las 20 pruebas unitarias demuestran el funcionamiento
del agente dentro del alcance definido.

La automatización mediante GitHub Actions permite
reproducir las pruebas y generar evidencias de
funcionamiento de manera independiente.

El agente constituye una contribución complementaria
al módulo BOM y establece una base para futuras
integraciones con los módulos de inventario,
abastecimiento y planificación de producción.

## 21. Referencias

- Repositorio ERP-simulator:
  https://github.com/jesusrevilla/ERP-simulator

- Esquema original:
  sql/init.sql

- Datos de prueba:
  sql/seeds.sql

- Requerimientos funcionales de inventario:
  Inventario/inventario_requerimientos.md

- Esquema del módulo BOM:
  BOM/BD/schema.sql

- Documentación del agente de grafo y explosión BOM:
  BOM/IA/Documentacion Agent Graph y Explosion.md

- Workflow original:
  .github/workflows/ci.yml