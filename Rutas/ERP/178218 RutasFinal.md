# Resumen
 
Este Pull Request implementa y documenta la arquitectura técnica y funcional del módulo de Hojas de Ruta (Route Stages) 
para el ensamble secuencial del producto Gaming PC de la empresa TechAssembly S.A. dentro del ERP Inteligente. 
La contribución abarca el ciclo de vida completo de manufactura: desde la creación y liberación controlada de la hoja de 
ruta maestra (hoja_ruta) con segregación de funciones, hasta la creación de la orden de producción (orden_produccion), 
el despacho escalonado de inventario (Issue for Production) con validación de secuencias y existencias por almacén, 
el cálculo dinámico de tiempos de ciclo (jornada base de 480 min/día) y días de espera, la auditoría automática de costos 
reales frente a planificados, la prevención de líneas huérfanas, la suite de 27 pruebas unitarias automatizadas 
(test_rutas_erp.py), y la generación del evento de integración estandarizado bajo la norma ISA-95 (B2MML) 
con marcas de tiempo cronológicas (178218PcGaming.json).
 
Closes #178218
 
# Actividades Realizadas
 
- Análisis del proceso
Diagnóstico de la problemática operativa en TechAssembly S.A. generada por el surtido plano de listas de materiales 
(BOM) sin secuencialidad física ni control de avance entre estaciones.

Análisis de la funcionalidad nativa de Route Stages en ERPs industriales (SAP Business One) y diagnóstico de restricciones 
de integridad contable en órdenes liberadas.

Benchmarking comparativo de modelos LLM (Claude Sonnet 5.5, Claude Fable 5.2, Gemini 4 Carbon) para la traducción 
automática de diagramas de proceso a reglas ejecutables en Python y pruebas unitarias.

- Levantamiento de requisitos
Requerimientos funcionales: división de la receta de Gaming PC en bloques lógicos secuenciales (Etapa_1_Base, Etapa_2_Energia,
Etapa_3_Graficos), asignación de 6 materiales y recursos a nivel de etapa, emisión parcial filtrada por fase y cálculo de fechas
en función del Run Time (210 min totales) y días de espera.

Requerimientos de integridad: prohibición estricta de líneas huérfanas, bloqueo de eliminación de etapas con movimientos 
registrados, e inmutabilidad de la ruta asignada a la orden frente a modificaciones posteriores en el catálogo maestro.

- Identificación de KPIs
Diseño de una matriz de 7 indicadores clave de desempeño (KPI-01 a KPI-07) para evaluar productividad, nivel de servicio (OTD),
variación de costo, cumplimiento de despacho escalonado (OTIF), reasignación de almacén en vuelo, tiempos de liberación de rutas
e integridad operativa.

Mapeo de fórmulas matemáticas, metas operativas y trazabilidad de extracción desde PostgreSQL (Scheme.sql) y el payload ISA-95.

- Definición de reglas de negocio
Formalización de 17 condiciones operativas clasificadas en 4 dominios: gobernanza/ciclo de vida, secuenciación y
programación, ejecución de despacho de inventario, e integridad de datos/trazabilidad.

Documentación de brechas técnicas de sincronización entre la capa de aplicación (rutas_erp.py) y la base de datos (Scheme.sql).
- Documentación
Elaboración del diagrama BPMN 2.0 por carriles de roles, especificación y diagrama UML de Casos de Uso (CU-01 a CU-08),
matriz de evidencias, diseño de la Prueba Funcional Maestra (End-to-End OP-001) y catálogo de reglas para agentes inteligentes.
---
 
# Diagramas Generados
 
