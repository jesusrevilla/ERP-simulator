import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

import agente_despacho as ad

AQUI = Path(__file__).resolve().parent
ESCENARIO = json.loads((AQUI / "escenario_gaming_pc.json").read_text(encoding="utf-8"))
CORTE = date.fromisoformat(ESCENARIO["fecha_corte"])


def informe(escenario=ESCENARIO, corte=CORTE):
    return ad.Agente(ad.GrafoMemoria(escenario)).analizar(corte)


def firmas(inf, folio):
    return {(h.regla, h.tipo, h.severidad) for h in inf.hallazgos if h.orden == folio}


class TestHechos(unittest.TestCase):
    def setUp(self):
        self.hechos = ad.construir_hechos(ESCENARIO)

    def test_cantidad_de_hechos(self):
        self.assertEqual({k: len(v) for k, v in self.hechos.items()},
                         {"ordenes": 6, "etapas": 17, "precedencias": 11, "lineas": 36, "existencias": 9})

    def test_ids_de_lineas_unicos(self):
        ids = [l["id"] for l in self.hechos["lineas"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_precedencia_salta_el_hueco_de_secuencia(self):
        pares = {(p["desde"], p["hasta"]) for p in self.hechos["precedencias"] if p["folio"] == "OP-003"}
        self.assertEqual(pares, {(1, 3)})

    def test_normalizar_ignora_el_orden_de_las_filas(self):
        otro = copy.deepcopy(self.hechos)
        for filas in otro.values():
            filas.reverse()
        self.assertEqual(ad.normalizar(self.hechos), ad.normalizar(otro))

    def test_parametros_de_carga(self):
        p = ad.parametros_carga(self.hechos)
        self.assertEqual(set(p), {"ordenes", "etapas", "precedencias", "lineas", "existencias"})
        self.assertIn({"desde": "OP-003-1", "hasta": "OP-003-3"}, p["precedencias"])


class TestPlaneacion(unittest.TestCase):
    def test_orden_topologico(self):
        self.assertEqual(ad.orden_topologico([3, 1, 2], [(1, 2), (2, 3)]), [1, 2, 3])

    def test_con_hueco_de_secuencia(self):
        self.assertEqual(ad.orden_topologico([1, 3], [(1, 3)]), [1, 3])

    def test_un_ciclo_se_rechaza(self):
        with self.assertRaises(ValueError):
            ad.orden_topologico([1, 2], [(1, 2), (2, 1)])

    def test_plan_de_una_orden_sana(self):
        plan = {p["orden"]: p for p in informe().planes}["OP-001"]
        self.assertEqual([p["secuencia"] for p in plan["pasos"]], [1, 2, 3])
        self.assertEqual([p["estado"] for p in plan["pasos"]], ["COMPLETA", "PENDIENTE", "PENDIENTE"])
        self.assertEqual(plan["holgura_dias"], 8)
        self.assertTrue(plan["viable"])

    def test_plan_de_orden_vencida(self):
        plan = {p["orden"]: p for p in informe().planes}["OP-006"]
        self.assertEqual(plan["holgura_dias"], -4)
        self.assertFalse(plan["viable"])

    def test_solo_se_planifican_ordenes_liberadas(self):
        esc = copy.deepcopy(ESCENARIO)
        esc["ordenes"][0]["estatus"] = "PLANIFICADA"
        self.assertEqual([p["orden"] for p in informe(esc).planes],
                         ["OP-002", "OP-003", "OP-004", "OP-005", "OP-006"])


class TestSistemaExperto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inf = informe()

    def test_orden_sana_recibe_aprobacion(self):
        self.assertEqual(firmas(self.inf, "OP-001"), {("RG-08", "APROBACION", "INFO")})

    def test_faltante_de_stock_recomienda_transferencia(self):
        self.assertEqual(firmas(self.inf, "OP-002"), {("RG-04", "RECOMENDACION", "ALTA")})
        mensaje = next(h.mensaje for h in self.inf.hallazgos if h.orden == "OP-002")
        self.assertIn("transferir 1 desde ALM-02", mensaje)

    def test_secuencia_no_correlativa(self):
        self.assertEqual(firmas(self.inf, "OP-003"), {("RG-01", "ESCALAMIENTO", "CRITICA")})

    def test_despacho_fuera_de_orden(self):
        self.assertEqual(firmas(self.inf, "OP-004"),
                         {("RG-03", "ALERTA", "CRITICA"), ("RG-07", "ALERTA", "ALTA")})

    def test_sobredespacho_y_linea_huerfana(self):
        self.assertEqual(firmas(self.inf, "OP-005"),
                         {("RG-06", "ALERTA", "CRITICA"), ("RG-05", "ALERTA", "ALTA")})

    def test_horizonte_y_orden_vencida(self):
        self.assertEqual(firmas(self.inf, "OP-006"),
                         {("RG-02", "ESCALAMIENTO", "ALTA"), ("RG-07", "ESCALAMIENTO", "CRITICA")})

    def test_las_cuatro_acciones_estan_presentes(self):
        self.assertEqual(set(self.inf.resumen()["por_tipo"]),
                         {"ALERTA", "APROBACION", "ESCALAMIENTO", "RECOMENDACION"})

    def test_hallazgos_ordenados_por_severidad(self):
        orden = [ad.SEVERIDAD[h.severidad] for h in self.inf.hallazgos]
        self.assertEqual(orden, sorted(orden))

    def test_ordenes_con_hallazgos_graves_no_se_aprueban(self):
        aprobadas = {h.orden for h in self.inf.hallazgos if h.tipo == "APROBACION"}
        self.assertEqual(aprobadas, {"OP-001"})

    def test_sin_almacen_alterno_se_escala_a_compras(self):
        esc = copy.deepcopy(ESCENARIO)
        esc["existencias"] = [x for x in esc["existencias"]
                              if not (x["almacen"] == "ALM-02" and x["material"] == "PowerSupply_750W")]
        h = next(h for h in informe(esc).hallazgos if h.regla == "RG-04")
        self.assertEqual((h.tipo, h.severidad, h.responsable), ("ESCALAMIENTO", "CRITICA", "Compras"))

    def test_orden_no_liberada_no_genera_acciones_de_despacho(self):
        esc = copy.deepcopy(ESCENARIO)
        esc["ordenes"][0]["estatus"] = "PLANIFICADA"
        self.assertEqual(firmas(informe(esc), "OP-001"), set())

    def test_la_fecha_de_corte_cambia_los_atrasos(self):
        inf = informe(corte=date(2026, 11, 10))
        reglas = {(h.orden, h.regla) for h in inf.hallazgos}
        self.assertNotIn(("OP-004", "RG-07"), reglas)
        self.assertNotIn(("OP-006", "RG-07"), reglas)

    def test_cierre_con_auditoria_de_costos(self):
        esc = copy.deepcopy(ESCENARIO)
        for l in esc["ordenes"][0]["lineas"]:
            l["despachada"] = l["planificada"]
        h = next(h for h in informe(esc).hallazgos if h.orden == "OP-001")
        self.assertIn("aprobar el cierre", h.mensaje)
        self.assertIn("Costo real 2330 contra planificado 2330", h.mensaje)


class TestInforme(unittest.TestCase):
    def test_json_serializable(self):
        datos = json.loads(json.dumps(informe().a_dict()))
        self.assertEqual(datos["fecha_corte"], "2026-11-11")
        self.assertEqual(len(datos["hallazgos"]), 9)
        self.assertEqual(len(datos["planes"]), 6)

    def test_markdown_tiene_las_secciones(self):
        texto = informe().a_markdown()
        for seccion in ("# Informe RutaGuard", "## Resumen", "## Hallazgos y acciones", "## Plan de despacho"):
            self.assertIn(seccion, texto)


class TestCypher(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cypher = ad.cargar_cypher()

    def test_sentencias_esperadas(self):
        esperadas = {"carga_limpiar"} | {f"carga_{k}" for k in ad.HECHOS} | {f"consulta_{k}" for k in ad.HECHOS}
        self.assertEqual(set(self.cypher), esperadas)

    def test_parametros_coinciden_con_los_de_carga(self):
        parametros = set(ad.parametros_carga(ad.construir_hechos(ESCENARIO)))
        for nombre, texto in self.cypher.items():
            if nombre.startswith("carga_") and nombre != "carga_limpiar":
                usados = set(__import__("re").findall(r"\$(\w+)", texto))
                self.assertEqual(usados, {nombre.removeprefix("carga_")})
                self.assertTrue(usados <= parametros)

    def test_todas_las_sentencias_usan_la_etiqueta_de_aislamiento(self):
        for texto in self.cypher.values():
            self.assertIn("RutaGuard", texto)

    def test_sin_punto_y_coma_final(self):
        for texto in self.cypher.values():
            self.assertFalse(texto.rstrip().endswith(";"))


class TestLineaDeComandos(unittest.TestCase):
    def test_salida_en_markdown_y_json(self):
        with tempfile.TemporaryDirectory() as d:
            md, js = Path(d) / "informe.md", Path(d) / "informe.json"
            with contextlib.redirect_stdout(io.StringIO()) as salida:
                codigo = ad.main(["--markdown", str(md), "--json", str(js)])
            self.assertEqual(codigo, 0)
            self.assertIn("# Informe RutaGuard", salida.getvalue())
            self.assertTrue(md.read_text(encoding="utf-8").startswith("# Informe RutaGuard"))
            self.assertEqual(json.loads(js.read_text(encoding="utf-8"))["fecha_corte"], "2026-11-11")

    def test_fecha_de_corte_por_argumento(self):
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            ad.main(["--corte", "2026-11-10"])
        self.assertIn("Fecha de corte: 2026-11-10", salida.getvalue())


def _neo4j_disponible():
    try:
        import neo4j  # noqa: F401
    except ImportError:
        return False
    return bool(os.getenv("NEO4J_PASSWORD"))


@unittest.skipUnless(_neo4j_disponible(), "requiere el paquete neo4j y NEO4J_PASSWORD")
class TestNeo4j(unittest.TestCase):
    def test_paridad_y_resultado_identico(self):
        grafo = ad.GrafoNeo4j(os.getenv("NEO4J_URI", "bolt://localhost:7687"),
                              os.getenv("NEO4J_USERNAME", "neo4j"), os.environ["NEO4J_PASSWORD"])
        try:
            grafo.esperar()
            grafo.cargar(ESCENARIO)
            self.assertEqual(ad.normalizar(grafo.hechos()), ad.normalizar(ad.construir_hechos(ESCENARIO)))
            desde_neo4j = ad.Agente(grafo).analizar(CORTE).a_dict()
        finally:
            grafo.cerrar()
        self.assertEqual(desde_neo4j, informe().a_dict())


if __name__ == "__main__":
    unittest.main()
