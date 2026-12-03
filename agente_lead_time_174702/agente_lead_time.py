import json
import math
import statistics
from datetime import date, timedelta

UMBRAL_RETRASO_PROMEDIO = 1.5
UMBRAL_DESVIACION = 2.5
MONTO_APROBACION = 100000
NIVEL_SERVICIO = 0.95
TOLERANCIA_DIAS = 1


def a_fecha(texto):
    return date.fromisoformat(texto)


def lead_time_dias(emision, recibida):
    return (a_fecha(recibida) - a_fecha(emision)).days


def percentil(valores, p):
    if not valores:
        raise ValueError("No hay valores")
    datos = sorted(valores)
    if len(datos) == 1:
        return float(datos[0])
    pos = p * (len(datos) - 1)
    bajo = math.floor(pos)
    alto = math.ceil(pos)
    return datos[bajo] + (datos[alto] - datos[bajo]) * (pos - bajo)


def estadisticas_por_componente(historial, nivel=NIVEL_SERVICIO):
    grupos = {}
    for fila in historial:
        grupos.setdefault((fila["proveedor"], fila["componente"]), []).append(fila)

    resultado = {}
    for (prov, comp), filas in grupos.items():
        reales = [lead_time_dias(f["emision"], f["recibida"]) for f in filas]
        prometidos = [lead_time_dias(f["emision"], f["prometida"]) for f in filas]
        retrasos = [r - p for r, p in zip(reales, prometidos)]
        a_tiempo = sum(1 for d in retrasos if d <= TOLERANCIA_DIAS) / len(filas)
        media = statistics.mean(reales)
        desv = statistics.stdev(reales) if len(reales) > 1 else 0.0
        indice = round(100 * a_tiempo * max(0.0, 1 - desv / media), 1)
        resultado[(prov, comp)] = {
            "proveedor": prov,
            "componente": comp,
            "entregas": len(filas),
            "lt_prometido": statistics.mean(prometidos),
            "lt_real_media": round(media, 2),
            "lt_real_desv": round(desv, 2),
            "lt_real_p95": round(percentil(reales, nivel), 2),
            "retraso_promedio": round(statistics.mean(retrasos), 2),
            "tasa_a_tiempo": round(a_tiempo, 2),
            "indice_confiabilidad": indice,
            "_reales": reales,
        }
    return resultado


def fecha_segura_pedido(fecha_requerida, lt_p95):
    return a_fecha(fecha_requerida) - timedelta(days=math.ceil(lt_p95))


def probabilidad_retraso(reales, dias_disponibles, dias_transcurridos=0):
    if not reales:
        return 0.0
    vigentes = [r for r in reales if r > dias_transcurridos]
    if not vigentes:
        return 1.0
    return sum(1 for r in vigentes if r > dias_disponibles) / len(vigentes)


def nivel_riesgo(prob):
    if prob >= 0.5:
        return "ALTO"
    if prob >= 0.2:
        return "MEDIO"
    return "BAJO"


def evaluar_proveedores(stats, umbral_retraso=UMBRAL_RETRASO_PROMEDIO, umbral_desv=UMBRAL_DESVIACION):
    alertas = []
    for (prov, comp), s in sorted(stats.items()):
        motivos = []
        if s["retraso_promedio"] >= umbral_retraso:
            motivos.append(f"retraso promedio {s['retraso_promedio']} dias")
        if s["lt_real_desv"] >= umbral_desv:
            motivos.append(f"desviacion {s['lt_real_desv']} dias")
        if motivos:
            alertas.append({"tipo": "ALERTA", "proveedor": prov, "componente": comp,
                            "motivo": "; ".join(motivos)})
    return alertas