- BPMN: Modela el flujo operativo diario entre los seis actores del proceso, desde el diseño de la ruta hasta la emisión del payload ISA-95
```mermaid 
 flowchart TD
    %% POOL: TechAssembly S.A. - Ensamble de Gaming PC

    subgraph L1["Carril 1: Ingeniero de Procesos (Creador)"]
        START(("Inicio:<br/>Solicitud de ruta<br/>Gaming PC"))
        T1["Crear Hoja de Ruta RUTA-GAMING-PC<br/>en BORRADOR (3 etapas: Base, Energía, Gráficos)<br/>con materiales, recursos y Run Time"]
        G1{"¿Secuencia correlativa (C1)<br/>y al menos 1 operación (RN-11)?"}
        T1_FIX["Corregir secuencia,<br/>tiempos o materiales"]
        T2["Enviar Hoja de Ruta a<br/>EN_REVISION"]
    end

    subgraph L2["Carril 2: Jefe de Producción (Aprobador)"]
        T3["Revisar Hoja de Ruta<br/>(Segregación: Aprobador ≠ Creador, RN-12)"]
        G2{"¿Hoja de Ruta<br/>aprobada?"}
        T3_REJ["Devolver a BORRADOR<br/>con observaciones"]
        T4["Liberar Hoja de Ruta<br/>(Estatus: LIBERADA y vigente)"]
    end

    subgraph L3["Carril 3: Planeador de Producción"]
        T5["Crear Orden de Producción OP-001<br/>(Copia independiente de ruta, F3)"]
        G3{"¿Ruta LIBERADA/vigente (RN-14)<br/>y fechas en horizonte (C2)?"}
        T5_FIX["Ajustar fechas u<br/>horizonte de orden"]
        T6["Liberar Orden de Producción<br/>(Estatus: LIBERADA)"]
    end

    subgraph L4["Carril 4: Almacén (Issue for Production)"]
        T7["Filtrar Etapa 1 (Base) y verificar<br/>existencias en ALM-01 (4 componentes)"]
        G4{"¿Stock suficiente<br/>para Etapa 1?"}
        T7_BLK["Bloquear avance /<br/>Solicitar reabastecimiento"]
        T8["Despachar Etapa 1 desde ALM-01<br/>(Descuenta existencia y bloquea borrado F2)"]
        G5{"¿Cambiar almacén<br/>de Etapa 2 a ALM-02 (E2)?"}
        T9_ALM["Actualizar almacén de<br/>Etapa 2 a ALM-02"]
        T10["Despachar Etapa 2 (PowerSupply 750W)<br/>y luego Etapa 3 (GPU RTX)"]
    end

    subgraph L5["Carril 5: Producción (Técnicos de Ensamble)"]
        T11["Ejecutar ensamble secuencial:<br/>Etapa 1 -> Etapa 2 -> Etapa 3<br/>(Registrar ActualStartTime / ActualEndTime)"]
        T12["Registrar Producto Terminado<br/>(Receipt from Production: Gaming_PC)"]
    end

    subgraph L6["Carril 6: Finanzas y Sistema ERP / ISA-95"]
        G6{"¿Todas las etapas<br/>despachadas al 100%?"}
        T13["Cerrar Orden (CERRADA) y auditar<br/>costo_real vs costo_planificado"]
        T14["Generar y enviar evento JSON ISA-95<br/>(OperationsResponse + SegmentResponse)"]
        END(("Fin:<br/>Gaming PC en stock<br/>y costos conciliados"))
    end

    %% Flujo de secuencia
    START --> T1 --> G1
    G1 -->|No| T1_FIX --> T1
    G1 -->|Sí| T2 --> T3 --> G2
    G2 -->|No| T3_REJ --> T1
    G2 -->|Sí| T4 --> T5 --> G3
    G3 -->|No| T5_FIX --> T5
    G3 -->|Sí| T6 --> T7 --> G4
    G4 -->|No| T7_BLK --> G4
    G4 -->|Sí| T8 --> G5
    G5 -->|Sí| T9_ALM --> T10
    G5 -->|No| T10
    T10 --> T11 --> T12 --> G6
    G6 -->|No| T10
    G6 -->|Sí| T13 --> T14 --> END

    classDef event fill:#1e293b,stroke:#0f172a,stroke-width:2px,color:#fff;
    classDef task fill:#f8fafc,stroke:#334155,stroke-width:1.5px,color:#0f172a;
    classDef gateway fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#78350f;

    class START,END event;
    class T1,T1_FIX,T2,T3,T3_REJ,T4,T5,T5_FIX,T6,T7,T7_BLK,T8,T9_ALM,T10,T11,T12,T13,T14 task;
    class G1,G2,G3,G4,G5,G6 gateway;
```
- Casos de uso
Especifica las interacciones entre los actores humanos, el ERP y el integrador externo MES/ISA-95
```mermaid 
flowchart LR
    A1["👤 Ingeniero de Procesos<br/>(Creador)"]
    A2["👤 Jefe de Producción<br/>(Aprobador)"]
    A3["👤 Planeador de Producción"]
    A4["👤 Almacén"]
    A5["👤 Producción<br/>(Técnico de Ensamble)"]
    A6["👤 Finanzas / Costos"]
    EXT["🖥️ Sistema MES /<br/>Integrador ISA-95"]

    subgraph ERP["Sistema ERP — Módulo de Rutas (TechAssembly S.A.)"]
        CU1(["CU-01: Crear y editar<br/>Hoja de Ruta"])
        CU2(["CU-02: Aprobar, liberar o<br/>bloquear Hoja de Ruta"])
        CU3(["CU-03: Crear y liberar<br/>Orden de Producción"])
        CU4(["CU-04: Despachar materiales<br/>por etapa (Issue for Production)"])
        CU5(["CU-05: Cambiar almacén<br/>de etapa posterior"])
        CU6(["CU-06: Registrar ensamble y<br/>producto terminado"])
        CU7(["CU-07: Cerrar orden y<br/>auditar costos"])
        CU8(["CU-08: Emitir evento<br/>JSON ISA-95"])
    end

    A1 --- CU1
    A2 --- CU2
    A3 --- CU3
    A4 --- CU4
    A4 --- CU5
    A5 --- CU6
    A6 --- CU7

    CU5 -. "<<extend>>" .-> CU4
    CU7 -. "<<include>>" .-> CU8
    CU8 --- EXT

    classDef actor fill:#e2e8f0,stroke:#475569,stroke-width:1.5px,color:#0f172a;
    classDef uc fill:#eff6ff,stroke:#2563eb,stroke-width:1.5px,color:#1e3a8a;
    classDef ext fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#78350f;

    class A1,A2,A3,A4,A5,A6 actor;
    class CU1,CU2,CU3,CU4,CU5,CU6,CU7,CU8 uc;
    class EXT ext;
```

