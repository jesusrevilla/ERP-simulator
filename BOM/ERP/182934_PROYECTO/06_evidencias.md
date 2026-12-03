# Entregable 6: Evidencias, Casos de Prueba y Prototipos

- **Matrícula:** 182934
- **Issue:** #237
- **Contenido:** Casos de prueba documentados (ciclos directos y multinivel), simulación de alerta del ERP con ruta del ciclo, ejemplos de diagnóstico del Agente Inteligente y código de validación DFS ejecutable.

---

## 1. Matriz de Casos de Prueba Documentados

| ID | Escenario | Estructura Previa en ERP | Relación Intentada | Regla Evaluada | Resultado Esperado | Resultado Obtenido | Estado |
| :-: | :--- | :--- | :--- | :---: | :--- | :--- | :---: |
| **CP-01** | Estructura válida multinivel (DAG) | `PC-PRO → MOBO-X1` | `MOBO-X1 → CAP-10UF` | RN-01..03 | Guardado permitido (`VALID_DAG`). | Guardado exitoso en 1.2 ms. | Aprobado |
| **CP-02** | Referencia circular directa (autorreferencia) | *(vacío)* | `ENS-A → ENS-A` | RN-01 | Bloqueo inmediato; ruta `ENS-A → ENS-A`. | Bloqueado con `ERR_BOM_SELF_REF`. | Aprobado |
| **CP-03** | Referencia circular directa (bidireccional) | `ENS-A → SUB-B` | `SUB-B → ENS-A` | RN-02 | Bloqueo inmediato; ruta `ENS-A → SUB-B → ENS-A`. | Bloqueado con `ERR_BOM_CIRCULAR_REF`. | Aprobado |
| **CP-04** | Referencia circular indirecta (3 niveles) | `PROD-A → SUB-B`, `SUB-B → SUB-C` | `SUB-C → PROD-A` | RN-03 | Bloqueo por DFS; ruta `PROD-A → SUB-B → SUB-C → PROD-A` + disparo de Agente IA. | Bloqueado + diagnóstico IA generado. | Aprobado |
| **CP-05** | Referencia circular profunda (5 niveles) | `N1→N2→N3→N4→N5` | `N5 → N2` | RN-03 | Bloqueo por DFS; ruta exacta del subciclo `N2 → N3 → N4 → N5 → N2`. | Bloqueado reportando solo el ciclo real. | Aprobado |
| **CP-06** | Modelado incorrecto de retrabajo | `PT-100 → SUB-20` | `SUB-20 → PT-100` | RN-03, RN-05 | Bloqueo por ciclo; Agente IA identifica retrabajo y propone `RW-ORDER`. | Bloqueado + sugerencia de retrabajo. | Aprobado |
| **CP-07** | Edición directa de BOM liberado sin ECO | `PC-PRO` (`LIBERADO`) | Editar cantidad en `PC-PRO` | RN-04, RN-07 | Escritura bloqueada; solicitud de creación de ECO. | Bloqueado con `ERR_BOM_ECO_REQUIRED`. | Aprobado |

---

## 2. Prototipo de Alerta del ERP (Bloqueo Preventivo con Ruta del Ciclo)

### 2.1 Respuesta Estructurada (Payload JSON — Caso CP-04)

```json
{
  "status": "BLOCKED",
  "error_code": "ERR_BOM_CIRCULAR_REF",
  "severity": "CRITICAL",
  "timestamp": "2026-11-29T16:20:00Z",
  "module": "BOM",
  "attempted_relation": {
    "parent_item": "SUB-C",
    "child_item": "PROD-A",
    "quantity": 1,
    "uom": "PZA",
    "requested_by": "ing_diseno_182934"
  },
  "cycle_type": "INDIRECT_MULTILEVEL",
  "cycle_depth": 3,
  "cycle_path": ["PROD-A", "SUB-B", "SUB-C", "PROD-A"],
  "cycle_display": "PROD-A → SUB-B → SUB-C → PROD-A",
  "transaction_state": "ROLLED_BACK",
  "erp_message": "Guardado bloqueado: agregar PROD-A como componente de SUB-C crea una referencia circular multinivel. El BOM no fue modificado."
}
```

### 2.2 Maqueta de Alerta en Interfaz ERP

```text
+-------------------------------------------------------------------------+
| [X] BLOQUEO PREVENTIVO DE INTEGRIDAD BOM (ERR_BOM_CIRCULAR_REF)         |
+-------------------------------------------------------------------------+
| No es posible guardar la relación: SUB-C  --->  PROD-A                  |
| Motivo: Referencia circular indirecta (multinivel) detectada.           |
|                                                                         |
| Ruta exacta del ciclo:                                                  |
|   PROD-A  --->  SUB-B  --->  SUB-C  --->  PROD-A                        |
|                                                                         |
| Estado de la operación: Transacción revertida (BOM activo protegido).   |
| [ Ver diagnóstico del Agente IA ]   [ Corregir componente ]   [ Cerrar ]|
+-------------------------------------------------------------------------+
```

---

## 3. Ejemplos de Diagnóstico y Sugerencias del Agente Inteligente

### Ejemplo A — Ciclo Multinivel por Error de Sustitución / Copia (Caso CP-04)