def evaluar_ordenes(datos, stats, hoy, monto_aprobacion=MONTO_APROBACION):
    requeridas = {d["componente"]: d["requerida"] for d in datos["demanda"]}
    acciones = []
    for orden in datos["ordenes_abiertas"]:
        s = stats.get((orden["proveedor"], orden["componente"]))
        requerida = requeridas.get(orden["componente"])
        if s is None or requerida is None:
            acciones.append({"tipo": "SIN_DATOS", "oc": orden["oc"],
                             "detalle": "No hay historial o demanda para evaluar"})
            continue
        dias_disponibles = (a_fecha(requerida) - a_fecha(orden["emision"])).days
        transcurridos = (hoy - a_fecha(orden["emision"])).days
        prob = probabilidad_retraso(s["_reales"], dias_disponibles, transcurridos)
        riesgo = nivel_riesgo(prob)
        llegada_p95 = a_fecha(orden["emision"]) + timedelta(days=math.ceil(s["lt_real_p95"]))
        item = {
            "tipo": "RIESGO_ORDEN", "oc": orden["oc"], "componente": orden["componente"],
            "proveedor": orden["proveedor"], "requerida": requerida,
            "llegada_estimada_p95": llegada_p95.isoformat(),
            "prob_retraso": round(prob, 2), "riesgo": riesgo, "acciones": [],
        }
        if riesgo in ("ALTO", "MEDIO"):
            item["acciones"].append("RECOMENDAR: dar seguimiento al proveedor y confirmar fecha de entrega")
        if riesgo == "ALTO":
            if orden["monto"] >= monto_aprobacion:
                item["acciones"].append("APROBACION: adelantar o duplicar la orden requiere autorizacion (monto alto)")
            else:
                item["acciones"].append("RECOMENDAR: adelantar o duplicar la orden")
            item["acciones"].append("ESCALAR: avisar a compras, la fecha de produccion esta en riesgo")
        acciones.append(item)
    return acciones


def fechas_seguras(datos, stats, hoy):
    requeridas = {d["componente"]: d["requerida"] for d in datos["demanda"]}
    salida = []
    for comp in datos["componentes"]:
        s = stats.get((comp["proveedor"], comp["id"]))
        if s is None or comp["id"] not in requeridas:
            continue
        segura = fecha_segura_pedido(requeridas[comp["id"]], s["lt_real_p95"])
        salida.append({
            "componente": comp["id"], "proveedor": comp["proveedor"],
            "requerida": requeridas[comp["id"]],
            "lt_prometido": comp["lt_prometido"], "lt_seguro_p95": s["lt_real_p95"],
            "fecha_segura_pedido": segura.isoformat(),
            "estado": "VENCIDA: la orden ya debio emitirse" if segura < hoy else "EN TIEMPO",
        })
    return salida


def ejecutar(datos, nivel=NIVEL_SERVICIO, umbral_retraso=UMBRAL_RETRASO_PROMEDIO,
             umbral_desv=UMBRAL_DESVIACION, monto_aprobacion=MONTO_APROBACION):
    hoy = a_fecha(datos["hoy"])
    stats = estadisticas_por_componente(datos["historial"], nivel)
    return {
        "hoy": hoy.isoformat(),
        "estadisticas": [{k: v for k, v in s.items() if not k.startswith("_")}
                         for _, s in sorted(stats.items())],
        "alertas_proveedor": evaluar_proveedores(stats, umbral_retraso, umbral_desv),
        "fechas_seguras": fechas_seguras(datos, stats, hoy),
        "ordenes_abiertas": evaluar_ordenes(datos, stats, hoy, monto_aprobacion),
    }


def imprimir(reporte):
    print(f"=== Agente de Lead Time - fecha {reporte['hoy']} ===\n")
    print("Estadisticas por proveedor y componente:")
    for s in reporte["estadisticas"]:
        print(f"  {s['proveedor']}/{s['componente']}: prometido {s['lt_prometido']:.0f} d, "
              f"real {s['lt_real_media']} d (desv {s['lt_real_desv']}), P95 {s['lt_real_p95']} d, "
              f"a tiempo {s['tasa_a_tiempo']:.0%}, confiabilidad {s['indice_confiabilidad']}")
    print("\nAlertas de proveedor:")
    for a in reporte["alertas_proveedor"] or [{"proveedor": "-", "componente": "-", "motivo": "ninguna"}]:
        print(f"  {a['proveedor']}/{a['componente']}: {a['motivo']}")
    print("\nFechas seguras de pedido:")
    for f in reporte["fechas_seguras"]:
        print(f"  {f['componente']}: requerida {f['requerida']}, P95 {f['lt_seguro_p95']} d "
              f"-> pedir a mas tardar {f['fecha_segura_pedido']} ({f['estado']})")
    print("\nOrdenes abiertas:")
    for o in reporte["ordenes_abiertas"]:
        print(f"  {o['oc']} ({o['componente']}): riesgo {o['riesgo']} "
              f"(prob. retraso {o['prob_retraso']:.0%}), llegada estimada {o['llegada_estimada_p95']}")
        for a in o["acciones"]:
            print(f"      - {a}")


