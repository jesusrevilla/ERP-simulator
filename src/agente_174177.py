"""Motor del Agente 3 "Warehouse Transfer Planner" - matricula 174177.

El agente se define en item/Warehouse-Transfer-Planner-174177.json (formato ISA-95 OperationsEvent,
como item/item_master_agents_177622.json). Este modulo lo ejecuta: lee la
configuracion del JSON, toma almacenes y stock del repo
(warehouses/prueba_funcional_mrp_almacenes.md y sql/seeds.sql) y decide con A* y UCS.

    python src/agente_174177.py              # ejecuta la solicitud del JSON
    python src/agente_174177.py --demo       # 5 casos con datos de ejemplo
    python src/agente_174177.py --neo4j      # demo + carga/guarda en Neo4j
"""
from __future__ import annotations

import argparse
import heapq
import itertools
import json
import os
import re
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ---- Planificador (A* / UCS) ----
import heapq
import itertools
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

ALGORITMOS = ("astar", "ucs")

# Estados posibles de un Plan
PLAN_OPTIMO = "PLAN_OPTIMO"
SIN_TRANSFERENCIA = "SIN_TRANSFERENCIA"
INFACTIBLE = "INFACTIBLE"
RECHAZADO = "RECHAZADO"


@dataclass(frozen=True)
class Ruta:
    """Una fila de Warehouse_Route."""

    origen: str
    destino: str
    tiempo_traslado: float
    costo_traslado: float


@dataclass
class Escenario:
    """Foto del ERP para un ItemCode: stock por almacen, rutas y SafetyStock."""

    item_code: str
    stock: Dict[str, int]
    safety_stock: int
    activos: Dict[str, bool]
    rutas: List[Ruta]
    safety_por_almacen: Dict[str, int] = field(default_factory=dict)

    def safety(self, almacen: str) -> int:
        return self.safety_por_almacen.get(almacen, self.safety_stock)

    def esta_activo(self, almacen: str) -> bool:
        return bool(self.activos.get(almacen, False))

    def ruta(self, origen: str, destino: str) -> Optional[Ruta]:
        """Ruta directa mas barata entre dos almacenes (None si no existe)."""
        candidatas = [
            r for r in self.rutas if r.origen == origen and r.destino == destino
        ]
        if not candidatas:
            return None
        return min(candidatas, key=lambda r: (r.costo_traslado, r.tiempo_traslado))


@dataclass(frozen=True)
class Solicitud:
    """Salida que el ERP no puede cubrir con el stock local."""

    item_code: str
    almacen_solicitante: str
    cantidad: int


@dataclass(frozen=True)
class Paso:
    origen: str
    destino: str
    cantidad: int
    costo: float
    tiempo: float


@dataclass
class Plan:
    estado: str
    algoritmo: str
    pasos: List[Paso] = field(default_factory=list)
    costo_total: float = 0.0
    tiempo_total: float = 0.0
    objetivo: float = 0.0  # valor de g que optimizo la busqueda
    nodos_expandidos: int = 0
    nodos_generados: int = 0
    requerido: int = 0  # piezas que debe tener el solicitante para la meta
    motivo: str = ""
    stock_final: Dict[str, int] = field(default_factory=dict)

    @property
    def movimientos(self) -> int:
        return len(self.pasos)


def _validar_entrada(escenario: Escenario, solicitud: Solicitud) -> None:
    if solicitud.item_code != escenario.item_code:
        raise ValueError(
            f"La solicitud es del item {solicitud.item_code!r} pero el escenario "
            f"es del item {escenario.item_code!r}."
        )
    if solicitud.cantidad <= 0:
        raise ValueError("La cantidad solicitada debe ser mayor a cero.")
    if solicitud.almacen_solicitante not in escenario.stock:
        raise ValueError(
            f"Almacen solicitante desconocido: {solicitud.almacen_solicitante!r}."
        )