- Diagramas de flujo
```mermaid 
Mapea la trazabilidad de los nodos de validación de software implementados en el código y la base de datos
flowchart TD
    A(["Inicio: Trazado de rutas en ERP"])

    A --> B["1. Requerimientos funcionales"]
    B --> B1["Definir etapas como bloques lógicos secuenciales"]
    B1 --> B2["Asignar materiales y capacidades por etapa"]
    B2 --> B3["Calcular tiempos y fechas según Run Time"]
    B3 --> B4["Programar días de espera"]

    B4 --> C["2. Reglas de negocio"]
    C --> C1{"¿La secuencia usa números enteros y correlativos?"}
    C1 -->|Sí| C2{"¿Las fechas están dentro del horizonte de la orden?"}
    C1 -->|No| R["Corregir la configuración de la ruta"]
    C2 -->|No| R
    R --> B1
    C2 -->|Sí| C3{"¿Se completó el despacho de inventario previo?"}
    C3 -->|No| C4["Bloquear avance hasta completar el despacho"]
    C4 --> C3

    C3 -->|Sí| D["3. Pruebas unitarias"]
    D --> D1["Verificar guardado del maestro en Route Stage"]
    D1 --> D2["Verificar actualización de Total Run Time"]
    D2 --> D3["Verificar reenumeración al insertar una secuencia"]

    D3 --> E["4. Pruebas funcionales"]
    E --> E1["Crear y liberar una orden con 3 etapas"]
    E1 --> E1a["Verificar filtro de Etapa 1 en Issue for Production"]
    E1a --> E1b["Validar descuento correcto del inventario"]
    E1b --> E1c["Auditar costos al finalizar"]
    E1c --> E2["Probar cambio de almacén después de la Etapa 1"]

    E2 --> F["5. Integridad de los datos"]
    F --> F1{"¿Existen líneas huérfanas sin etapa?"}
    F1 -->|Sí| F1a["Corregir la asignación de las líneas"]
    F1a --> F1
    F1 -->|No| F2{"¿Se intenta borrar una etapa con movimientos en Released?"}
    F2 -->|Sí| F2a["Bloquear el borrado de la etapa"]
    F2 -->|No| F3["Verificar que la orden conserve su ruta original"]
    F2a --> F3
    F3 --> Z(["Fin de la revisión"])

    classDef main fill:#2c3e50,stroke:#34495e,stroke-width:2px,color:#fff;
    classDef category fill:#2980b9,stroke:#2980b9,stroke-width:2px,color:#fff;
    classDef item fill:#ecf0f1,stroke:#bdc3c7,stroke-width:1px,color:#2c3e50;

    class A,Z main;
    class B,C,D,E,F category;
    class B1,B2,B3,B4,C1,C2,C3,C4,R,D1,D2,D3,E1,E1a,E1b,E1c,E2,F1,F1a,F2,F2a,F3 item;
```
---
 
