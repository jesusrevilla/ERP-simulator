"""Agente de Retrabajo y Desperdicio en Rutas (175877).

Sistema experto (reglas) + planeación hacia atrás de piezas por etapa.
Para usarse, se debe ejecutar: python agente.py [--neo4j]
"""
import json
import os
import sys
from pathlib import Path

AQUI = Path(__file__).parent
LIMITE_DESECHO = 0.05
LIMITE_RETRABAJO = 0.10


def validar(etapa):
    p, r, d = etapa["procesadas"], etapa["retrabajadas"], etapa["desechadas"]
    if p <= 0 or r < 0 or d < 0 or r + d > p or d == p:
        raise ValueError(f"Datos inválidos en la etapa '{etapa['nombre']}'")

def planear(etapas, pedido):
    """De la última etapa a la primera: cuántas piezas deben entrar en cada una."""
    plan = {}
    salida = pedido
    for e in sorted(etapas, key=lambda x: x["secuencia"], reverse=True):
        validar(e)
        buenas = e["procesadas"] - e["desechadas"]
        # División entera redondeada hacia arriba (sin errores de decimales).
        entrada = (salida * e["procesadas"] + buenas - 1) // buenas
        plan[e["secuencia"]] = entrada
        salida = entrada
    return plan

def decidir(etapas, pedido):
    plan = planear(etapas, pedido)
    resultado = []
    for e in sorted(etapas, key=lambda x: x["secuencia"]):
        desecho = e["desechadas"] / e["procesadas"]
        retrabajo = e["retrabajadas"] / e["procesadas"]
        entrada = plan[e["secuencia"]]
        decisiones = []
        if desecho > LIMITE_DESECHO:
            decisiones.append(
                f"ALERTA: desecho {desecho:.1%} mayor a {LIMITE_DESECHO:.0%}; agregar inspección."
            )
        if retrabajo > LIMITE_RETRABAJO:
            decisiones.append(
                f"RECOMENDACIÓN: retrabajo {retrabajo:.1%} mayor a {LIMITE_RETRABAJO:.0%}; revisar el método."
            )
        if entrada > e["inventario"]:
            decisiones.append(
                f"ESCALAR: faltan {entrada - e['inventario']} de {e['material']}."
            )
        resultado.append({**e, "entrada": entrada, "extra": entrada - pedido,
                          "decisiones": decisiones or ["APROBADA: sin problemas."]})
    return resultado

def reporte(ruta, pedido, resultado):
    lineas = [f"# Reporte de la ruta {ruta} (pedido: {pedido})", ""]
    for e in resultado:
        lineas.append(f"## Etapa {e['secuencia']}: {e['nombre']}")
        lineas.append(f"Piezas que deben entrar: {e['entrada']} ({e['extra']} adicionales)")
        lineas += [f"- {d}" for d in e["decisiones"]]
        lineas.append("")
    peor = max(resultado, key=lambda e: e["desechadas"] / e["procesadas"])
    lineas.append(f"Etapa con mayor desecho: {peor['nombre']}")
    return "\n".join(lineas)

def leer_desde_neo4j(datos):
    """Guarda la ruta como grafo de conocimiento y la vuelve a leer con Cypher."""
    from neo4j import GraphDatabase

    auth = (os.getenv("NEO4J_USER", "neo4j"), os.environ["NEO4J_PASSWORD"])
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    cargar, consultar = (AQUI / "consultas.cypher").read_text(encoding="utf-8").split(";")[:2]
    with GraphDatabase.driver(uri, auth=auth) as driver:
        driver.execute_query(cargar, ruta=datos["ruta"], etapas=datos["etapas"])
        registros = driver.execute_query(consultar, ruta=datos["ruta"]).records
    return [r.data() for r in registros]

def main():
    datos = json.loads((AQUI / "datos.json").read_text(encoding="utf-8"))
    etapas = leer_desde_neo4j(datos) if "--neo4j" in sys.argv else datos["etapas"]
    if len(etapas) != len(datos["etapas"]):
        raise RuntimeError("El grafo no devolvió todas las etapas")
    texto = reporte(datos["ruta"], datos["pedido"], decidir(etapas, datos["pedido"]))
    print(texto)
    (AQUI / "reporte.md").write_text(texto + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
