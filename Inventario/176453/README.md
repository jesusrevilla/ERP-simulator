# Agente Inteligente de Clasificacion ABC-XYZ, Rotacion (DIO) y Lotes Economicos (EOQ)

- **Alumna:** Sayra Miritza Ibarra Torres
- **Matricula:** 176453
- **Modulo asignado:** Inventario (`ERP-simulator` - TechAssembly S.A.)
- **Issue:** `#430`
- **Rama de trabajo:** `feature/176453`

---

## 1. Descripcion del Problema

En la operacion diaria del almacen de componentes de TechAssembly S.A. (`Gaming PC`), los articulos activos suelen administrarse con politicas uniformes de reposicion. Esto genera dos desequilibrios financieros y operativos:
- Acumulacion de capital de trabajo y alto costo de almacenamiento en componentes con exceso de dias de cobertura (**sobreinventario activo**).
- Baja cobertura en componentes estrategicos que sostienen la linea de ensamble, ademas de tamanos de lote de compra desalineados frente al costo por orden.

---

## 2. Arquitectura de la Solucion

El agente combina un **Knowledge Graph en Neo4j**, un modulo cuantitativo de inventarios, un **Sistema Experto** basado en reglas por cuadrante y un **Planificador bajo restricciones**:

```text
eventos_abc_xyz_176453.json
          │
          ▼
AgenteRotacionABCXYZ (Python)
  ├── 1. Clasificacion Pareto ABC + Variabilidad XYZ
  ├── 2. Metricas: Rotacion Anual, DIO, Holding Cost y EOQ
  ├── 3. Sistema Experto (Reglas por cuadrante AX-CZ)
  ├── 4. Planificador de Lotes (Presupuesto y Capacidad)
  └── 5. Persistencia y Consultas en Neo4j (Cypher)
```

### Archivos incluidos en `Inventario/176453/`

| Archivo | Descripcion |
| :--- | :--- |
| `agente_abc_xyz_176453.py` | Implementacion principal del agente, reglas del sistema experto, planificador y conector Neo4j. |
| `modelo_abc_xyz_176453.cypher` | Modelo de nodos, relaciones y consultas analiticas Cypher para Neo4j. |
| `eventos_abc_xyz_176453.json` | Dataset de entrada alineado a ISA-95 con historial de consumos, costos y limites del almacen. |
| `test_agente_176453.py` | Suite de pruebas unitarias y de integracion en `pytest`. |
| `evidencias/ejecucion_agente_176453.txt` | Registro de ejecucion del agente y resultado de las pruebas. |

Adicionalmente, el flujo de integracion continua se encuentra en `.github/workflows/inventario_176453.yml`.

---

## 3. Modelo Matematico y Matriz ABC-XYZ

1. **Clasificacion ABC (Pareto por valor de consumo anual):**
   - `A`: Hasta 80% del valor acumulado de consumo anual.
   - `B`: Entre 80% y 95% acumulado.
   - `C`: Restante 5% del valor acumulado.
2. **Clasificacion XYZ (Coeficiente de variacion $CV = \sigma / \mu$):**
   - `X`: Demanda estable (`CV <= 0.25`).
   - `Y`: Variabilidad moderada (`0.25 < CV <= 0.50`).
   - `Z`: Demanda erratica o intermitente (`CV > 0.50`).
3. **Indicadores de desempeno:**
   - **Rotacion anual:** `consumo_anual / stock_actual`
   - **DIO (Days Inventory Outstanding):** `stock_actual / (consumo_anual / 365)`
   - **Costo de mantenimiento anual:** `stock_actual * costo_unitario * tasa_mantenimiento_anual`
   - **EOQ (Modelo de Wilson):** $\sqrt{\frac{2 \cdot D \cdot S}{C \cdot i}}$

---

## 4. Reglas del Sistema Experto y Planeacion

| Cuadrante | Politica Recomendada | Rango DIO Objetivo |
| :--- | :--- | :--- |
| `AX` | Revision Continua EOQ | 15 - 35 dias |
| `AY` | EOQ con Margen de Variabilidad | 20 - 45 dias |
| `AZ` | Compra Bajo Demanda / Contrato Marco | 10 - 30 dias |
| `BX` | Revision Periodica EOQ | 20 - 55 dias |
| `BY` | Min-Max Dinamico | 25 - 60 dias |
| `BZ` | Compra Consolidada Bajo Pedido | 15 - 40 dias |
| `CX` | Suministro Programado Estandar | 30 - 90 dias |
| `CY` | Min-Max Estatico | 30 - 90 dias |
| `CZ` | Compra Ocasional / Sin Stock Excedente | 10 - 45 dias |

El **Sistema Experto** evalua cobertura (`OPTIMO`, `COBERTURA_BAJA`, `SOBREINVENTARIO`, `SIN_EXISTENCIA`), verifica si la politica vigente coincide con la recomendada y decide entre `APROBACION`, `RECOMENDACION` o `ESCALAMIENTO`. Posteriormente, el **Planificador** asigna lote `0` a articulos en sobrecobertura y ajusta gradualmente los lotes de menor criticidad hasta respetar el presupuesto maximo (`$1,050,000.00`) y la capacidad del almacen (`620` unidades).

---

## 5. Grafo de Conocimiento en Neo4j

El script `modelo_abc_xyz_176453.cypher` modela las siguientes entidades y relaciones:
- `(:ProductoEnsamble)-[:REQUIERE]->(:Articulo)`
- `(:Almacen)-[:ALMACENA]->(:Articulo)`
- `(:Articulo)-[:CLASIFICADO_ABC]->(:CategoriaABC)`
- `(:Articulo)-[:TIENE_VARIABILIDAD]->(:PatronXYZ)`
- `(:Articulo)-[:APLICA_POLITICA]->(:PoliticaInventario)`

---

## 6. Ejecucion Local y en GitHub Actions

### Ejecucion local
```bash
python Inventario/176453/agente_abc_xyz_176453.py
pytest -v Inventario/176453/test_agente_176453.py
```

### Ejecucion automatizada (GitHub Actions)
El workflow `.github/workflows/inventario_176453.yml` levanta un contenedor `neo4j:5.26-community`, carga el modelo Cypher, ejecuta `agente_abc_xyz_176453.py` sincronizando los resultados al grafo y corre la suite `pytest`.