# Reglas de Negocio Definidas
 
Documentar las reglas principales.
Las reglas operativas del módulo se validan de forma cruzada entre la capa de base de datos (Scheme.sql) y la lógica de aplicación en Python (rutas_erp.py)

RN-09: Restricción por tipo de material - Solo permite asignar hojas de ruta a artículos con tipo FABRICADO (Gaming_PC); rechaza materiales COMPRADO. 

RN-10: Restricción por tipo de material - Impide el traslape de rangos [lote_minimo, lote_maximo] entre hojas de ruta distintas para el mismo producto.

RN-11: Contenido mínimo en ruta - Bloquea el envío a EN_REVISION o LIBERADA si la hoja de ruta carece de operaciones registradas.

RN-12: Segregación de funciones - Exige que el aprobador (aprobado_por) sea un usuario distinto al creador (creado_por), con marca liberado_en.

RN-17: Justificación de bloqueo/baja - Exige registrar un motivo no vacío en hoja_ruta_historial al pasar a BLOQUEADA u OBSOLETA.

C1: Secuencia correlativa entera - La secuencia de etapas debe usar enteros correlativos iniciando en 1 (1, 2, 3...) sin decimales ni saltos.

D3: Inserción intermedia segura - Al insertar una etapa intermedia, el sistema reenumera automáticamente las siguientes (+1) sin colisión.

D2: Total Run Time dinámico - Suma automáticamente el tiempo de preparación y ejecución de todas las etapas en tiempo_total_min.

B3 / B4: Programación de fechas - Convierte minutos a días hábiles bajo jornada de 480 min/día (ceil(min / 480)) y añade dias_espera.

C2: Horizonte de orden - Las fechas calculadas de las etapas no pueden sobrepasar el horizonte fecha_fin de la orden de producción.

RN-14: Vigencia de ruta en orden -  La orden solo puede crearse con una hoja de ruta en estatus LIBERADA y vigente a su fecha_inicio.

E1: Orden liberada para despacho - mpide despachar materiales (Issue for Production) si la orden está en PLANIFICADA, CERRADA o CANCELADA.

C3 / C4: Bloqueo secuencial estricto - Bloquea el despacho de la etapa N si alguna etapa previa (< N) no ha completado el 100% de su cantidad planificada.

