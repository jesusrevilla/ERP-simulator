"""
Agente de Inventario Inmovilizado y Obsolescencia (Dead Stock)
Matrícula: 181877 - Tema: Inventario

Sistema experto basado en reglas (SI - ENTONCES) que:
  1. Lee del Knowledge Graph (Neo4j) el stock por artículo y almacén,
     sus movimientos, órdenes de compra abiertas y la demanda en otros almacenes.
  2. Calcula los días sin movimiento (aging) y clasifica cada registro.
  3. Calcula el capital inmovilizado.
  4. Decide acciones: alertar, recomendar, marcar órdenes de compra y escalar.
  5. Escribe las alertas de vuelta en el grafo (nodos DS_Alerta).

Uso:
  python agente.py --demo      # corre con datos de ejemplo, sin Neo4j
  python agente.py             # se conecta a Neo4j (variables de entorno)

Variables de entorno para Neo4j:
  NEO4J_URI (ej. neo4j+s://xxxx.databases.neo4j.io), NEO4J_USER, NEO4J_PASSWORD
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass, field
from datetime import date, timedelta

# ---------------------------------------------------------------------------
# Base de conocimiento: parámetros de las reglas
# ---------------------------------------------------------------------------
LIMITE_ACTIVO = 90          # 0 - 90 días       -> ACTIVO
LIMITE_LENTO = 180          # 91 - 180 días     -> LENTO
LIMITE_INMOVILIZADO = 365   # 181 - 365 días    -> INMOVILIZADO, > 365 -> OBSOLETO
UMBRAL_ESCALAMIENTO = 20_000.00   # capital inmovilizado que se escala a Finanzas

# Porcentaje sugerido de provisión contable por obsolescencia
PROVISION = {"INMOVILIZADO": 0.25, "OBSOLETO": 0.50}

ACTIVO, LENTO, INMOVILIZADO, OBSOLETO = "ACTIVO", "LENTO", "INMOVILIZADO", "OBSOLETO"


# ---------------------------------------------------------------------------
# Hechos (lo que el agente sabe de cada artículo en cada almacén)
# ---------------------------------------------------------------------------
@dataclass
class RegistroInventario:
    item_code: str
    nombre: str
    almacen: str
    stock: float
    costo: float
    ultima_salida: date | None = None
    primera_entrada: date | None = None
    ordenes_abiertas: list[str] = field(default_factory=list)
    almacenes_con_demanda: list[str] = field(default_factory=list)


@dataclass
class Decision:
    item_code: str
    almacen: str
    accion: str          # ALERTA, PROMOCION, TRANSFERIR, LIQUIDAR, REVISAR_OC, ESCALAR_FINANZAS
    detalle: str


@dataclass
class Evaluacion:
    registro: RegistroInventario
    dias_sin_movimiento: int
    categoria: str
    capital: float
    decisiones: list[Decision]


# ---------------------------------------------------------------------------
# Funciones de cálculo
# ---------------------------------------------------------------------------
def dias_sin_movimiento(ultima_salida: date | None,
                        primera_entrada: date | None,
                        hoy: date | None = None) -> int:
    """Días desde la última salida. Si nunca ha salido, desde la primera entrada."""
    hoy = hoy or date.today()
    referencia = ultima_salida or primera_entrada
    if referencia is None:
        return 0
    return (hoy - referencia).days


def clasificar(dias: int) -> str:
    """Regla de antigüedad (aging)."""
    if dias <= LIMITE_ACTIVO:
        return ACTIVO
    if dias <= LIMITE_LENTO:
        return LENTO
    if dias <= LIMITE_INMOVILIZADO:
        return INMOVILIZADO
    return OBSOLETO


def capital_inmovilizado(stock: float, costo: float) -> float:
    """Dinero congelado en el almacén = stock x costo unitario."""
    return round(stock * costo, 2)


# ---------------------------------------------------------------------------
# Motor de reglas (sistema experto)
# ---------------------------------------------------------------------------
def evaluar(reg: RegistroInventario, hoy: date | None = None) -> Evaluacion:
    dias = dias_sin_movimiento(reg.ultima_salida, reg.primera_entrada, hoy)
    categoria = clasificar(dias)
    capital = capital_inmovilizado(reg.stock, reg.costo)
    decisiones: list[Decision] = []

    def decide(accion: str, detalle: str) -> None:
        decisiones.append(Decision(reg.item_code, reg.almacen, accion, detalle))

    # R1: cualquier artículo fuera de ACTIVO genera alerta
    if categoria != ACTIVO:
        decide("ALERTA", f"{dias} días sin movimiento -> {categoria}")

    # R2: LENTO -> promoción
    if categoria == LENTO:
        decide("PROMOCION", "Aplicar promoción o descuento para acelerar la rotación")

    # R3: INMOVILIZADO -> transferir si otro almacén tiene demanda, si no, liquidar
    if categoria == INMOVILIZADO:
        if reg.almacenes_con_demanda:
            destino = ", ".join(sorted(reg.almacenes_con_demanda))
            decide("TRANSFERIR", f"Transferir stock a {destino} (tiene demanda reciente)")
        else:
            decide("LIQUIDAR", "Sin demanda en otros almacenes: liquidar con descuento")

    # R4: OBSOLETO -> liquidar o dar de baja
    if categoria == OBSOLETO:
        decide("LIQUIDAR", "Artículo obsoleto: liquidar o dar de baja")

    # R5: no seguir comprando lo que no se mueve
    if categoria in (INMOVILIZADO, OBSOLETO) and reg.ordenes_abiertas:
        for oc in reg.ordenes_abiertas:
            decide("REVISAR_OC", f"Orden {oc} marcada para revisión: el artículo no tiene movimiento")

    # R6: escalamiento a Finanzas con provisión sugerida
    if categoria in (INMOVILIZADO, OBSOLETO) and capital > UMBRAL_ESCALAMIENTO:
        provision = round(capital * PROVISION[categoria], 2)
        decide("ESCALAR_FINANZAS",
               f"Capital inmovilizado ${capital:,.2f} supera ${UMBRAL_ESCALAMIENTO:,.2f}; "
               f"provisión sugerida ${provision:,.2f} ({int(PROVISION[categoria] * 100)} %)")

    return Evaluacion(reg, dias, categoria, capital, decisiones)


def ejecutar_agente(registros: list[RegistroInventario], hoy: date | None = None) -> list[Evaluacion]:
    return [evaluar(r, hoy) for r in registros]


# ---------------------------------------------------------------------------
# Conexión con Neo4j
# ---------------------------------------------------------------------------
CONSULTA_REGISTROS = """
MATCH (a:DS_Articulo)-[s:STOCK_EN]->(w:DS_Almacen)
WHERE s.cantidad > 0
OPTIONAL MATCH (sal:DS_Movimiento {tipo: 'SALIDA'})-[:AFECTA]->(a),
               (sal)-[:REGISTRADO_EN]->(w)
