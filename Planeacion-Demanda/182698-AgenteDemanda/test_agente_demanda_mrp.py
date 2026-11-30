import unittest

from agente_demanda_mrp import (
    BOM_GAMING_PC,
    calcular_necesidades,
    evaluar_componente,
    planificar,
)


class TestAgenteDemandaMRP(unittest.TestCase):

    def test_necesidades_por_bom(self):
        pron = [{"cantidad": 100, "dias_hasta_necesidad": 30}]
        nec = calcular_necesidades(pron, BOM_GAMING_PC)
        self.assertEqual(nec["CPU Ryzen 7"]["cantidad"], 100)
        self.assertEqual(len(nec), 6)

    def test_necesidades_varios_periodos(self):
        pron = [{"cantidad": 50, "dias_hasta_necesidad": 30},
                {"cantidad": 70, "dias_hasta_necesidad": 60}]
        nec = calcular_necesidades(pron, {"SSD": 2})
        self.assertEqual(nec["SSD"]["cantidad"], 240)
        self.assertEqual(nec["SSD"]["dias"], 30)

    def test_demanda_negativa_es_error(self):
        with self.assertRaises(ValueError):
            calcular_necesidades([{"cantidad": -1, "dias_hasta_necesidad": 5}], BOM_GAMING_PC)

    def test_faltante_genera_compra(self):
        r = evaluar_componente("CPU", 100, 30, 40, 10, 10)
        self.assertEqual(r["estado"], "FALTANTE")
        self.assertEqual(r["accion"], "COMPRAR")
        self.assertEqual(r["cantidad_recomendada"], 50)
        self.assertFalse(r["escalar"])

    def test_lead_time_largo_es_compra_urgente(self):
        r = evaluar_componente("GPU", 100, 30, 20, 0, 45)
        self.assertEqual(r["accion"], "COMPRA URGENTE")
        self.assertTrue(r["escalar"])

    def test_supera_capacidad_de_abasto_escala(self):
        r = evaluar_componente("GPU", 100, 60, 0, 0, 10, capacidad_abasto=50)
        self.assertTrue(r["escalar"])

    def test_sobrestock_no_compra(self):
        r = evaluar_componente("RAM", 100, 30, 300, 0, 7)
        self.assertEqual(r["estado"], "SOBRESTOCK")
        self.assertEqual(r["accion"], "NO COMPRAR")
        self.assertEqual(r["cantidad_recomendada"], 0)

    def test_inventario_suficiente_es_ok(self):
        r = evaluar_componente("SSD", 100, 30, 100, 0, 7)
        self.assertEqual(r["estado"], "OK")
        self.assertEqual(r["accion"], "MANTENER")

    def test_stock_de_seguridad_aumenta_compra(self):
        r = evaluar_componente("SSD", 100, 30, 100, 0, 7, stock_seguridad=20)
        self.assertEqual(r["cantidad_recomendada"], 20)

    def test_planificar_ordena_faltantes_primero(self):
        pron = [{"cantidad": 100, "dias_hasta_necesidad": 30}]
        inv = {"CPU Ryzen 7": {"stock": 10}, "SSD 1TB NVMe": {"stock": 100}}
        res = planificar(pron, {"CPU Ryzen 7": 1, "SSD 1TB NVMe": 1}, inv, {})
        self.assertEqual(res[0]["componente"], "CPU Ryzen 7")


if __name__ == "__main__":
    unittest.main()