E1a / E1b: Filtro y control de stock - El despacho solo muestra componentes de la etapa activa, descuenta existencia y bloquea saldos negativos.

E2: Reasignación de almacén - Solo permite cambiar el almacén de etapas posteriores (>=2) tras haber completado al 100% el despacho de la Etapa 1.

F1: Prevención de líneas huérfanas - Toda línea de material o recurso debe estar asociada obligatoriamente a una etapa válida (orden_produccion_etapa_id).

F2: Protección de etapas con avance -  Bloquea la eliminación de una etapa en una orden LIBERADA si ya cuenta con registros de despacho asociados.

F3 / RN-15: Inmutabilidad de la ruta - La orden genera una copia independiente de la ruta; cambios posteriores en el maestro no alteran órdenes activas.

E1c / CIE: Conciliación y cierre - Exige 100% de despachos para pasar a CERRADA y audita la variación entre costo_real y costo_planificado.

---
 
# KPIs Propuestos
KPI-01 / Eficiencia del Tiempo de Ciclo / Productividad / >= 95% / Por orden

KPI-02 / Cumplimiento de Entrega (OTD) / Servicio / >= / Mensual

KPI-03 / Variación de Costo de Producción / Finanzas / 0% +- 2% / Por orden

KPI-04 / Cumplimiento de Despacho (OTIF) / Almacén / >=95 /  Semanal

KPI-05 / Tasa de Reasignación de Almacén / Abastecimiento / <=5 / Mensual

KPI-06 / Tiempo de Liberación de Ruta / Gobernanza / <=24hrs / Mensual

KPI-07 / Índice de Integridad Operativa / Calidad Datos / 100%
 
---
 
# Relación con IA
 
Se establecieron cuatro decisiones automatizables mediante agentes inteligentes dentro del ERP, complementando la investigación 
de generación y verificación de código con LLMs (investigacion_llm_rutas.md)
1. Almacén — Reasignación autónoma de almacén en vuelo (Regla E2):
-Condición: Si la orden está LIBERADA, la Etapa_1_Base fue despachada al 100%, el stock de un componente de la etapa siguiente
(ej. PowerSupply_750W) en ALM-01 es menor a cantidad_planificada y existe stock en un almacén alterno (ALM-02).
-Acción del Agente: Sugiere o ejecuta el cambio de almacén de Etapa_2_Energia a ALM-02 y emite la orden de surtido dirigida para evitar paros de línea.

2. Producción y Almacén — Alerta preventiva de bloqueo secuencial (Regla C3):
-Condición: Si una orden LIBERADA está a <=24 horas de iniciar la etapa N según su calendario y la etapa N-1 tiene componentes pendientes de despacho o existencias
insuficientes en almacén.
-Acción del Agente: Genera una alerta crítica de riesgo de cuello de botella y emite una solicitud prioritaria de reabastecimiento o transferencia entre almacenes.

3. Planeación — Predicción de desvío en tiempos y horizonte (Reglas B3/B4/C2):
-Condición: Si el tiempo real reportado en el evento ISA-95 (ActualEndTime - ActualStartTime) excede el tiempo_ejecucion_min planificado y la proyección de las etapas restantes supera el horizonte
fecha_fin de la orden.
-Acción del Agente: Notifica al planeador el riesgo de entrega tardía y propone una reprogramación de turnos o reasignación de estaciones de trabajo antes de generar retrasos hacia el cliente.

4. Finanzas e Integración — Auditoría automatizada de cierre y disparo ISA-95 (Reglas E1c/F1):
-Condición: Si la orden completó el 100% de despachos, no existen líneas huérfanas y la variación de costos es <=2%.
-Acción del Agente: Aprueba el cierre contable (estatus = 'CERRADA'), dispara la generación y envío del payload JSON ISA-95 al sistema MES y archiva el expediente de la orden; si la variación supera el umbral, bloquea el cierre
y turna a revisión manual.

 
---
 