def planificar(
    escenario: Escenario,
    solicitud: Solicitud,
    algoritmo: str = "astar",
    peso_tiempo: float = 0.0,
    respetar_safety_destino: bool = True,
    max_nodos: int = 200_000,
) -> Plan:
    """Busca el plan de transferencias de menor costo para la solicitud."""
    if algoritmo not in ALGORITMOS:
        raise ValueError(f"Algoritmo invalido {algoritmo!r}; use {ALGORITMOS}.")
    _validar_entrada(escenario, solicitud)

    dest = solicitud.almacen_solicitante
    safety_dest = escenario.safety(dest) if respetar_safety_destino else 0
    requerido = solicitud.cantidad + safety_dest

    def plan_sin_busqueda(estado: str, motivo: str) -> Plan:
        return Plan(
            estado=estado,
            algoritmo=algoritmo,
            requerido=requerido,
            motivo=motivo,
            stock_final=dict(escenario.stock),
        )

    # Compuerta "Validar Almacen Destino Activo"
    if not escenario.esta_activo(dest):
        return plan_sin_busqueda(
            RECHAZADO,
            f"El almacen solicitante {dest} esta inactivo "
            "(compuerta 'Validar Almacen Destino Activo').",
        )

    if escenario.stock[dest] >= requerido:
        return plan_sin_busqueda(
            SIN_TRANSFERENCIA,
            f"{dest} ya cubre la salida ({escenario.stock[dest]} >= {requerido}).",
        )

    # Solo participan almacenes activos.
    nombres = [w for w in sorted(escenario.stock) if escenario.esta_activo(w)]
    idx = {w: i for i, w in enumerate(nombres)}
    d = idx[dest]
    safety = [escenario.safety(w) for w in nombres]

    def costo_paso(r: Ruta) -> float:
        return r.costo_traslado + peso_tiempo * r.tiempo_traslado

    # Aristas: una por cada par (origen, destino) con la ruta mas barata.
    mejores: Dict[Tuple[int, int], Ruta] = {}
    for r in escenario.rutas:
        if r.origen not in idx or r.destino not in idx or r.origen == r.destino:
            continue
        if idx[r.origen] == d:  # el solicitante no es donante
            continue
        clave = (idx[r.origen], idx[r.destino])
        if clave not in mejores or costo_paso(r) < costo_paso(mejores[clave]):
            mejores[clave] = r

    # Poda: solo almacenes desde los que se puede llegar al solicitante.
    entrantes: Dict[int, List[int]] = {}
    for (a, b) in mejores:
        entrantes.setdefault(b, []).append(a)
    alcanzan = {d}
    cola = deque([d])
    while cola:
        actual = cola.popleft()
        for a in entrantes.get(actual, []):
            if a not in alcanzan:
                alcanzan.add(a)
                cola.append(a)

    aristas: Dict[int, List[Tuple[int, Ruta, float]]] = {}
    for (a, b), r in mejores.items():
        if a in alcanzan and b in alcanzan:
            aristas.setdefault(a, []).append((b, r, costo_paso(r)))

    inicio = tuple(escenario.stock[w] for w in nombres)
    faltante0 = requerido - inicio[d]
    donable_total = sum(
        max(0, inicio[a] - safety[a]) for a in alcanzan if a != d
    )
    if donable_total < faltante0:
        motivo = (
            f"Faltan {faltante0} piezas en {dest} y el excedente sobre SafetyStock "
            f"de los almacenes activos con ruta hacia {dest} es {donable_total}."
        )
        return plan_sin_busqueda(INFACTIBLE, motivo)

    costos_entrada = [c for lista in aristas.values() for (b, _, c) in lista if b == d]
    min_entrada = min(costos_entrada)

    def h(estado: Tuple[int, ...]) -> float:
        if algoritmo == "ucs":
            return 0.0
        return min_entrada if estado[d] < requerido else 0.0

    contador = itertools.count()
    abiertos: List[Tuple[float, int, int, Tuple[int, ...]]] = [
        (h(inicio), 0, next(contador), inicio)
    ]
    g: Dict[Tuple[int, ...], float] = {inicio: 0.0}
    mov: Dict[Tuple[int, ...], int] = {inicio: 0}
    padre: Dict[Tuple[int, ...], Tuple[Tuple[int, ...], Paso]] = {}
    cerrados = set()
    expandidos = 0
    generados = 1

    while abiertos:
        _, _, _, estado = heapq.heappop(abiertos)
        if estado in cerrados:
            continue
        cerrados.add(estado)

        if estado[d] >= requerido:
            pasos: List[Paso] = []
            actual = estado
            while actual in padre:
                anterior, paso = padre[actual]
                pasos.append(paso)
                actual = anterior
            pasos.reverse()
            stock_final = dict(escenario.stock)
            for w, cant in zip(nombres, estado):
                stock_final[w] = cant
            return Plan(
                estado=PLAN_OPTIMO,
                algoritmo=algoritmo,
                pasos=pasos,
                costo_total=round(sum(p.costo for p in pasos), 9),
                tiempo_total=round(sum(p.tiempo for p in pasos), 9),
                objetivo=g[estado],
                nodos_expandidos=expandidos,
                nodos_generados=generados,
                requerido=requerido,
                stock_final=stock_final,
            )

        expandidos += 1
        if expandidos > max_nodos:
            return Plan(
                estado=INFACTIBLE,
                algoritmo=algoritmo,
                nodos_expandidos=expandidos,
                nodos_generados=generados,
                requerido=requerido,
                motivo=f"Se alcanzo el limite de {max_nodos} nodos expandidos.",
                stock_final=dict(escenario.stock),
            )

        falta = requerido - estado[d]
        for a, lista in aristas.items():
            donable = estado[a] - safety[a]
            if donable <= 0:
                continue
            for b, ruta, costo in lista:
                if b == d:
                    cantidades = {min(donable, falta)}
                else:
                    # Hacia un almacen intermedio: todo el excedente (para
                    # consolidar) o solo lo que falta.
                    cantidades = {donable, min(donable, falta)}
                for q in cantidades:
                    if q <= 0:
                        continue
                    nuevo = list(estado)
                    nuevo[a] -= q
                    nuevo[b] += q
                    nuevo_t = tuple(nuevo)
                    if nuevo_t in cerrados:
                        continue
                    ng = round(g[estado] + costo, 9)
                    nm = mov[estado] + 1
                    if nuevo_t in g and (ng, nm) >= (g[nuevo_t], mov[nuevo_t]):
                        continue
                    g[nuevo_t] = ng
                    mov[nuevo_t] = nm
                    padre[nuevo_t] = (
                        estado,
                        Paso(
                            origen=nombres[a],
                            destino=nombres[b],
                            cantidad=q,
                            costo=ruta.costo_traslado,
                            tiempo=ruta.tiempo_traslado,
                        ),
                    )
                    heapq.heappush(
                        abiertos, (ng + h(nuevo_t), nm, next(contador), nuevo_t)
                    )
                    generados += 1

    return Plan(
        estado=INFACTIBLE,
        algoritmo=algoritmo,
        nodos_expandidos=expandidos,
        nodos_generados=generados,
        requerido=requerido,
        motivo="No existe una secuencia de transferencias que cubra la salida.",
        stock_final=dict(escenario.stock),
    )