WITH a, w, s, max(sal.fecha) AS ultima_salida
OPTIONAL MATCH (ent:DS_Movimiento {tipo: 'ENTRADA'})-[:AFECTA]->(a),
               (ent)-[:REGISTRADO_EN]->(w)
WITH a, w, s, ultima_salida, min(ent.fecha) AS primera_entrada
OPTIONAL MATCH (oc:DS_OrdenCompra {estado: 'ABIERTA'})-[:INCLUYE]->(a)
WITH a, w, s, ultima_salida, primera_entrada, collect(DISTINCT oc.numero) AS ordenes_abiertas
OPTIONAL MATCH (dem:DS_Movimiento {tipo: 'SALIDA'})-[:AFECTA]->(a),
               (dem)-[:REGISTRADO_EN]->(otro:DS_Almacen)
WHERE otro <> w AND dem.fecha >= date() - duration({days: 90})
RETURN a.itemCode AS item_code, a.nombre AS nombre, a.costo AS costo,
       w.codigo AS almacen, s.cantidad AS stock,
       ultima_salida, primera_entrada, ordenes_abiertas,
       collect(DISTINCT otro.codigo) AS almacenes_con_demanda
ORDER BY item_code, almacen
"""

GUARDAR_ALERTA = """
MATCH (a:DS_Articulo {itemCode: $item_code})
CREATE (a)-[:GENERA_ALERTA]->(:DS_Alerta {
    almacen: $almacen, categoria: $categoria, accion: $accion,
    detalle: $detalle, fecha: date()})
