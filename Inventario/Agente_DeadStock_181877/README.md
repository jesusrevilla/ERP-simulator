# Agente de Inventario Inmovilizado y Obsolescencia (Dead Stock)

**Matrícula:** 181877  **Tema:** Inventario  **Issue:** #422

## Descripción

Agente inteligente basado en un **sistema experto (reglas SI–ENTONCES)** y un **Knowledge Graph en Neo4j**
que detecta el inventario que lleva demasiado tiempo sin moverse, calcula el capital que tiene
inmovilizado y decide qué hacer con él: alertar, recomendar una promoción, transferirlo a otro
almacén, liquidarlo, frenar compras innecesarias y escalar a Finanzas.

### Problema que resuelve

Los artículos que no se venden ni se consumen ocupan espacio, congelan dinero y pierden valor.
Sin este agente, el ERP sigue comprándolos y nadie se entera hasta el inventario físico anual.

## Reglas de negocio (base de conocimiento)

| Días sin movimiento | Categoría      | Acción del agente |
|---------------------|----------------|-------------------|
| 0 – 90              | ACTIVO         | Ninguna |
| 91 – 180            | LENTO          | Alerta + recomendar promoción o descuento |
| 181 – 365           | INMOVILIZADO   | Alerta + transferir a un almacén con demanda (si no hay, liquidar) |
| más de 365          | OBSOLETO       | Alerta + liquidar o dar de baja |

Reglas adicionales:

- **R5 – Revisión de compras:** si un artículo INMOVILIZADO u OBSOLETO tiene órdenes de compra abiertas,
  cada orden se marca para revisión (`REVISAR_OC`).
- **R6 – Escalamiento:** si el capital inmovilizado (stock × costo) supera **$20,000**, se escala a Finanzas
  con una provisión sugerida (25 % inmovilizado, 50 % obsoleto).
- Los días sin movimiento se cuentan desde la **última salida**; si el artículo nunca ha salido,
  desde su **primera entrada**.

## Modelo del Knowledge Graph

Las etiquetas llevan el prefijo `DS_` para no mezclarse con los nodos de otros agentes del proyecto.

```
(:DS_Articulo {itemCode, nombre, costo})
        │ STOCK_EN {cantidad}
        ▼
(:DS_Almacen {codigo, nombre})

(:DS_Movimiento {id, tipo: ENTRADA|SALIDA, cantidad, fecha, inmutable})
        ├── AFECTA ──────────► (:DS_Articulo)
        └── REGISTRADO_EN ───► (:DS_Almacen)

(:DS_OrdenCompra {numero, estado}) ── INCLUYE {cantidad} ──► (:DS_Articulo)

(:DS_Articulo) ── GENERA_ALERTA ──► (:DS_Alerta {almacen, categoria, accion, detalle, fecha})
```

## Archivos

| Archivo | Contenido |
|---------|-----------|
| `crear_grafo.cypher` | Crea el grafo con datos de prueba (7 artículos, 3 almacenes, movimientos y órdenes de compra) |
| `consultas.cypher` | Consultas del agente: datos de entrada, aging, capital inmovilizado, órdenes a revisar, alertas y visualización |
| `agente.py` | Agente: lectura del grafo, motor de reglas, reporte y escritura de alertas en Neo4j |
| `test_agente.py` | Pruebas unitarias y funcionales (pytest) |
| `evidencias/` | Capturas de ejecución |

## Instalación y ejecución

```bash
pip install neo4j pytest
```

### 1. Sin Neo4j (modo demostración)

```bash
python agente.py --demo
```

### 2. Con Neo4j

1. Crear una base de datos en Neo4j Aura (gratis) o Neo4j Desktop.
2. En Neo4j Browser, ejecutar el contenido de `crear_grafo.cypher`.
3. Configurar las variables de entorno y ejecutar el agente:

```bash
# Linux / Mac
export NEO4J_URI="neo4j+s://xxxx.databases.neo4j.io"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="tu_password"

# Windows (PowerShell)
$env:NEO4J_URI="neo4j+s://xxxx.databases.neo4j.io"
$env:NEO4J_USER="neo4j"
$env:NEO4J_PASSWORD="tu_password"

python agente.py
```

4. Ver las alertas generadas con la consulta **C5** de `consultas.cypher`.

### 3. Pruebas

```bash
pytest -v
```

| Prueba | Qué verifica |
|--------|--------------|
| PU01 | Artículo con 45 días sin movimiento → ACTIVO |
| PU02 | Artículo con 200 días sin movimiento → INMOVILIZADO |
| PU03 | 20 piezas × $150 → capital inmovilizado $3,000 |
| PF01 | Artículo obsoleto con orden de compra abierta → la orden se marca para revisión |
| PF02 | Capital inmovilizado mayor a $20,000 → escalamiento a Finanzas |
| Extras | Límites de cada rango, transferir vs. liquidar, artículos activos sin acciones, escenario completo |

## Resultado esperado con los datos de prueba

| Artículo | Almacén | Días | Categoría | Decisiones |
|----------|---------|------|-----------|------------|
| A001 Tornillo M6 | ALM-CEN | 10 | ACTIVO | — |
| A002 Monitor 24" | ALM-CEN | 120 | LENTO | Alerta, promoción |
| A003 Teclado mecánico | ALM-CEN | 200 | INMOVILIZADO | Alerta, transferir a ALM-NTE, escalar |
| A004 Cable VGA | ALM-CEN | 500 | OBSOLETO | Alerta, liquidar, revisar OC-1003, escalar |
| A005 Impresora matriz | ALM-CEN | 450 | OBSOLETO | Alerta, liquidar, revisar OC-1001, escalar |
| A006 Mouse inalámbrico | ALM-CEN | 230 | INMOVILIZADO | Alerta, transferir a ALM-NTE |
| A007 Disco IDE 80GB | ALM-SUR | 900 | OBSOLETO | Alerta, liquidar |

**Capital inmovilizado total:** $113,650.00

## Evidencias

### Ejecución del agente (modo demostración)
![Reporte del agente](evidencias/ejecucion_agente_1.png)
![Decisiones y resumen](evidencias/ejecucion_agente_2.png)

### Pruebas aprobadas (11 passed)
![Pruebas](evidencias/pruebas.png)

### Knowledge Graph en Neo4j Aura (29 nodos, 44 relaciones)
![Grafo en Neo4j](evidencias/grafos_neo4j.png)
![Neo4j](evidencias/neo4.png)