# Relación con Base de Datos
 
1. Estructura de Tablas Requeridas en PostgreSQL (Scheme.sql)

-Seguridad y Roles: rol, usuario (soporte de segregación Creador/Aprobador).

-Catálogos Base: almacen, material (FABRICADO vs COMPRADO), existencia (stock por almacén), centro_trabajo, recurso, etapa_ruta (maestro de Route Stages).

-Estructura Maestra: hoja_ruta, hoja_ruta_operacion, hoja_ruta_operacion_material, hoja_ruta_operacion_recurso, hoja_ruta_asignacion, hoja_ruta_historial.

-Órdenes y Transaccionalidad: orden_produccion, orden_produccion_etapa, orden_produccion_linea, despacho_produccion

2. Especificación de Consultas Clave

Consulta 1 — Hojas de ruta vigentes y liberadas por material y tamaño de lote:

Proceso: Planeación y apertura de órdenes de producción.

Datos necesarios: material_id, cantidad solicitada, fecha planificada.

Lógica SQL: Filtra en hoja_ruta por estatus = 'LIBERADA', fecha actual dentro de vigente_desde, vigente_hasta y rango de lote 
en hoja_ruta_asignacion que cubra la cantidad demandada.

Consulta 2 — Materiales con riesgo de desabasto por almacén y etapa activa:
Proceso: Despacho escalonado (Issue for Production).

Datos necesarios: orden_produccion_id, secuencia de etapa activa.

Lógica SQL: Cruza orden_produccion_linea con existencia por material_id y almacen_id, 
alertando líneas donde existencia.cantidad < (cantidad_planificada - cantidad_despachada).

Consulta 3 — Auditoría de variación de costo y balance de cierre:
Proceso: Cierre contable y emisión de eventos ISA-95.

Datos necesarios: orden_produccion_id.

Lógica SQL: Compara costo_planificado contra costo_real en orden_produccion, desglosando consumos unitarios desde 
despacho_produccion y confirmando cero líneas huérfanas en orden_produccion_linea.
 
---
 
# Evidencias
 
rutas_erp.py (Lógica de Negocio): Implementación de clases de datos (Ruta, Etapa, Orden, Linea, Inventario) y 
funciones de negocio que validan secuencias correlativas, cálculo de fechas bajo jornada de 480 min/día, despacho escalonado, 
cambio de almacén tras la Etapa 1 y auditoría de costos.   

test_rutas_erp.py (Suite de Pruebas Unitarias): 27 pruebas unitarias aprobadas al 100% (unittest/pytest) cubriendo los nodos 
B3, B4, C1–C4, D1–D3, E1–E2 y F1–F3 sobre el ensamble del Gaming PC.   

investigacion_llm_rutas.md (Benchmarking de IA): Evaluación comparativa de modelos LLM 
(Claude Sonnet 5.5, Fable 5.2, Gemini 4 Carbon) analizando fidelidad al diagrama, costo por millón de tokens, 
manejo de contexto largo y capacidad de generación de código ejecutable.   

Scheme.sql (Esquema DDL PostgreSQL): Script con 16 tablas relacionales, llaves primarias/foráneas, restricciones CHECK, 
índices de rendimiento y 8 triggers en PL/pgSQL que blindan la integridad de datos a nivel base de datos.   

172122_gaming_pc_ruta_isa95.json (Propuesta Extendida ISA-95): Payload de integración con detalle de operaciones, secuencias, 
desglose de uso de materiales y registro de eventos (EventLog) para depuración interna.   

178218PcGaming.json (Payload ISA-95 Oficial): Mensaje estandarizado de cierre (OperationsResponse) con 3 SegmentResponse, 
trazabilidad de marcas de tiempo cronológicas (ActualStartTime / ActualEndTime), consumos en MaterialActual y 
recepción de producto en MaterialProducedActual.   

