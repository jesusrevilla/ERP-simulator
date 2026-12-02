import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agente_valuacion_178991 import AgenteValuacionInventario, AsientoContable


class TestAgenteValuacionInventario(unittest.TestCase):
    def setUp(self):
        self.agente = AgenteValuacionInventario()

    def test_01_salida_fifo_consume_capas_por_antiguedad(self):
        # en ALM-CENTRAL hay 4 piezas a 10400 y 8 piezas a 11050
        res = self.agente.registrar_salida("GPU-RTX-4070", "ALM-CENTRAL", "2026-12-01", 6)
        self.assertTrue(res["aprobado"])
        self.assertEqual(res["metodo"], "FIFO")
        # 4 * 10400 + 2 * 11050 = 41600 + 22100 = 63700
        self.assertEqual(res["costo_total"], 63700.0)
        self.assertEqual(res["capas_consumidas"], [("CAPA-GPU-01", 4, 10400.0), ("CAPA-GPU-02", 2, 11050.0)])
        self.assertEqual(res["stock_restante_almacen"], 6)

    def test_02_entrada_recalcula_promedio_movil_y_alerta_sobrecosto(self):
        # stock inicial SSD = 30 con promedio 1410; entran 10 a 1620 -> nuevo promedio = 1462.5
        ent = self.agente.registrar_entrada("SSD-NVME-1TB", "ALM-CENTRAL", "2026-12-01", 10, 1620.0, "PROV-02")
        self.assertTrue(ent["aprobado"])
        self.assertEqual(ent["nuevo_costo_promedio"], 1462.5)
        self.assertIsNotNone(ent["alerta"])

        sal = self.agente.registrar_salida("SSD-NVME-1TB", "ALM-CENTRAL", "2026-12-01", 4)
        self.assertTrue(sal["aprobado"])
        self.assertEqual(sal["costo_total"], 5850.0)

    def test_03_bloquea_edicion_directa_y_aplica_reversion_inmutable_rn03(self):
        sal = self.agente.registrar_salida("GPU-RTX-4070", "ALM-CENTRAL", "2026-12-01", 5)
        folio = sal["folio"]
        self.assertEqual(self.agente.stock_disponible("GPU-RTX-4070", "ALM-CENTRAL"), 7)

        intento = self.agente.modificar_movimiento_directo(folio, 1)
        self.assertFalse(intento["aprobado"])
        self.assertEqual(intento["estado"], "BLOQUEADO_RN03")

        rev = self.agente.revertir_movimiento(folio, "2026-12-01", "Error en captura de orden")
        self.assertTrue(rev["aprobado"])
        self.assertEqual(rev["estado"], "REVERTIDO_CON_DOCUMENTO")
        # el movimiento original sigue existiendo en el historial pero marcado como REVERTIDO
        self.assertIn(folio, self.agente.movimientos)
        self.assertEqual(self.agente.movimientos[folio].estado, "REVERTIDO")
        self.assertEqual(self.agente.stock_disponible("GPU-RTX-4070", "ALM-CENTRAL"), 12)

    def test_04_rechaza_articulo_inexistente_inactivo_y_stock_negativo_id01(self):
        r_no_existe = self.agente.registrar_salida("SKU-FANTASMA", "ALM-CENTRAL", "2026-12-01", 1)
        self.assertFalse(r_no_existe["aprobado"])
        self.assertIn("RECHAZADO_ID01", r_no_existe["mensaje"])

        r_inactivo = self.agente.registrar_entrada("PSU-600W-OLD", "ALM-CENTRAL", "2026-12-01", 5, 950.0)
        self.assertFalse(r_inactivo["aprobado"])
        self.assertIn("Inactivo", r_inactivo["mensaje"])

        r_sin_stock = self.agente.registrar_salida("GPU-RTX-4070", "ALM-CENTRAL", "2026-12-01", 50)
        self.assertFalse(r_sin_stock["aprobado"])
        self.assertEqual(r_sin_stock["estado"], "RECHAZADO_SIN_STOCK")

    def test_05_rollback_si_poliza_contable_esta_descuadrada_id03(self):
        stock_antes = self.agente.stock_disponible("RAM-DDR5-16G", "ALM-CENTRAL")
        poliza_erronea = AsientoContable("POL-9999", "5100-CostoVentas", "1150-Inventario", 2360.0, 2000.0)
        res = self.agente.registrar_salida("RAM-DDR5-16G", "ALM-CENTRAL", "2026-12-01", 2, poliza_externa=poliza_erronea)
        self.assertFalse(res["aprobado"])
        self.assertEqual(res["estado"], "ROLLBACK_ID03")
        # el stock no debe haberse descontado tras el rollback
        self.assertEqual(self.agente.stock_disponible("RAM-DDR5-16G", "ALM-CENTRAL"), stock_antes)

    def test_06_conciliacion_conteo_fisico_aplica_o_escala_segun_tolerancia(self):
        # RAM tiene 24 en ALM-CENTRAL; conteo de 23 es 4.17% (<= 5%), aplica ajuste automatico
        aj_ok = self.agente.conciliar_conteo_fisico("RAM-DDR5-16G", "ALM-CENTRAL", 23, "2026-12-01")
        self.assertTrue(aj_ok["aprobado"])
        self.assertEqual(aj_ok["estado"], "AJUSTE_APLICADO")
        self.assertEqual(self.agente.stock_disponible("RAM-DDR5-16G", "ALM-CENTRAL"), 23)

        # GPU tiene 12 en ALM-CENTRAL; conteo de 8 es 33.33% (> 5%), escala sin descontar stock
        aj_esc = self.agente.conciliar_conteo_fisico("GPU-RTX-4070", "ALM-CENTRAL", 8, "2026-12-01")
        self.assertFalse(aj_esc["aprobado"])
        self.assertEqual(aj_esc["estado"], "ESCALADO_SUPERVISION")
        self.assertEqual(len(aj_esc["plan_propuesto"]), 1)
        self.assertEqual(self.agente.stock_disponible("GPU-RTX-4070", "ALM-CENTRAL"), 12)

    def test_07_archivo_cypher_contiene_modelo_y_consultas(self):
        ruta_cypher = Path(__file__).with_name("modelo_valuacion_178991.cypher")
        self.assertTrue(ruta_cypher.exists())
        contenido = ruta_cypher.read_text(encoding="utf-8")
        self.assertIn("CapaCosto", contenido)
        self.assertIn("DocumentoReversion", contenido)
        self.assertIn("AsientoContable", contenido)

        # si neo4j esta levantado en el entorno (ej. github actions) validamos tambien las consultas reales
        res_neo = self.agente.consultar_resumen_neo4j()
        if res_neo is not None:
            self.assertTrue(res_neo["conectado"])
            self.assertEqual(len(res_neo["capas_gpu"]), 3)
            self.assertEqual(len(res_neo["descuadres_detectados"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