def comparar_algoritmos(
    escenario: Escenario,
    solicitud: Solicitud,
    peso_tiempo: float = 0.0,
    respetar_safety_destino: bool = True,
) -> Dict[str, Plan]:
    """Ejecuta A* y UCS sobre el mismo problema y devuelve ambos planes."""
    return {
        alg: planificar(
            escenario,
            solicitud,
            algoritmo=alg,
            peso_tiempo=peso_tiempo,
            respetar_safety_destino=respetar_safety_destino,
        )
        for alg in ALGORITMOS
    }


# ---- Validador ----
@dataclass
class ResultadoValidacion:
    valido: bool
    errores: List[str] = field(default_factory=list)


def validar_plan(
    escenario: Escenario,
    solicitud: Solicitud,
    plan: Plan,
    respetar_safety_destino: bool = True,
) -> ResultadoValidacion:
    errores: List[str] = []
    dest = solicitud.almacen_solicitante

    if plan.estado not in (PLAN_OPTIMO, SIN_TRANSFERENCIA):
        return ResultadoValidacion(
            False, [f"El plan no es ejecutable (estado {plan.estado})."]
        )
    if solicitud.item_code != escenario.item_code:
        errores.append("El item de la solicitud no coincide con el escenario.")
    if not escenario.esta_activo(dest):
        errores.append(f"El almacen solicitante {dest} esta inactivo.")

    saldos = dict(escenario.stock)
    for n, paso in enumerate(plan.pasos, start=1):
        etiqueta = f"Paso {n} ({paso.origen} -> {paso.destino}, {paso.cantidad})"

        if paso.origen not in saldos or paso.destino not in saldos:
            errores.append(f"{etiqueta}: almacen desconocido.")
            continue
        if paso.origen == paso.destino:
            errores.append(f"{etiqueta}: origen y destino son el mismo almacen.")
        if not isinstance(paso.cantidad, int) or paso.cantidad <= 0:
            errores.append(f"{etiqueta}: la cantidad debe ser un entero positivo.")
            continue
        if not escenario.esta_activo(paso.origen):
            errores.append(f"{etiqueta}: el almacen origen esta inactivo.")
        if not escenario.esta_activo(paso.destino):
            errores.append(f"{etiqueta}: el almacen destino esta inactivo.")

        ruta = escenario.ruta(paso.origen, paso.destino)
        if ruta is None:
            errores.append(f"{etiqueta}: no existe ruta en Warehouse_Route.")
        elif ruta.costo_traslado > paso.costo + 1e-9:
            errores.append(
                f"{etiqueta}: el costo declarado ({paso.costo}) es menor que el de "
                f"la ruta ({ruta.costo_traslado})."
            )

        saldos[paso.origen] -= paso.cantidad
        saldos[paso.destino] += paso.cantidad
        if saldos[paso.origen] < 0:
            errores.append(f"{etiqueta}: deja saldo negativo en {paso.origen}.")
        elif saldos[paso.origen] < escenario.safety(paso.origen):
            errores.append(
                f"{etiqueta}: {paso.origen} queda en {saldos[paso.origen]}, "
                f"debajo de su SafetyStock ({escenario.safety(paso.origen)})."
            )

    minimo = solicitud.cantidad + (
        escenario.safety(dest) if respetar_safety_destino else 0
    )
    if saldos.get(dest, 0) < minimo:
        errores.append(
            f"{dest} termina con {saldos.get(dest, 0)} piezas y necesita al menos "
            f"{minimo} para cubrir la salida."
        )

    return ResultadoValidacion(valido=not errores, errores=errores)