"""


def _a_fecha(valor) -> date | None:
    """Convierte neo4j.time.Date a datetime.date."""
    if valor is None:
        return None
    return valor.to_native() if hasattr(valor, "to_native") else valor


def leer_de_neo4j(driver) -> list[RegistroInventario]:
    with driver.session() as session:
        filas = session.run(CONSULTA_REGISTROS).data()
    return [
        RegistroInventario(
            item_code=f["item_code"], nombre=f["nombre"], almacen=f["almacen"],
            stock=f["stock"], costo=f["costo"],
            ultima_salida=_a_fecha(f["ultima_salida"]),
            primera_entrada=_a_fecha(f["primera_entrada"]),
            ordenes_abiertas=f["ordenes_abiertas"],
            almacenes_con_demanda=f["almacenes_con_demanda"],
        )
        for f in filas
    ]


def guardar_en_neo4j(driver, evaluaciones: list[Evaluacion]) -> int:
    total = 0
    with driver.session() as session:
        session.run("MATCH (al:DS_Alerta) DETACH DELETE al")   # reinicia alertas de la corrida anterior
        for ev in evaluaciones:
            for d in ev.decisiones:
                session.run(GUARDAR_ALERTA, item_code=d.item_code, almacen=d.almacen,
                            categoria=ev.categoria, accion=d.accion, detalle=d.detalle)
                total += 1
    return total


# ---------------------------------------------------------------------------
# Datos de demostración (mismos que crear_grafo.cypher)
# ---------------------------------------------------------------------------
def datos_demo(hoy: date | None = None) -> list[RegistroInventario]:
    hoy = hoy or date.today()
    hace = lambda d: hoy - timedelta(days=d)  # noqa: E731
    return [
        RegistroInventario("A001", "Tornillo M6", "ALM-CEN", 5000, 2.50, hace(10), hace(400), ["OC-1002"]),
        RegistroInventario("A002", "Monitor 24 pulgadas", "ALM-CEN", 12, 2800.00, hace(120), hace(300)),
        RegistroInventario("A003", "Teclado mecánico", "ALM-CEN", 25, 950.00, hace(200), hace(280), [], ["ALM-NTE"]),
        RegistroInventario("A003", "Teclado mecánico", "ALM-NTE", 10, 950.00, hace(15), hace(100)),
        RegistroInventario("A004", "Cable VGA", "ALM-CEN", 300, 85.00, None, hace(500), ["OC-1003"]),
        RegistroInventario("A005", "Impresora matriz punto", "ALM-CEN", 8, 4200.00, hace(450), hace(700), ["OC-1001"]),
        RegistroInventario("A006", "Mouse inalámbrico", "ALM-CEN", 40, 320.00, hace(230), hace(250), [], ["ALM-NTE"]),
        RegistroInventario("A006", "Mouse inalámbrico", "ALM-NTE", 60, 320.00, hace(5), hace(60)),
        RegistroInventario("A007", "Disco duro IDE 80GB", "ALM-SUR", 30, 600.00, None, hace(900)),
    ]


# ---------------------------------------------------------------------------
# Reporte en consola
# ---------------------------------------------------------------------------
def imprimir_reporte(evaluaciones: list[Evaluacion]) -> None:
    linea = "=" * 92
    print(linea)
    print("  AGENTE DE INVENTARIO INMOVILIZADO (DEAD STOCK) - Reporte".center(92))
    print(linea)
    print(f"{'Artículo':<6} {'Nombre':<24} {'Almacén':<8} {'Stock':>6} {'Días':>5} "
          f"{'Categoría':<13} {'Capital':>13}")
    print("-" * 92)
    for ev in evaluaciones:
        r = ev.registro
        print(f"{r.item_code:<6} {r.nombre[:24]:<24} {r.almacen:<8} {r.stock:>6g} "
              f"{ev.dias_sin_movimiento:>5} {ev.categoria:<13} ${ev.capital:>12,.2f}")

    print("\n" + linea)
    print("  DECISIONES DEL AGENTE")
    print(linea)
    for ev in evaluaciones:
        for d in ev.decisiones:
            print(f"[{d.accion:<16}] {d.item_code} @ {d.almacen}: {d.detalle}")

    resumen: dict[str, int] = {}
    for ev in evaluaciones:
        resumen[ev.categoria] = resumen.get(ev.categoria, 0) + 1
    capital_total = sum(ev.capital for ev in evaluaciones if ev.categoria in (INMOVILIZADO, OBSOLETO))

    print("\n" + linea)
    print("  RESUMEN")
    print(linea)
    for cat in (ACTIVO, LENTO, INMOVILIZADO, OBSOLETO):
        print(f"  {cat:<13}: {resumen.get(cat, 0)} registro(s)")
    print(f"  Capital inmovilizado total (> {LIMITE_LENTO} días): ${capital_total:,.2f}")
    print(linea)


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente de Inventario Inmovilizado (Dead Stock)")
    parser.add_argument("--demo", action="store_true", help="Usar datos de ejemplo sin Neo4j")
    args = parser.parse_args()

    if args.demo:
        evaluaciones = ejecutar_agente(datos_demo())
        imprimir_reporte(evaluaciones)
        return

    from neo4j import GraphDatabase  # se importa aquí para que --demo y las pruebas no lo requieran

    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    usuario = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password")

    with GraphDatabase.driver(uri, auth=(usuario, password)) as driver:
        registros = leer_de_neo4j(driver)
        evaluaciones = ejecutar_agente(registros)
        imprimir_reporte(evaluaciones)
        total = guardar_en_neo4j(driver, evaluaciones)
        print(f"\n{total} alerta(s) guardadas en Neo4j como nodos DS_Alerta.")


if __name__ == "__main__":
    main()
