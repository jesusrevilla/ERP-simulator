"""
Pruebas unitarias y funcionales para el Agente de Enrutamiento de Almacenes,
Ubicaciones (Bin Locations) y Drop Ship.
Matrícula: 182928 | Issue: #410
"""

import unittest

from agente_dropship import AgenteAlmacenesDropShip


class TestAgenteAlmacenesDropShip(unittest.TestCase):
    def setUp(self) -> None:
        self.agente = AgenteAlmacenesDropShip()

    def test_01_entrada_en_bin_fisica_con_capacidad(self) -> None:
        res = self.agente.evaluar_entrada("ART-100", 10)
        self.assertEqual(res["accion"], "UBICADO_EN_BIN")
        self.assertEqual(res["tipo_almacen"], "FISICO")
        self.assertEqual(res["almacen"], "ALM-01")
        self.assertIn(res["bin_code"], ("BIN-A1", "BIN-A2"))

    def test_02_alerta_capacidad_superada_desvia_a_recepcion_temporal(self) -> None:
        # Ninguna Bin física tiene capacidad para 60 (máximo 50 en BIN-A1)
        res = self.agente.evaluar_entrada("ART-100", 60)
        self.assertEqual(res["accion"], "ALERTA_CAPACIDAD_DESVIO_RECEPCION")
        self.assertEqual(res["almacen"], "ALM-REC")
        self.assertEqual(res["bin_code"], "BIN-REC-01")

    def test_03_surtido_desde_almacen_fisico(self) -> None:
        # ART-100 inicia con 20 piezas en BIN-A2
        res = self.agente.evaluar_salida("ART-100", 5)
        self.assertEqual(res["accion"], "APROBADO_SURTIDO_FISICO")
        self.assertEqual(res["almacen"], "ALM-01")
        self.assertEqual(res["bin_code"], "BIN-A2")
        self.assertEqual(res["stock_restante"], 15)

    def test_04_enrutamiento_automatico_a_dropship(self) -> None:
        # ART-200 tiene 0 stock físico pero permite_dropship=True y PROV-01 soporta Drop Ship
        res = self.agente.evaluar_salida("ART-200", 3)
        self.assertEqual(res["accion"], "ENRUTADO_DROPSHIP")
        self.assertEqual(res["almacen"], "ALM-DS")
        self.assertEqual(res["bin_code"], "BIN-DS-01")
        self.assertEqual(res["proveedor_id"], "PROV-01")

    def test_05_alerta_stock_en_zona_de_transito(self) -> None:
        # ART-300 tiene 0 stock físico, no permite Drop Ship, pero tiene 15 en BIN-TRN-01
        res = self.agente.evaluar_salida("ART-300", 4)
        self.assertEqual(res["accion"], "ALERTA_EN_TRANSITO")
        self.assertEqual(res["almacen"], "ALM-TRN")
        self.assertEqual(res["bin_code"], "BIN-TRN-01")
        self.assertEqual(res["cantidad_en_transito"], 15)

    def test_06_escalamiento_desabasto_sin_dropship(self) -> None:
        # ART-400 no tiene stock físico, ni tránsito, ni Drop Ship
        res = self.agente.evaluar_salida("ART-400", 20)
        self.assertEqual(res["accion"], "ESCALAMIENTO_DESABASTO")

    def test_07_integridad_referencial_item_inexistente(self) -> None:
        # ID01: artículo no registrado en el maestro
        res = self.agente.evaluar_salida("ART-999", 1)
        self.assertEqual(res["accion"], "RECHAZADO_ITEM_INEXISTENTE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