# ---- Agente ----
APROBAR_PLAN = "APROBAR_PLAN"
ESCALAR_INCIDENCIA = "ESCALAR_INCIDENCIA"
RECHAZAR = "RECHAZAR"


@dataclass
class Decision:
    accion: str
    plan: Plan
    plan_ucs: Plan
    validacion: Optional[ResultadoValidacion] = None
    alertas: List[str] = field(default_factory=list)
    recomendacion: str = ""


def describir_plan(plan: Plan) -> str:
    if not plan.pasos:
        return "(sin transferencias)"
    lineas = [
        f"  {n}. Mover {p.cantidad} pzas de {p.origen} a {p.destino} "
        f"(costo {p.costo:g}, tiempo {p.tiempo:g})"
        for n, p in enumerate(plan.pasos, start=1)
    ]
    lineas.append(
        f"  Total: {plan.movimientos} movimiento(s), costo {plan.costo_total:g}, "
        f"tiempo {plan.tiempo_total:g}"
    )
    return "\n".join(lineas)


def resolver(
    escenario: Escenario,
    solicitud: Solicitud,
    peso_tiempo: float = 0.0,
    respetar_safety_destino: bool = True,
) -> Decision:
    """Decide que hacer con una salida que el almacen solicitante no cubre."""
    kwargs = dict(
        peso_tiempo=peso_tiempo, respetar_safety_destino=respetar_safety_destino
    )
    plan_a = planificar(escenario, solicitud, algoritmo="astar", **kwargs)
    plan_u = planificar(escenario, solicitud, algoritmo="ucs", **kwargs)

    if plan_a.estado == RECHAZADO:
        return Decision(
            accion=RECHAZAR,
            plan=plan_a,
            plan_ucs=plan_u,
            alertas=[plan_a.motivo],
            recomendacion="Activar el almacen solicitante o elegir otro destino.",
        )

    if plan_a.estado == SIN_TRANSFERENCIA:
        return Decision(
            accion=SIN_TRANSFERENCIA,
            plan=plan_a,
            plan_ucs=plan_u,
            recomendacion="Procesar la salida sin transferencias.",
        )

    if plan_a.estado == INFACTIBLE:
        alertas = [plan_a.motivo]
        recomendacion = (
            "Escalar a compras / jefe de almacen: no hay excedente suficiente "
            "sin violar el SafetyStock."
        )
        if respetar_safety_destino:
            relajado = planificar(
                escenario, solicitud, algoritmo="astar", peso_tiempo=peso_tiempo,
                respetar_safety_destino=False,
            )
            if relajado.estado in (PLAN_OPTIMO, SIN_TRANSFERENCIA):
                alertas.append(
                    "La salida si se cubriria dejando el almacen solicitante por "
                    "debajo de su SafetyStock; requiere aprobacion manual."
                )
                recomendacion = (
                    "Aprobar manualmente el plan que compromete el SafetyStock "
                    "del solicitante o reabastecer.\n" + describir_plan(relajado)
                )
        return Decision(
            accion=ESCALAR_INCIDENCIA,
            plan=plan_a,
            plan_ucs=plan_u,
            alertas=alertas,
            recomendacion=recomendacion,
        )

    # PLAN_OPTIMO: se valida de forma independiente antes de aprobar.
    validacion = validar_plan(
        escenario, solicitud, plan_a, respetar_safety_destino=respetar_safety_destino
    )
    alertas: List[str] = []
    if not validacion.valido:
        alertas.extend(validacion.errores)
    if abs(plan_a.objetivo - plan_u.objetivo) > 1e-6:
        alertas.append(
            f"A* ({plan_a.objetivo:g}) y UCS ({plan_u.objetivo:g}) no coinciden en "
            "el costo optimo; revisar la heuristica."
        )
    if any(p.destino != solicitud.almacen_solicitante for p in plan_a.pasos):
        alertas.append(
            "El plan pasa por almacenes intermedios (transferencia en varios saltos)."
        )

    if validacion.valido and abs(plan_a.objetivo - plan_u.objetivo) <= 1e-6:
        return Decision(
            accion=APROBAR_PLAN,
            plan=plan_a,
            plan_ucs=plan_u,
            validacion=validacion,
            alertas=alertas,
            recomendacion="Ejecutar las transferencias y despues la salida.",
        )
    return Decision(
        accion=ESCALAR_INCIDENCIA,
        plan=plan_a,
        plan_ucs=plan_u,
        validacion=validacion,
        alertas=alertas,
        recomendacion="El plan no paso la validacion; revisar antes de ejecutar.",
    )