CYPHER_CARGA = """
MERGE (p:Proveedor {id: $proveedor})
MERGE (c:Componente {id: $componente})
MERGE (o:Orden {id: $oc})
  SET o.emision = date($emision), o.prometida = date($prometida)
MERGE (p)-[:SURTE]->(c)
MERGE (p)-[:EMITIO_ENTREGA]->(o)
MERGE (o)-[:DE]->(c)
FOREACH (_ IN CASE WHEN $recibida IS NULL THEN [] ELSE [1] END |
  MERGE (r:Recepcion {id: $oc + '-R'})
    SET r.fecha = date($recibida)
  MERGE (o)-[:RECIBIDA_EN]->(r))
"""


CYPHER_LT_REAL = """
MATCH (p:Proveedor)-[:EMITIO_ENTREGA]->(o:Orden)-[:DE]->(c:Componente),
      (o)-[:RECIBIDA_EN]->(r:Recepcion)
WITH p.id AS proveedor, c.id AS componente,
     duration.inDays(o.emision, r.fecha).days AS lt_real,
     duration.inDays(o.emision, o.prometida).days AS lt_prometido
RETURN proveedor, componente, count(*) AS entregas,
       avg(lt_real) AS media, stDev(lt_real) AS desviacion,
       percentileCont(lt_real, 0.95) AS p95, avg(lt_real - lt_prometido) AS retraso_promedio
ORDER BY proveedor, componente
"""


def cargar_grafo(driver, datos, base="neo4j"):
    filas = list(datos["historial"]) + [dict(o, recibida=None) for o in datos["ordenes_abiertas"]]
    for f in filas:
        driver.execute_query(CYPHER_CARGA, database_=base, proveedor=f["proveedor"],
                             componente=f["componente"], oc=f["oc"], emision=f["emision"],
                             prometida=f["prometida"], recibida=f.get("recibida"))
    return len(filas)


def consultar_lt_real(driver, base="neo4j"):
    registros, _, _ = driver.execute_query(CYPHER_LT_REAL, database_=base)
    return [r.data() for r in registros]


def main():
    import argparse
    import os
    ap = argparse.ArgumentParser(description="Agente de variabilidad de lead time")
    ap.add_argument("--datos", default=os.path.join(os.path.dirname(__file__), "datos_ejemplo.json"))
    ap.add_argument("--json", action="store_true", help="imprimir el reporte como JSON")
    ap.add_argument("--neo4j", action="store_true", help="cargar el historial a Neo4j y consultar")
    args = ap.parse_args()
    with open(args.datos, encoding="utf-8") as f:
        datos = json.load(f)
    reporte = ejecutar(datos)
    print(json.dumps(reporte, indent=2, ensure_ascii=False)) if args.json else imprimir(reporte)
    if args.neo4j:
        from dotenv import load_dotenv
        from neo4j import GraphDatabase
        load_dotenv()
        driver = GraphDatabase.driver(os.environ["NEO4J_URI"],
                                      auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"]))
        base = os.getenv("NEO4J_DATABASE", "neo4j")
        try:
            print("\nFilas cargadas a Neo4j:", cargar_grafo(driver, datos, base))
            print("Lead time real por proveedor (Cypher):")
            for fila in consultar_lt_real(driver, base):
                print("  ", fila)
        finally:
            driver.close()

if __name__ == "__main__":
    main()
