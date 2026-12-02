"""
Agente Inteligente de Clasificacion ABC-XYZ, Rotacion (DIO) y Lotes Economicos (EOQ).
Modulo: Inventario - TechAssembly S.A.
Matricula: 176453
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
from statistics import mean, pstdev
from typing import Dict, List, Optional, Tuple


# Reglas de politica recomendada y rango objetivo de DIO (dias de cobertura) por cuadrante
REGLAS_CUADRANTE: Dict[str, Dict[str, object]] = {
    "AX": {
        "politica": "Revision Continua EOQ",
        "dio_min": 15.0,
        "dio_max": 35.0,
        "prioridad_ajuste": 1,
    },
    "AY": {
        "politica": "EOQ con Margen de Variabilidad",
        "dio_min": 20.0,
        "dio_max": 45.0,
        "prioridad_ajuste": 2,
    },
    "AZ": {
        "politica": "Compra Bajo Demanda / Contrato Marco",
        "dio_min": 10.0,
        "dio_max": 30.0,
        "prioridad_ajuste": 3,
    },
    "BX": {
        "politica": "Revision Periodica EOQ",
        "dio_min": 20.0,
        "dio_max": 55.0,
        "prioridad_ajuste": 4,
    },
    "BY": {
        "politica": "Min-Max Dinamico",
        "dio_min": 25.0,
        "dio_max": 60.0,
        "prioridad_ajuste": 5,
    },
    "BZ": {
        "politica": "Compra Consolidada Bajo Pedido",
        "dio_min": 15.0,
        "dio_max": 40.0,
        "prioridad_ajuste": 6,
    },
    "CX": {
        "politica": "Suministro Programado Estandar",
        "dio_min": 30.0,
        "dio_max": 90.0,
        "prioridad_ajuste": 7,
    },
    "CY": {
        "politica": "Min-Max Estatico",
        "dio_min": 30.0,
        "dio_max": 90.0,
        "prioridad_ajuste": 8,
    },
    "CZ": {
        "politica": "Compra Ocasional / Sin Stock Excedente",
        "dio_min": 10.0,
        "dio_max": 45.0,
        "prioridad_ajuste": 9,
    },
}


@dataclass
class ArticuloInventario:
    codigo: str
    nombre: str
    stock_actual: int
    costo_unitario: float
    costo_orden: float
    tasa_mantenimiento_anual: float
    consumos_mensuales: List[float]
    politica_actual: str = "Sin politica"
    producto_padre: str = "PC001"
    cantidad_bom: int = 1


@dataclass
class ResultadoArticulo:
    codigo: str
    nombre: str
    stock_actual: int
    costo_unitario: float
    consumo_anual: float
    valor_consumo_anual: float
    porcentaje_valor: float
    porcentaje_acumulado: float
    clase_abc: str
    coeficiente_variacion: float
    patron_xyz: str
    cuadrante: str
    valor_inventario: float
    costo_mantenimiento_anual: float
    rotacion_anual: float
    dio: float
    eoq: int
    politica_actual: str
    politica_recomendada: str
    estado_cobertura: str
    decision: str
    alertas: List[str] = field(default_factory=list)


@dataclass
class PlanReabastecimiento:
    lotes_propuestos: Dict[str, int]
    unidades_proyectadas: int
    capital_proyectado: float
    presupuesto_maximo: float
    capacidad_maxima: int
    cumple_restricciones: bool
    requiere_escalamiento: bool
    acciones_plan: List[str]


class AgenteRotacionABCXYZ:
    """Agente basado en conocimiento para clasificacion ABC-XYZ, DIO, EOQ y planeacion."""

    def __init__(
        self,
        almacen_id: str = "ALM-CENT-01",
        almacen_nombre: str = "Almacen Central Componentes",
        presupuesto_maximo: float = 320000.0,
        capacidad_maxima: int = 550,
        dias_anio: int = 365,
    ) -> None:
        self.almacen_id = almacen_id
        self.almacen_nombre = almacen_nombre
        self.presupuesto_maximo = presupuesto_maximo
        self.capacidad_maxima = capacidad_maxima
        self.dias_anio = dias_anio

    @classmethod
    def desde_json(cls, ruta_json: str | Path) -> Tuple["AgenteRotacionABCXYZ", List[ArticuloInventario]]:
        ruta = Path(ruta_json)
        with ruta.open("r", encoding="utf-8") as archivo:
            data = json.load(archivo)

        meta = data.get("metadata", {})
        almacen = data.get("almacen", {})
        agente = cls(
            almacen_id=almacen.get("id", "ALM-CENT-01"),
            almacen_nombre=almacen.get("nombre", "Almacen Central Componentes"),
            presupuesto_maximo=float(almacen.get("presupuesto_maximo", 320000.0)),
            capacidad_maxima=int(almacen.get("capacidad_maxima_unidades", 550)),
            dias_anio=int(meta.get("dias_anio", 365)),
        )

        articulos = [
            ArticuloInventario(
                codigo=item["codigo"],
                nombre=item["nombre"],
                stock_actual=int(item["stock_actual"]),
                costo_unitario=float(item["costo_unitario"]),
                costo_orden=float(item["costo_orden"]),
                tasa_mantenimiento_anual=float(item["tasa_mantenimiento_anual"]),
                consumos_mensuales=[float(x) for x in item["consumos_mensuales"]],
                politica_actual=item.get("politica_actual", "Sin politica"),
                producto_padre=item.get("producto_padre", "PC001"),
                cantidad_bom=int(item.get("cantidad_bom", 1)),
            )
            for item in data.get("articulos", [])
        ]
        return agente, articulos

    @staticmethod
    def calcular_consumo_anual(consumos_mensuales: List[float]) -> float:
        if not consumos_mensuales:
            return 0.0
        return round(mean(consumos_mensuales) * 12.0, 2)

    @staticmethod
    def calcular_coeficiente_variacion(consumos_mensuales: List[float]) -> float:
        if not consumos_mensuales:
            return 0.0
        promedio = mean(consumos_mensuales)
        if promedio <= 0:
            return 0.0
        desviacion = pstdev(consumos_mensuales)
        return round(desviacion / promedio, 4)

    @staticmethod
    def clasificar_xyz(coeficiente_variacion: float) -> str:
        if coeficiente_variacion <= 0.25:
            return "X"
        if coeficiente_variacion <= 0.50:
            return "Y"
        return "Z"

    @staticmethod
    def calcular_eoq(consumo_anual: float, costo_orden: float, costo_unitario: float, tasa_mantenimiento: float) -> int:
        costo_mant_unitario = costo_unitario * tasa_mantenimiento
        if consumo_anual <= 0 or costo_orden <= 0 or costo_mant_unitario <= 0:
            return 0
        eoq_raw = math.sqrt((2.0 * consumo_anual * costo_orden) / costo_mant_unitario)
        return max(1, int(round(eoq_raw)))

    def evaluar_reglas_experto(
        self,
        cuadrante: str,
        dio: float,
        politica_actual: str,
        costo_mantenimiento_anual: float,
        valor_inventario: float,
    ) -> Tuple[str, str, str, List[str]]:
        regla = REGLAS_CUADRANTE[cuadrante]
        politica_rec = str(regla["politica"])
        dio_min = float(regla["dio_min"])
        dio_max = float(regla["dio_max"])
        alertas: List[str] = []

        if dio == 0:
            estado = "SIN_EXISTENCIA"
            alertas.append("ALERTA: Stock agotado (DIO = 0 dias).")
        elif dio > dio_max:
            estado = "SOBREINVENTARIO"
            alertas.append(
                f"ALERTA_SOBRECOBERTURA: DIO ({dio:.1f} d) excede limite de cuadrante {cuadrante} ({dio_max:.0f} d)."
            )
        elif dio < dio_min:
            estado = "COBERTURA_BAJA"
            alertas.append(
                f"ALERTA_BAJA_COBERTURA: DIO ({dio:.1f} d) menor al minimo objetivo ({dio_min:.0f} d)."
            )
        else:
            estado = "OPTIMO"

        if politica_actual != politica_rec:
            alertas.append(
                f"RECOMENDACION_POLITICA: Migrar de '{politica_actual}' a '{politica_rec}'."
            )

        # Escalamiento financiero si un solo articulo supera 40% del presupuesto o alto costo de mantenimiento
        umbral_capital_item = self.presupuesto_maximo * 0.40
        if valor_inventario > umbral_capital_item or (cuadrante.endswith("Z") and estado == "SOBREINVENTARIO"):
            decision = "ESCALAMIENTO"
            alertas.append(
                f"ESCALAMIENTO_COMPRAS: Capital inmovilizado (${valor_inventario:,.2f}) requiere revision de lotes."
            )
        elif estado in ("SOBREINVENTARIO", "COBERTURA_BAJA", "SIN_EXISTENCIA") or politica_actual != politica_rec:
            decision = "RECOMENDACION"
        else:
            decision = "APROBACION"

        if costo_mantenimiento_anual > 35000.0 and decision != "ESCALAMIENTO":
            alertas.append(
                f"AVISO_COSTO: Costo anual de mantenimiento elevado (${costo_mantenimiento_anual:,.2f})."
            )

        return politica_rec, estado, decision, alertas

    def analizar_inventario(self, articulos: List[ArticuloInventario]) -> List[ResultadoArticulo]:
        if not articulos:
            return []

        preliminares = []
        for art in articulos:
            consumo_anual = self.calcular_consumo_anual(art.consumos_mensuales)
            valor_consumo_anual = round(consumo_anual * art.costo_unitario, 2)
            cv = self.calcular_coeficiente_variacion(art.consumos_mensuales)
            preliminares.append((art, consumo_anual, valor_consumo_anual, cv))

        # Ordenar descendente por valor de consumo anual para clasificacion Pareto ABC
        preliminares.sort(key=lambda fila: fila[2], reverse=True)
        total_valor_consumo = sum(fila[2] for fila in preliminares)

        resultados: List[ResultadoArticulo] = []
        acumulado = 0.0

        for idx, (art, consumo_anual, valor_consumo_anual, cv) in enumerate(preliminares):
            porcentaje = (valor_consumo_anual / total_valor_consumo * 100.0) if total_valor_consumo > 0 else 0.0
            acumulado_previo = acumulado
            acumulado = min(100.0, acumulado + porcentaje)

            # El primer articulo o los que acumulan hasta 80% se asignan a A
            if idx == 0 or acumulado_previo < 80.0:
                clase_abc = "A"
            elif acumulado_previo < 95.0:
                clase_abc = "B"
            else:
                clase_abc = "C"

            patron_xyz = self.clasificar_xyz(cv)
            cuadrante = f"{clase_abc}{patron_xyz}"

            valor_inventario = round(art.stock_actual * art.costo_unitario, 2)
            costo_mant = round(valor_inventario * art.tasa_mantenimiento_anual, 2)
            rotacion = round(consumo_anual / art.stock_actual, 2) if art.stock_actual > 0 else 0.0
            consumo_diario = consumo_anual / float(self.dias_anio)
            dio = round(art.stock_actual / consumo_diario, 2) if consumo_diario > 0 else 0.0
            eoq = self.calcular_eoq(
                consumo_anual, art.costo_orden, art.costo_unitario, art.tasa_mantenimiento_anual
            )

            politica_rec, estado_cobertura, decision, alertas = self.evaluar_reglas_experto(
                cuadrante=cuadrante,
                dio=dio,
                politica_actual=art.politica_actual,
                costo_mantenimiento_anual=costo_mant,
                valor_inventario=valor_inventario,
            )

            resultados.append(
                ResultadoArticulo(
                    codigo=art.codigo,
                    nombre=art.nombre,
                    stock_actual=art.stock_actual,
                    costo_unitario=art.costo_unitario,
                    consumo_anual=consumo_anual,
                    valor_consumo_anual=valor_consumo_anual,
                    porcentaje_valor=round(porcentaje, 2),
                    porcentaje_acumulado=round(acumulado, 2),
                    clase_abc=clase_abc,
                    coeficiente_variacion=cv,
                    patron_xyz=patron_xyz,
                    cuadrante=cuadrante,
                    valor_inventario=valor_inventario,
                    costo_mantenimiento_anual=costo_mant,
                    rotacion_anual=rotacion,
                    dio=dio,
                    eoq=eoq,
                    politica_actual=art.politica_actual,
                    politica_recomendada=politica_rec,
                    estado_cobertura=estado_cobertura,
                    decision=decision,
                    alertas=alertas,
                )
            )

        return resultados

    def planificar_lotes_presupuesto(self, resultados: List[ResultadoArticulo]) -> PlanReabastecimiento:
        """
        Planifica el lote de reabastecimiento por SKU respetando el tope presupuestal
        y la capacidad fisica del almacen, priorizando articulos criticos ABC.
        """
        lotes: Dict[str, int] = {}
        acciones: List[str] = []

        # Lote inicial: si tiene sobreinventario se propone lote 0 (frenar compra); si no, EOQ
        for r in resultados:
            if r.estado_cobertura == "SOBREINVENTARIO":
                lotes[r.codigo] = 0
                acciones.append(f"{r.codigo} ({r.cuadrante}): Lote reducido a 0 por sobrecobertura (DIO={r.dio}d).")
            else:
                lotes[r.codigo] = r.eoq

        def calcular_totales(mapa_lotes: Dict[str, int]) -> Tuple[int, float]:
            unidades = sum(r.stock_actual + mapa_lotes[r.codigo] for r in resultados)
            capital = sum((r.stock_actual + mapa_lotes[r.codigo]) * r.costo_unitario for r in resultados)
            return unidades, round(capital, 2)

        unidades_proj, capital_proj = calcular_totales(lotes)

        # Ajuste iterativo reduciendo primero lotes de menor prioridad y articulos sin baja cobertura
        orden_recorte = sorted(
            resultados,
            key=lambda x: (
                x.estado_cobertura != "COBERTURA_BAJA",
                int(REGLAS_CUADRANTE[x.cuadrante]["prioridad_ajuste"]),
            ),
            reverse=True,
        )

        for item in orden_recorte:
            if capital_proj <= self.presupuesto_maximo and unidades_proj <= self.capacidad_maxima:
                break
            lote_actual = lotes[item.codigo]
            if lote_actual <= 0:
                continue

            # Recortar lote gradualmente (hasta minimo 25% del EOQ si es clase A, o 0 si es B/C)
            minimo_permitido = max(1, item.eoq // 4) if item.clase_abc == "A" else 0
            while lote_actual > minimo_permitido and (
                capital_proj > self.presupuesto_maximo or unidades_proj > self.capacidad_maxima
            ):
                paso = max(1, lote_actual // 4)
                lote_actual = max(minimo_permitido, lote_actual - paso)
                lotes[item.codigo] = lote_actual
                unidades_proj, capital_proj = calcular_totales(lotes)

            if lotes[item.codigo] != item.eoq:
                acciones.append(
                    f"{item.codigo} ({item.cuadrante}): Lote ajustado de {item.eoq} a {lotes[item.codigo]} "
                    f"por restriccion de presupuesto/capacidad."
                )

        cumple = capital_proj <= self.presupuesto_maximo and unidades_proj <= self.capacidad_maxima
        requiere_escalamiento = not cumple or any(r.decision == "ESCALAMIENTO" for r in resultados)
        if not cumple:
            acciones.append(
                f"ESCALAMIENTO_PRESUPUESTO: Capital proyectado (${capital_proj:,.2f}) o unidades ({unidades_proj}) "
                f"superan limite (${self.presupuesto_maximo:,.2f} / {self.capacidad_maxima} u)."
            )

        return PlanReabastecimiento(
            lotes_propuestos=lotes,
            unidades_proyectadas=unidades_proj,
            capital_proyectado=capital_proj,
            presupuesto_maximo=self.presupuesto_maximo,
            capacidad_maxima=self.capacidad_maxima,
            cumple_restricciones=cumple,
            requiere_escalamiento=requiere_escalamiento,
            acciones_plan=acciones,
        )

    def sincronizar_neo4j(self, resultados: List[ResultadoArticulo]) -> Tuple[bool, List[Dict[str, object]]]:
        """Persiste resultados en el grafo de Neo4j y retorna resumen analitico."""
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")

        try:
            from neo4j import GraphDatabase

            with GraphDatabase.driver(uri, auth=(user, password)) as driver:
                with driver.session() as session:
                    session.run(
                        """
                        MERGE (al:Almacen {id: $almacen_id})
                        SET al.nombre = $almacen_nombre,
                            al.presupuesto_maximo = $presupuesto,
                            al.capacidad_maxima_unidades = $capacidad
                        """,
                        almacen_id=self.almacen_id,
                        almacen_nombre=self.almacen_nombre,
                        presupuesto=self.presupuesto_maximo,
                        capacidad=self.capacidad_maxima,
                    )

                    for r in resultados:
                        session.run(
                            """
                            MERGE (a:Articulo {codigo: $codigo})
                            SET a.nombre = $nombre,
                                a.stock_actual = $stock,
                                a.costo_unitario = $costo,
                                a.consumo_anual = $consumo_anual,
                                a.coeficiente_variacion = $cv,
                                a.cuadrante_abc_xyz = $cuadrante,
                                a.rotacion_anual = $rotacion,
                                a.dio = $dio,
                                a.eoq = $eoq,
                                a.politica_actual = $pol_actual,
                                a.politica_recomendada = $pol_rec,
                                a.estado_cobertura = $estado,
                                a.decision = $decision
                            WITH a
                            MERGE (c:CategoriaABC {codigo: $abc})
                            MERGE (px:PatronXYZ {codigo: $xyz})
                            MERGE (pol:PoliticaInventario {nombre: $pol_rec})
                            MERGE (al:Almacen {id: $almacen_id})
                            MERGE (a)-[:CLASIFICADO_ABC]->(c)
                            MERGE (a)-[:TIENE_VARIABILIDAD]->(px)
                            MERGE (a)-[:APLICA_POLITICA]->(pol)
                            MERGE (al)-[rel:ALMACENA]->(a)
                            SET rel.stock = $stock
                            """,
                            codigo=r.codigo,
                            nombre=r.nombre,
                            stock=r.stock_actual,
                            costo=r.costo_unitario,
                            consumo_anual=r.consumo_anual,
                            cv=r.coeficiente_variacion,
                            cuadrante=r.cuadrante,
                            rotacion=r.rotacion_anual,
                            dio=r.dio,
                            eoq=r.eoq,
                            pol_actual=r.politica_actual,
                            pol_rec=r.politica_recomendada,
                            estado=r.estado_cobertura,
                            decision=r.decision,
                            abc=r.clase_abc,
                            xyz=r.patron_xyz,
                            almacen_id=self.almacen_id,
                        )

                    res = session.run(
                        """
                        MATCH (al:Almacen {id: $almacen_id})-[:ALMACENA]->(a:Articulo)
                        RETURN a.codigo AS codigo, a.cuadrante_abc_xyz AS cuadrante,
                               a.dio AS dio, a.eoq AS eoq, a.decision AS decision
                        ORDER BY a.dio DESC
                        """,
                        almacen_id=self.almacen_id,
                    )
                    registros = [dict(row) for row in res]
            return True, registros
        except Exception:
            return False, []


def ejecutar_flujo_completo(ruta_json: Optional[str | Path] = None) -> Tuple[List[ResultadoArticulo], PlanReabastecimiento, bool]:
    if ruta_json is None:
        ruta_json = Path(__file__).resolve().parent / "eventos_abc_xyz_176453.json"

    agente, articulos = AgenteRotacionABCXYZ.desde_json(ruta_json)
    resultados = agente.analizar_inventario(articulos)
    plan = agente.planificar_lotes_presupuesto(resultados)
    conectado_neo4j, resumen_grafo = agente.sincronizar_neo4j(resultados)

    print("=" * 88)
    print(" AGENTE DE CLASIFICACION ABC-XYZ, ROTACION (DIO) Y LOTES ECONOMICOS (EOQ) - 176453")
    print("=" * 88)
    print(f"Almacen: {agente.almacen_nombre} ({agente.almacen_id})")
    print(f"Tope Presupuestal: ${agente.presupuesto_maximo:,.2f} | Capacidad Max: {agente.capacidad_maxima} unidades\n")

    encabezado = (
        f"{'SKU':<9} | {'Cuad':<4} | {'Stock':>5} | {'Rotac':>6} | {'DIO(d)':>7} | "
        f"{'EOQ':>4} | {'Estado':<15} | {'Decision':<13}"
    )
    print(encabezado)
    print("-" * len(encabezado))
    for r in resultados:
        print(
            f"{r.codigo:<9} | {r.cuadrante:<4} | {r.stock_actual:>5} | {r.rotacion_anual:>6.2f} | "
            f"{r.dio:>7.1f} | {r.eoq:>4} | {r.estado_cobertura:<15} | {r.decision:<13}"
        )

    print("\n--- ALERTAS Y RECOMENDACIONES DEL SISTEMA EXPERTO ---")
    for r in resultados:
        if r.alertas:
            for alerta in r.alertas:
                print(f"[{r.codigo} - {r.cuadrante}] {alerta}")

    print("\n--- PLAN DE REABASTECIMIENTO BAJO RESTRICCIONES ---")
    print(f"Lotes propuestos: {plan.lotes_propuestos}")
    print(
        f"Proyeccion -> Unidades: {plan.unidades_proyectadas}/{plan.capacidad_maxima} | "
        f"Capital: ${plan.capital_proyectado:,.2f} / ${plan.presupuesto_maximo:,.2f}"
    )
    print(f"Cumple restricciones: {plan.cumple_restricciones} | Requiere escalamiento: {plan.requiere_escalamiento}")
    for accion in plan.acciones_plan:
        print(f"  * {accion}")

    print("\n--- ESTADO KNOWLEDGE GRAPH NEO4J ---")
    if conectado_neo4j:
        print(f"Sincronizacion Neo4j exitosa ({len(resumen_grafo)} nodos de Articulo consultados).")
    else:
        print("Neo4j no disponible en entorno local; ejecucion completada en memoria.")

    return resultados, plan, conectado_neo4j


if __name__ == "__main__":
    ejecutar_flujo_completo()