# ---- Neo4j ----
def conectar():
    """Crea el driver de Neo4j a partir de variables de entorno."""
    from neo4j import GraphDatabase  # import tardio: el nucleo no lo necesita

    uri = os.getenv("NEO4J_URI")
    if not uri:
        host = os.getenv("NEO4J_HOST", "localhost")
        port = os.getenv("NEO4J_PORT", "7687")
        uri = f"bolt://{host}:{port}"
    usuario = os.getenv("NEO4J_USER", "neo4j")
    clave = os.getenv("NEO4J_PASSWORD", "password")
    return GraphDatabase.driver(uri, auth=(usuario, clave))


def esperar_neo4j(driver, intentos: int = 30, pausa: float = 2.0) -> None:
    for n in range(1, intentos + 1):
        try:
            driver.verify_connectivity()
            return
        except Exception:
            print(f"Esperando a Neo4j ({n}/{intentos})...")
            time.sleep(pausa)
    raise RuntimeError("Neo4j no respondio a tiempo.")


def crear_restricciones(driver) -> None:
    consultas = [
        "CREATE CONSTRAINT item_code IF NOT EXISTS "
        "FOR (i:Item) REQUIRE i.itemCode IS UNIQUE",
        "CREATE CONSTRAINT warehouse_code IF NOT EXISTS "
        "FOR (w:Warehouse) REQUIRE w.warehouseCode IS UNIQUE",
        "CREATE CONSTRAINT transfer_plan_id IF NOT EXISTS "
        "FOR (p:TransferPlan) REQUIRE p.planId IS UNIQUE",
    ]
    with driver.session() as sesion:
        for c in consultas:
            sesion.run(c)


def cargar_escenario(driver, escenario: Escenario) -> None:
    """Carga (MERGE) el item, los almacenes, el stock y las rutas."""
    almacenes = [
        {"code": w, "activo": escenario.esta_activo(w), "qty": qty}
        for w, qty in escenario.stock.items()
    ]
    rutas = [
        {
            "origen": r.origen,
            "destino": r.destino,
            "tiempo": r.tiempo_traslado,
            "costo": r.costo_traslado,
        }
        for r in escenario.rutas
    ]
    with driver.session() as sesion:
        sesion.run(
            "MERGE (i:Item {itemCode: $code}) SET i.safetyStock = $safety",
            code=escenario.item_code,
            safety=escenario.safety_stock,
        )
        sesion.run(
            """
            UNWIND $almacenes AS a
            MERGE (w:Warehouse {warehouseCode: a.code})
            SET w.isActive = a.activo
            WITH w, a
            MATCH (i:Item {itemCode: $code})
            MERGE (w)-[h:HOLDS_STOCK]->(i)
            SET h.quantityAvailable = a.qty
            """,
            almacenes=almacenes,
            code=escenario.item_code,
        )
        sesion.run(
            """
            UNWIND $rutas AS r
            MATCH (o:Warehouse {warehouseCode: r.origen})
            MATCH (d:Warehouse {warehouseCode: r.destino})
            MERGE (o)-[x:ROUTE]->(d)
            SET x.tiempoTraslado = r.tiempo, x.costoTraslado = r.costo
            """,
            rutas=rutas,
        )


def leer_escenario(driver, item_code: str) -> Escenario:
    """Reconstruye el Escenario del item leyendo el grafo."""
    with driver.session() as sesion:
        fila = sesion.run(
            "MATCH (i:Item {itemCode: $code}) RETURN i.safetyStock AS safety",
            code=item_code,
        ).single()
        if fila is None:
            raise ValueError(f"El item {item_code!r} no existe en el grafo.")
        safety = int(fila["safety"] or 0)

        stock: Dict[str, int] = {}
        activos: Dict[str, bool] = {}
        for r in sesion.run(
            """
            MATCH (w:Warehouse)
            OPTIONAL MATCH (w)-[h:HOLDS_STOCK]->(:Item {itemCode: $code})
            RETURN w.warehouseCode AS code, w.isActive AS activo,
                   coalesce(h.quantityAvailable, 0) AS qty
            """,
            code=item_code,
        ):
            stock[r["code"]] = int(r["qty"])
            activos[r["code"]] = bool(r["activo"])

        rutas: List[Ruta] = [
            Ruta(
                origen=r["origen"],
                destino=r["destino"],
                tiempo_traslado=float(r["tiempo"]),
                costo_traslado=float(r["costo"]),
            )
            for r in sesion.run(
                """
                MATCH (o:Warehouse)-[x:ROUTE]->(d:Warehouse)
                RETURN o.warehouseCode AS origen, d.warehouseCode AS destino,
                       x.tiempoTraslado AS tiempo, x.costoTraslado AS costo
                """
            )
        ]
    return Escenario(
        item_code=item_code,
        stock=stock,
        safety_stock=safety,
        activos=activos,
        rutas=rutas,
    )


