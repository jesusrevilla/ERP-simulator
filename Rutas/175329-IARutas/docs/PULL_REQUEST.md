Título del Pull Request:

```
[Entrega Final] 175329 - Agente de Detección de Cuellos de Botella en Rutas
```

Base: `jesusrevilla/ERP-simulator` → `development`
Compare: `175329/ERP-simulator` → `feature/175329`

Cuerpo del Pull Request (copiar desde aquí; cambiar `<numero-del-issue>`):

---

# Resumen

Agente para el módulo de Rutas que detecta cuellos de botella en los centros de trabajo de las hojas de ruta. Carga rutas, operaciones, centros y órdenes en un grafo de conocimiento en Neo4j y calcula con Cypher la carga contra la capacidad de cada centro y la etapa limitante de cada ruta. Con un sistema experto de reglas y un planificador propone reasignar, reprogramar o escalar, aplica una regla de aprobación y guarda sus decisiones en el grafo.

Closes #<numero-del-issue>

# Actividades Realizadas

- Investigación: requerimientos de `Rutas.md`, `Scheme.sql` y JSON ISA-95 del equipo; capacidad contra carga y Teoría de Restricciones; sistemas expertos con encadenamiento hacia adelante.
- Diseño: grafo `HojaRuta`–`Operacion`–`CentroTrabajo`–`OrdenProduccion`–`Decision`; reglas R01–R08; ciclo de planeación con resolución de conflictos por saturación y saliencia.
- Implementación: 9 archivos Cypher, agente en Python (`agente_cuellos_botella.py`, `grafo.py`, `calculo.py`, `reglas.py`, `planificador.py`) y workflow `.github/workflows/agente_rutas_175329.yml` con servicio Neo4j.
- Pruebas: 21 pruebas unitarias (cálculo, cada regla y planificador) y 4 de integración contra Neo4j (Cypher igual al cálculo de referencia, estructura del grafo, carga idempotente y decisiones guardadas).

# Evidencias

- Ejecución en GitHub Actions: https://github.com/175329/ERP-simulator/actions/runs/46366581330
- Reporte contra Neo4j: `Rutas/175329-IARutas/evidencias/reporte_neo4j.md` (también en el artefacto `evidencias-agente-rutas-175329`)
- Resultados de pruebas en CI: `evidencias/pruebas_unitarias_ci.txt` (21 aprobadas) y `evidencias/pruebas_integracion_ci.txt` (4 aprobadas contra Neo4j)
- Reporte en modo memoria: `Rutas/175329-IARutas/evidencias/reporte_memoria.md`
- Capturas: `Rutas/175329-IARutas/evidencias/capturas/`

Resultado del escenario SEM-2026-50:

| Ciclo | Regla | Acción | Estado |
|---|---|---|---|
| 1 | R05 | Reprogramar OP-104 por CT-GRA-01 al 143.3 % | Aprobada automática |
| 2 | R04 | Mover Etapa_1_Base de OP-102 de CT-ENS-01 (128.9 %) a CT-ENS-02 | Requiere aprobación del jefe de producción |
| 3 | R05 | Reprogramar OP-105 por CT-GRA-01 | Requiere aprobación del planeador |
| 4 | R06 | Escalar CT-GRA-01 (105.3 %): 1.58 h extra ≈ $522.50 | Escalada |

# Resultado Obtenido

El módulo de Rutas ahora tiene un agente que revisa la capacidad de los centros de trabajo antes de que la producción se atrase. Complementa los demás trabajos del módulo (validación de reglas, ciclo de vida de la hoja de ruta, MongoDB y BPMN) y reutiliza la ruta Gaming PC y la estructura de `Scheme.sql`. Las decisiones quedan en Neo4j como conocimiento consultable, y cada consulta Cypher se valida en CI contra un cálculo de referencia.
