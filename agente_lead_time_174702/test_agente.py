import json
import os
from datetime import date
from unittest.mock import MagicMock

import agente_lead_time as ag


RUTA = os.path.join(os.path.dirname(__file__), "datos_ejemplo.json")


def cargar():
    with open(RUTA, encoding="utf-8") as f:
        return json.load(f)


def test_percentil_interpolado():
    assert ag.percentil([1, 2, 3, 4, 5], 0.5) == 3
    assert ag.percentil([10], 0.95) == 10
    assert round(ag.percentil([10, 20], 0.95), 2) == 19.5


def test_lead_time_dias():
    assert ag.lead_time_dias("2026-05-04", "2026-05-14") == 10


def test_proveedor_puntual_tiene_alta_confiabilidad():
    st = ag.estadisticas_por_componente(cargar()["historial"])
    cpu = st[("P1", "CPU")]
    assert cpu["tasa_a_tiempo"] >= 0.8 and cpu["indice_confiabilidad"] > 70


def test_proveedor_retrasado_se_alerta():
    r = ag.ejecutar(cargar())
    alertas = {(a["proveedor"], a["componente"]) for a in r["alertas_proveedor"]}
    assert ("P3", "RAM") in alertas and ("P2", "GPU") in alertas
    assert ("P1", "CPU") not in alertas


def test_fecha_segura_resta_p95_redondeado_arriba():
    assert ag.fecha_segura_pedido("2026-12-10", 10.4) == date(2026, 11, 29)


def test_probabilidad_y_riesgo():
    assert ag.probabilidad_retraso([8, 9, 10, 18], 9) == 0.5
    assert ag.probabilidad_retraso([8, 9, 10, 18], 12, dias_transcurridos=9) == 0.5
    assert ag.probabilidad_retraso([8, 9], 12, dias_transcurridos=20) == 1.0
    assert ag.nivel_riesgo(0.5) == "ALTO" and ag.nivel_riesgo(0.25) == "MEDIO" and ag.nivel_riesgo(0) == "BAJO"


def test_orden_gpu_monto_alto_pide_aprobacion_y_escala():
    r = ag.ejecutar(cargar())
    gpu = next(o for o in r["ordenes_abiertas"] if o["oc"] == "A02")
    assert gpu["riesgo"] == "ALTO"
    texto = " ".join(gpu["acciones"])
    assert "APROBACION" in texto and "ESCALAR" in texto


def test_orden_puntual_sin_acciones():
    r = ag.ejecutar(cargar())
    cpu = next(o for o in r["ordenes_abiertas"] if o["oc"] == "A01")
    assert cpu["riesgo"] == "BAJO" and cpu["acciones"] == []


def test_fecha_segura_vencida_se_marca():
    r = ag.ejecutar(cargar())
    ram = next(f for f in r["fechas_seguras"] if f["componente"] == "RAM")
    assert ram["estado"].startswith("VENCIDA")


def test_cargar_grafo_usa_la_base_indicada():
    drv = MagicMock()
    n = ag.cargar_grafo(drv, cargar(), base="afebb662")
    assert n == 21
    assert drv.execute_query.call_args.kwargs["database_"] == "afebb662"


def test_orden_ram_alto_sin_aprobacion_por_monto_bajo():
    r = ag.ejecutar(cargar())
    ram = next(o for o in r["ordenes_abiertas"] if o["oc"] == "A03")
    assert ram["riesgo"] == "ALTO"
    texto = " ".join(ram["acciones"])
    assert "APROBACION" not in texto and "adelantar" in texto and "ESCALAR" in texto