def guardar_plan(driver, solicitud: Solicitud, plan: Plan) -> str:
    """Guarda el plan como nodos TransferPlan / TransferStep y devuelve su id."""
    plan_id = f"PLAN-{solicitud.item_code}-{uuid.uuid4().hex[:8]}"
    pasos = [
        {
            "orden": n,
            "origen": p.origen,
            "destino": p.destino,
            "cantidad": p.cantidad,
            "costo": p.costo,
            "tiempo": p.tiempo,
        }
        for n, p in enumerate(plan.pasos, start=1)
    ]
    with driver.session() as sesion:
        sesion.run(
            """
            MERGE (p:TransferPlan {planId: $plan_id})
            SET p.itemCode = $item, p.almacenSolicitante = $solicitante,
                p.cantidadSolicitada = $cantidad, p.algoritmo = $algoritmo,
                p.estado = $estado, p.costoTotal = $costo,
                p.tiempoTotal = $tiempo, p.movimientos = $movs
            """,
            plan_id=plan_id,
            item=solicitud.item_code,
            solicitante=solicitud.almacen_solicitante,
            cantidad=solicitud.cantidad,
            algoritmo=plan.algoritmo,
            estado=plan.estado,
            costo=plan.costo_total,
            tiempo=plan.tiempo_total,
            movs=plan.movimientos,
        )
        sesion.run(
            """
            UNWIND $pasos AS s
            MATCH (p:TransferPlan {planId: $plan_id})
            MATCH (o:Warehouse {warehouseCode: s.origen})
            MATCH (d:Warehouse {warehouseCode: s.destino})
            CREATE (t:TransferStep {orden: s.orden, cantidad: s.cantidad,
                                    costo: s.costo, tiempo: s.tiempo})
            CREATE (p)-[:INCLUDES]->(t)
            CREATE (t)-[:FROM]->(o)
            CREATE (t)-[:TO]->(d)
            """,
            pasos=pasos,
            plan_id=plan_id,
        )
    return plan_id


def leer_plan_guardado(driver, plan_id: str) -> List[dict]:
    """Devuelve los pasos guardados de un plan, en orden."""
    with driver.session() as sesion:
        return [
            r.data()
            for r in sesion.run(
                """
                MATCH (:TransferPlan {planId: $plan_id})-[:INCLUDES]->(t:TransferStep)
                MATCH (t)-[:FROM]->(o:Warehouse), (t)-[:TO]->(d:Warehouse)
                RETURN t.orden AS orden, o.warehouseCode AS origen,
                       d.warehouseCode AS destino, t.cantidad AS cantidad,
                       t.costo AS costo, t.tiempo AS tiempo
                ORDER BY t.orden
                """,
                plan_id=plan_id,
            )
        ]


# ---- Datos de ejemplo ----
ITEM_DEMO = "SSD001"


def rutas_demo():
    return [
        Ruta("ALM-CENTRAL", "ALM-PROD", tiempo_traslado=90, costo_traslado=80),
        Ruta("ALM-CENTRAL", "ALM-NORTE", tiempo_traslado=20, costo_traslado=15),
        Ruta("ALM-NORTE", "ALM-PROD", tiempo_traslado=25, costo_traslado=20),
        Ruta("ALM-SUR", "ALM-PROD", tiempo_traslado=35, costo_traslado=30),
        Ruta("ALM-SUR", "ALM-NORTE", tiempo_traslado=15, costo_traslado=12),
        Ruta("ALM-OESTE", "ALM-PROD", tiempo_traslado=10, costo_traslado=5),
        Ruta("ALM-PROD", "ALM-CENTRAL", tiempo_traslado=90, costo_traslado=40),
    ]


