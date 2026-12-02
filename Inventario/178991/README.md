# Agente de Valuacion FIFO y Conciliacion Inmutable de Inventario

- **Alumno:** Jesús Olaf Coronado Noriega
- **Matrícula:** 178991
- **Tema Asignado:** Inventario
- **Issue vinculado:** #418

## Descripcion General

Este modulo implementa un agente para el area de Inventario enfocado en resolver tres problemas operativos que ocurren al registrar entradas, salidas y conteos fisicos en el ERP:

1. **Valuacion por capas reales de inventario:** Calcula el costo de cada salida tomando las capas de compra en orden de antiguedad (`FIFO`), recalculando el `Costo Promedio Movil` ante nuevas recepciones o comparando variaciones frente al `Costo Estandar`.
2. **Inmutabilidad de documentos (RN03):** Impide editar o eliminar directamente un movimiento ya aplicado. Cuando se requiere corregir o cancelar una operacion, genera un `DocumentoReversion` enlazado al folio original restaurando las capas afectadas sin borrar el historial.
3. **Conciliacion de conteo fisico y cuadre contable (ID03):** Compara las existencias del sistema por almacen contra el conteo fisico, planea el ajuste sobre las capas mediante Busqueda de Costo Uniforme (`UCS`) y decide si aplicar el ajuste automatico (dentro del margen de tolerancia) o escalarlo a supervision. Ademas valida que los cargos y abonos de la poliza contable coincidan con el movimiento antes de confirmar cualquier cambio.

## Modelo del Grafo en Neo4j

```mermaid
graph LR
    A["ArticuloInv"] -->|TIENE_CAPA| C["CapaCosto"]
    C -->|UBICADA_EN| W["AlmacenInv"]
    C -->|COMPRADA_A| P["ProveedorInv"]
    M["MovimientoInventario"] -->|AFECTA_ARTICULO| A
    M -->|CONSUME_CAPA| C
    M -->|GENERA_POLIZA| J["AsientoContable"]
    R["DocumentoReversion"] -->|CANCELA_A| M
    F["ConteoFisico"] -->|CONTEO_DE| A
    F -->|EN_ALMACEN| W
```

## Reglas de Negocio y Algoritmos Utilizados

- **Validacion de catalogo y existencias (ID01):** Solo permite operar articulos existentes con estado `Activo` y bloquea salidas que dejen inventario negativo en el almacen solicitado.
- **Consumo FIFO y Promedio Movil:** Ordena las capas activas por `fechaEntrada` ascendente para descontar primero las unidades mas antiguas y obtener el costo exacto por lote de compra, ademas de emitir alerta si una nueva compra rebasa en mas de 15% el costo estandar.
- **Inmutabilidad y reversion (RN03):** El metodo `modificar_movimiento_directo` rechaza cualquier intento de cambio sobre un folio aplicado; `revertir_movimiento` registra un folio `REV-*`, restituye las unidades a sus capas originales y emite la contrapoliza.
- **Planeacion de ajustes con UCS:** En diferencias negativas de conteo fisico, `planear_ajuste_capas_ucs` explora el espacio de estados de las capas del almacen para cubrir el faltante respetando la antiguedad y minimizando desviaciones de valuacion. Si la diferencia supera el porcentaje de tolerancia configurado (5%), detiene el ajuste y escala la incidencia a supervision.
- **Sincronizacion contable (ID03):** Verifica partida doble (`totalCargo == totalAbono == costoTotal`). Si detecta descuadre, ejecuta rollback sin afectar los saldos de las capas.

## Consultas Cypher Incluidas

En `modelo_valuacion_178991.cypher` se incluyen la carga del grafo base y 5 consultas:

1. Capas con saldo disponible por almacen ordenadas por fecha para surtido FIFO.
2. Resumen de existencias, valor total en capas y promedio ponderado por SKU.
3. Historial de movimientos cancelados mediante `DocumentoReversion` validando `RN03`.
4. Deteccion de descuadres entre el costo del movimiento y su `AsientoContable` (`ID03`).
5. Comparativa entre existencia en capas del sistema y registros de `ConteoFisico`.

## Estructura de Archivos

- `Inventario/178991/modelo_valuacion_178991.cypher`: creacion de nodos, relaciones y consultas en Neo4j.
- `Inventario/178991/agente_valuacion_178991.py`: implementacion del agente, reglas y escenarios de demostracion.
- `Inventario/178991/test_agente_valuacion_178991.py`: suite de 7 pruebas automatizadas (`unittest` / `pytest`).
- `Inventario/178991/evidencias/ejecucion_pruebas.txt`: salida registrada de la ejecucion del agente y de las pruebas.
- `.github/workflows/inventario_178991.yml`: flujo de integracion continua con contenedor Neo4j 5.26.

## Ejecucion Local

```bash
python Inventario/178991/agente_valuacion_178991.py
python -m unittest Inventario/178991/test_agente_valuacion_178991.py -v
```