Rutas.md (Diagrama de Nodos Técnicos): Diagrama de flujo en Mermaid que vincula los requerimientos funcionales, 
reglas de negocio, pruebas unitarias, pruebas funcionales e integridad de datos.   

image_de1f77.png y 178218-Materials Requirements Planning.docx: Evidencias de laboratorio en SAP Business 
One validando el comportamiento de listas de materiales con rutas multinivel, explosión MRP y el bloqueo de 
actualización directa en órdenes liberadas (ODBC -1029). 

# Documentación 

Proyecto: Proyecto Integrador Inteligente ERP — Módulo de Rutas (Route Stages)

Empresa simulada: TechAssembly S.A.

Producto de referencia: Gaming PC (Gaming_PC)

Matrícula: 178218

1. Descripción Funcional del Módulo de Rutas

El módulo de Rutas gestiona la manufactura secuencial de productos de fabricación propia mediante etapas operativas
(Route Stages), reemplazando listas planas de materiales por un flujo controlado desde el diseño de la receta hasta el cierre
contable y la emisión de eventos ISA-95.

El funcionamiento se articula en cinco bloques operativos:

Gestión y gobernanza de la Hoja de Ruta (hoja_ruta): Permite al INGENIERO_PROCESOS estructurar la ruta RUTA-GAMING-PC en 
estatus BORRADOR dividiendo los 6 componentes en tres etapas correlativas (Etapa_1_Base: 90 min, Etapa_2_Energia: 60 min 
y Etapa_3_Graficos: 60 min; total 210 min). El sistema restringe la asignación a materiales de tipo FABRICADO, evita 
traslapes de rangos de lote, exige al menos una operación antes de revisión y aplica segregación de funciones obligando 
a que el JEFE_PRODUCCION (distinto al creador) apruebe y libere la ruta.

Planeación y creación de Órdenes de Producción (orden_produccion): El PLANEADOR genera la orden (ej. OP-001 para 2 Gaming_PC) 
seleccionando una hoja de ruta LIBERADA y vigente. Al crearse, el sistema realiza una copia independiente de las etapas y 
líneas para que cambios futuros en el maestro no afecten órdenes en curso, y calcula automáticamente 
las fechas por etapa considerando una jornada de 480 min/día y los días de espera dentro del horizonte fecha_inicio, fecha_fin.

Despacho escalonado de inventario (Issue for Production): Una vez que la orden cambia de PLANIFICADA a LIBERADA, 
Almacén despacha los componentes filtrando por etapa. El sistema bloquea el avance a una etapa posterior si la 
etapa previa no está despachada al 100%, valida existencias suficientes sin permitir saldos negativos, impide 
exceder la cantidad planificada y habilita el cambio de almacén origen (ej. de ALM-01 a ALM-02) únicamente para 
etapas >= 2 tras completar la Etapa 1.

Integridad, cierre y auditoría de costos: Cada despacho acumula cantidad * costo_unitario en costo_real. 
El sistema impide guardar líneas huérfanas sin etapa padre y bloquea la eliminación de etapas con movimientos en órdenes 
liberadas. Al completarse todos los despachos, Finanzas cierra la orden (CERRADA) y concilia costo_real contra costo_planificado.

Interoperabilidad ISA-95 y soporte inteligente: Al cierre se genera un payload JSON (OperationsResponse) en estado Completed 
con los tres SegmentResponse, sus marcas ActualStartTime/ActualEndTime, los consumos en MaterialActual y el alta de Gaming_PC 
en MaterialProducedActual. Sobre esta base operan consultas SQL de monitoreo (riesgo de desabasto, vigencia, 
desviación de costos) y reglas para agentes inteligentes (reasignación de almacén en vuelo, alertas de bloqueo secuencial, 
detección de desvíos de Run Time y auditoría automática de cierre).

2. Registro de Evidencias

image_de1f77.png: Orden de Producción (C00016) con 3 Route Stages (Assembly, Paint, Padding) y diagnóstico del error ODBC -1029.