def escenario_demo() -> Escenario:
    return Escenario(
        item_code=ITEM_DEMO,
        stock={
            "ALM-CENTRAL": 120,
            "ALM-NORTE": 55,
            "ALM-SUR": 40,
            "ALM-OESTE": 200,
            "ALM-PROD": 15,
        },
        safety_stock=20,
        activos={
            "ALM-CENTRAL": True,
            "ALM-NORTE": True,
            "ALM-SUR": True,
            "ALM-OESTE": False,
            "ALM-PROD": True,
        },
        rutas=rutas_demo(),
    )


def solicitud_demo() -> Solicitud:
    """Salida de 60 pzas en ALM-PROD, que solo tiene 15."""
    return Solicitud(
        item_code=ITEM_DEMO, almacen_solicitante="ALM-PROD", cantidad=60
    )


# ---- Datos reales del repo (sin simulacion) ----
# Lee, relativo a la carpeta del repo:
#   warehouses/prueba_funcional_mrp_almacenes.md  tabla de stock por almacen
#                                                 (WH-PROD, WH-CENT, WH-QUAR) y
#                                                 cuales estan habilitados
#                                                 (include_in_mrp)
#   sql/seeds.sql                                 codigos de articulo (materials)
# Lo que el repo NO trae y se recibe del JSON del agente: SafetyStock y las rutas
# (CostoTraslado/TiempoTraslado) de la tabla propuesta Warehouse_Route.

RAIZ_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVO_STOCK = os.path.join("warehouses", "prueba_funcional_mrp_almacenes.md")
ARCHIVO_SEEDS = os.path.join("sql", "seeds.sql")


def _norm(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", texto.lower())


def _leer_seeds(ruta: str):
    """Devuelve {ItemCode: nombre} de la tabla materials de seeds.sql."""
    with open(ruta, encoding="utf-8") as f:
        sql = f.read()
    bloque = re.search(r"INSERT INTO materials.*?VALUES(.*?);", sql, re.S | re.I)
    return dict(re.findall(r"\('([^']+)'\s*,\s*'([^']+)'\)", bloque.group(1)))


def _leer_stock_md(ruta: str, nombres: Dict[str, str]):
    """Lee la tabla de stock por almacen y los flags include_in_mrp del .md.

    Devuelve ({ItemCode: {almacen: cantidad}}, {almacen: habilitado}).
    """
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    activos = {
        wh: flag == "True"
        for wh, flag in re.findall(
            r"`(WH-[A-Z]+)`[^\n]*?include_in_mrp\s*=\s*(True|False)", texto
        )
    }
    filas = [l for l in texto.splitlines() if l.strip().startswith("|")]
    encabezado = next(l for l in filas if "Componente" in l)
    almacenes = re.findall(r"`(WH-[A-Z]+)`", encabezado)
    stock: Dict[str, Dict[str, int]] = {}
    for fila in filas:
        celdas = [c.strip() for c in fila.strip().strip("|").split("|")]
        nombre = celdas[0].replace("*", "").strip()
        for code, nombre_item in nombres.items():
            if _norm(nombre_item) == _norm(nombre):
                valores = [int(re.sub(r"[^0-9]", "", c)) for c in celdas[1 : 1 + len(almacenes)]]
                stock[code] = dict(zip(almacenes, valores))
    return stock, activos


def escenario_desde_repo(
    item_code: str,
    raiz: str = RAIZ_REPO,
    safety_stock: int = 2,
    rutas: Optional[List[Ruta]] = None,
    costo_ruta: float = 10.0,
    tiempo_ruta: float = 15.0,
    archivo_stock: str = ARCHIVO_STOCK,
    archivo_seeds: str = ARCHIVO_SEEDS,
) -> Escenario:
    """Arma el Escenario de un articulo con los datos del repo.

    Stock por almacen y almacenes habilitados salen de la tabla de la prueba
    funcional PF-WH-01; los almacenes con include_in_mrp = False (cuarentena)
    quedan inactivos: no ceden ni reciben. Si no se pasan `rutas`, se usa una
    ruta entre cada par de almacenes activos con costo_ruta y tiempo_ruta.
    """
    nombres = _leer_seeds(os.path.join(raiz, archivo_seeds))
    if item_code not in nombres:
        raise ValueError(f"Item {item_code!r} no esta en sql/seeds.sql: {sorted(nombres)}")
    por_item, habilitados = _leer_stock_md(os.path.join(raiz, archivo_stock), nombres)
    if item_code not in por_item:
        raise ValueError(f"No hay stock de {item_code!r} en {archivo_stock}.")
    stock = por_item[item_code]
    activos = {w: habilitados.get(w, True) for w in stock}
    if rutas is None:
        vivos = [w for w in stock if activos[w]]
        rutas = [Ruta(o, d, tiempo_ruta, costo_ruta) for o in vivos for d in vivos if o != d]
    return Escenario(
        item_code=item_code,
        stock=stock,
        safety_stock=safety_stock,
        activos=activos,
        rutas=rutas,
    )


def _mostrar(titulo, escenario, solicitud, **kw):
    print("=" * 72); print(titulo); print("=" * 72)
    print(f"Salida solicitada: {solicitud.cantidad} pzas de {solicitud.item_code} "
          f"en {solicitud.almacen_solicitante} "
          f"(stock local: {escenario.stock[solicitud.almacen_solicitante]})")
    d = resolver(escenario, solicitud, **kw)
    print(f"Decision: {d.accion}\nPlan {d.plan.estado} (A*):\n{describir_plan(d.plan)}")
    print(f"Nodos expandidos -> A*: {d.plan.nodos_expandidos} | UCS: {d.plan_ucs.nodos_expandidos}")
    print(f"Costo optimo -> A*: {d.plan.objetivo:g} | UCS: {d.plan_ucs.objetivo:g}")
    if d.validacion is not None:
        print(f"Validador: {'OK' if d.validacion.valido else 'ERRORES'}")
    for a in d.alertas: print(f"ALERTA: {a}")
    if d.recomendacion: print(f"Recomendacion: {d.recomendacion}")
    print()
    return d


def demo(usar_neo4j: bool = False) -> None:
    base = escenario_demo()
    _mostrar("Caso 1: transferencia optima (multi-salto)", base, solicitud_demo())
    _mostrar("Caso 2: el solicitante ya cubre la salida", base,
             Solicitud(base.item_code, "ALM-CENTRAL", 50))
    _mostrar("Caso 3: excedente insuficiente (escalamiento)", base,
             Solicitud(base.item_code, "ALM-PROD", 500))
    inactivo = escenario_demo(); inactivo.activos["ALM-PROD"] = False
    _mostrar("Caso 4: almacen solicitante inactivo", inactivo, solicitud_demo())
    _mostrar("Caso 5: solo viable relajando el SafetyStock del solicitante", base,
             Solicitud(base.item_code, "ALM-PROD", 155))
    if usar_neo4j:
        driver = conectar()
        try:
            esperar_neo4j(driver); crear_restricciones(driver)
            cargar_escenario(driver, escenario_demo())
            esc = leer_escenario(driver, solicitud_demo().item_code)
            d = _mostrar("Neo4j: plan calculado sobre el grafo", esc, solicitud_demo())
            pid = guardar_plan(driver, solicitud_demo(), d.plan)
            print(f"Plan guardado en Neo4j: {pid}")
            for f in leer_plan_guardado(driver, pid):
                print(f"  {f['orden']}. {f['origen']} -> {f['destino']} "
                      f"({f['cantidad']} pzas, costo {f['costo']:g})")
        finally:
            driver.close()


ARCHIVO_AGENTE = os.path.join("item", "Warehouse-Transfer-Planner-174177.json")


def cargar_agente(ruta: Optional[str] = None) -> dict:
    """Lee la definicion del agente (bloque AgentConfig del JSON)."""
    ruta = ruta or os.path.join(RAIZ_REPO, ARCHIVO_AGENTE)
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)["AgentConfig"]