> **Agente Inteligente BOM — Diagnóstico `#AI-BOM-2026-004`**
>
> - **Ciclo detectado:** `PROD-A → SUB-B → SUB-C → PROD-A` (Nivel 3 → Nivel 0).
> - **¿Por qué ocurrió el bloqueo?** Intentaste incluir `PROD-A` (*Producto Terminado*) como insumo del subensamble `SUB-C`. Como `PROD-A` ya consume indirectamente a `SUB-C` a través de `SUB-B`, guardar esta relación provocaría un bucle infinito en la corrida del MRP y en el *cost roll-up*.
> - **Causa raíz probable:** Error de captura al duplicar la plantilla del BOM `SUB-C-v1.1` o selección equivocada de código por similitud nominal.
> - **Corrección sugerida:**
>   1. Reemplazar `PROD-A` por el componente de materia prima **`MP-A01`** (*Chasis Base Aluminio*), utilizado en la versión histórica `v1.1` de `SUB-C`.
>   2. Validar la nueva relación dentro de la ECO **`ECO-2026-089`**.
> - **Impacto proyectado (si aplicas `MP-A01`):** Variación de `+$12.40 MXN` en el costo estándar de `PROD-A`; sin afectación en tiempos de entrega (*lead time*). ¿Deseas generar y enviar el resumen de aprobación a Planeación y Finanzas?

### Ejemplo B — Ciclo Directo por Intento de Retrabajo (Caso CP-06)

> **Agente Inteligente BOM — Diagnóstico `#AI-BOM-2026-006`**
>
> - **Ciclo detectado:** `PT-100 → SUB-20 → PT-100`.
> - **¿Por qué ocurrió el bloqueo?** Se detectó que `PT-100` está clasificado como **Producto Terminado** y se intenta registrar como componente de su propio subensamble `SUB-20`.
> - **Causa raíz probable:** Intento de modelar un proceso de **retrabajo o desensamble/reciclaje** dentro de la Lista de Materiales estándar (viola regla `RN-05`).
> - **Corrección sugerida:** Mantener intacto el BOM estándar de `SUB-20` y abrir una **Orden de Retrabajo independiente (`RW-ORDER`)** tomando `PT-100` defectuoso como entrada para recuperar `SUB-20` sin alterar el MRP ni el cálculo de costos estándar.

---

## 4. Validación Funcional Ejecutable (Algoritmo DFS en Python)

Este script reproduce y verifica automáticamente los casos de prueba **CP-01 a CP-05**:

```python
from typing import Dict, List, Optional


def detectar_referencia_circular(
    bom_grafo: Dict[str, List[str]], padre: str, hijo: str
) -> Optional[List[str]]:
    """
    Valida si la arista (padre -> hijo) introduce un ciclo directo o multinivel.
    Retorna la ruta exacta del ciclo (ej. ['PROD-A', 'SUB-B', 'SUB-C', 'PROD-A'])
    o None si la estructura sigue siendo un DAG válido.
    """
    if padre == hijo:
        return [padre, hijo]

    grafo_simulado = {k: list(v) for k, v in bom_grafo.items()}
    grafo_simulado.setdefault(padre, []).append(hijo)

    visitados = set()
    en_ruta: List[str] = []
    en_ruta_set = set()

    def dfs(nodo: str) -> Optional[List[str]]:
        visitados.add(nodo)
        en_ruta.append(nodo)
        en_ruta_set.add(nodo)

        for vecino in grafo_simulado.get(nodo, []):
            if vecino in en_ruta_set:
                inicio = en_ruta.index(vecino)
                return en_ruta[inicio:] + [vecino]
            if vecino not in visitados:
                ciclo = dfs(vecino)
                if ciclo:
                    return ciclo

        en_ruta.pop()
        en_ruta_set.remove(nodo)
        return None

    for nodo in list(grafo_simulado.keys()):
        if nodo not in visitados:
            ciclo = dfs(nodo)
            if ciclo:
                return ciclo

    return None


if __name__ == "__main__":
    # CP-01: DAG válido
    assert detectar_referencia_circular({"PC-PRO": ["MOBO-X1"]}, "MOBO-X1", "CAP-10UF") is None

    # CP-02: Ciclo directo (autorreferencia)
    assert detectar_referencia_circular({}, "ENS-A", "ENS-A") == ["ENS-A", "ENS-A"]

    # CP-03: Ciclo directo (bidireccional)
    assert detectar_referencia_circular({"ENS-A": ["SUB-B"]}, "SUB-B", "ENS-A") == [
        "ENS-A", "SUB-B", "ENS-A"
    ]

    # CP-04: Ciclo multinivel (3 niveles)
    grafo_cp04 = {"PROD-A": ["SUB-B"], "SUB-B": ["SUB-C"], "SUB-C": []}
    ciclo_cp04 = detectar_referencia_circular(grafo_cp04, "SUB-C", "PROD-A")
    assert ciclo_cp04 == ["PROD-A", "SUB-B", "SUB-C", "PROD-A"]

    # CP-05: Ciclo profundo (5 niveles, subciclo N2..N5..N2)
    grafo_cp05 = {"N1": ["N2"], "N2": ["N3"], "N3": ["N4"], "N4": ["N5"], "N5": []}
    ciclo_cp05 = detectar_referencia_circular(grafo_cp05, "N5", "N2")
    assert ciclo_cp05 == ["N2", "N3", "N4", "N5", "N2"]

    print("Todas las pruebas CP-01..CP-05 aprobadas correctamente.")
    print("Ejemplo de ruta bloqueada (CP-04):", " -> ".join(ciclo_cp04))
```