178218-Materials Requirements Planning.docx: Flujo completo de MRP (inventario inicial, PO abierta, Sales Order, Forecast P5F1 y lote mínimo de pedido).

Rutas.md: Flujo técnico de requerimientos, reglas de negocio, pruebas unitarias, funcionales e integridad (B1–F3).

Scheme.sql: Esquema relacional completo (roles, catálogos, hoja_ruta, orden_produccion, despacho_produccion, índices y 8 triggers).

rutas_erp.py: Implementación ejecutable de las reglas de negocio, programación de fechas, despacho escalonado y auditoría de costos.

test_rutas_erp.py:Batería de 27 pruebas unitarias (unittest/pytest) cubriendo secuencia, maestro, fechas, despacho e integridad sobre Gaming_PC.

investigacion_llm_rutas.md: Comparativa de LLMs, matriz de trazabilidad nodo-función-prueba, prompt de referencia y rúbrica de evaluación.

178218PcGaming.json y 172122_gaming_pc_ruta_isa95.json: Estructuras ISA-95 (OperationsResponse / SegmentResponse) con timestamps y materiales para Gaming_PC.

3. Resultados Obtenidos
Resultados de Pruebas Unitarias y Prueba Funcional Maestra

Pruebas unitarias (test_rutas_erp.py): Ejecución satisfactoria de 27 de 27 pruebas (100% aprobadas) validando los nodos B3, B4, C1–C4, D1–D3, E1–E2 y F1–F3 sobre el escenario de Gaming_PC.

Prueba Funcional Maestra (End-to-End OP-001)
Se confirmó la creación y liberación de OP-001 para 2 Gaming_PC con copia inmutable de RUTA-GAMING-PC (3 etapas, 210 min totales).

Se comprobó el rechazo automático al intentar despachar la Etapa 2 antes de completar la Etapa 1 y al intentar borrar la Etapa 1 tras registrar movimientos.

Se validó el cambio de almacén de Etapa_2_Energia a ALM-02 después de completar la Etapa 1, descontando PowerSupply_750W de ALM-02 sin alterar ALM-01.

Al finalizar la orden (CERRADA), la auditoría de costos arrojó costo_planificado = $2,330, costo_real = $2,330 y diferencia = $0.

El evento JSON ISA-95 se validó con coherencia cronológica (08:00 a 13:00 UTC), 3 SegmentResponse completados y el ingreso de Gaming_PC en MaterialProducedActual.


---
 
# Resultado Obtenido
La implementación de este módulo aporta al ERP Inteligente una solución de manufactura avanzada que transforma un proceso de 
ensamble plano y vulnerable en un flujo industrial controlado, medible y automatizado:   

-Control físico y de inventario: Se erradicó el riesgo de surtido ciego y acumulación de materiales costosos en piso de 
producción mediante el despacho escalonado por etapas (C3), protegiendo el inventario ante faltantes gracias a la 
reasignación en vuelo a almacenes alternos (E2).   

-Integridad transaccional y contable: Se garantizó la cuadratura financiera al 100% entre costos planificados y 
costos reales acumulados por despacho (E1c), blindando la base de datos contra líneas huérfanas (F1), 
borrado accidental de etapas con movimientos (F2) y alteraciones retroactivas en órdenes en curso (F3).   

-Interoperabilidad bajo estándar industrial: La emisión del payload JSON compatible con ISA-95 (B2MML) asegura que el 
ERP se comunique de forma limpia y transparente con sistemas MES, líneas de ensamble automatizadas o lagos de datos 
industriales sin acoplamientos propietarios.   

-Habilitación de decisiones autónomas con IA: La formalización de reglas operativas sienta las bases para que agentes 
inteligentes ejecuten acciones preventivas (reasignaciones de almacén, detección de riesgos de desabasto y 
reprogramación por desvíos en Run Time) antes de que se presenten paros de línea o incumplimientos en la fecha de 
entrega comprometida. 