def ejecutar_agente(ruta: Optional[str] = None, solicitud: Optional[Solicitud] = None):
    """Ejecuta el agente definido en el JSON. Devuelve (Decision, Escenario, Solicitud)."""
    cfg = cargar_agente(ruta)
    par, datos, sol = cfg["Parametros"], cfg["Datos"], cfg["Solicitud"]
    if solicitud is None:
        solicitud = Solicitud(sol["ItemCode"], sol["AlmacenSolicitante"], sol["Cantidad"])
    rutas = [
        Ruta(r["AlmacenOrigen"], r["AlmacenDestino"], r["TiempoTraslado"], r["CostoTraslado"])
        for r in par["Rutas"]
    ]
    escenario = escenario_desde_repo(
        solicitud.item_code,
        safety_stock=par["SafetyStock"],
        rutas=rutas,
        archivo_stock=datos["Stock"],
        archivo_seeds=datos["Seeds"],
    )
    decision = resolver(
        escenario,
        solicitud,
        peso_tiempo=par["PesoTiempo"],
        respetar_safety_destino=par["RespetarSafetyDestino"],
    )
    return decision, escenario, solicitud


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--demo", action="store_true", help="5 casos de ejemplo")
    ap.add_argument("--neo4j", action="store_true", help="demo usando Neo4j")
    a = ap.parse_args()
    if a.demo or a.neo4j:
        demo(a.neo4j)
    else:
        d, esc, sol = ejecutar_agente()
        print("Stock leido del repo:", esc.stock)
        _mostrar("Solicitud del JSON del agente", esc, sol)
