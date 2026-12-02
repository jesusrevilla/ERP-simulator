import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest

from agente_abc_xyz_176453 import (
    AgenteRotacionABCXYZ,
    ArticuloInventario,
)


RUTA_BASE = Path(__file__).resolve().parent
RUTA_JSON = RUTA_BASE / "eventos_abc_xyz_176453.json"
RUTA_CYPHER = RUTA_BASE / "modelo_abc_xyz_176453.cypher"


def test_clasificacion_xyz():
    assert AgenteRotacionABCXYZ.clasificar_xyz(0.10) == "X"
    assert AgenteRotacionABCXYZ.clasificar_xyz(0.25) == "X"
    assert AgenteRotacionABCXYZ.clasificar_xyz(0.35) == "Y"
    assert AgenteRotacionABCXYZ.clasificar_xyz(0.50) == "Y"
    assert AgenteRotacionABCXYZ.clasificar_xyz(0.75) == "Z"


def test_calculo_eoq_formula_wilson():
    # D = 1200, S = 500, C = 100, i = 0.20 -> sqrt((2*1200*500)/(100*0.20)) = sqrt(60000) ~= 245
    eoq = AgenteRotacionABCXYZ.calcular_eoq(1200.0, 500.0, 100.0, 0.20)
    assert eoq == 245


def test_calculo_eoq_sin_consumo_retorna_cero():
    assert AgenteRotacionABCXYZ.calcular_eoq(0.0, 500.0, 100.0, 0.20) == 0


def test_clasificacion_pareto_abc():
    agente = AgenteRotacionABCXYZ(presupuesto_maximo=1_000_000.0, capacidad_maxima=1000)
    articulos = [
        ArticuloInventario("A1", "Item Alto", 10, 1000.0, 200.0, 0.2, [10, 10, 10]),
        ArticuloInventario("B1", "Item Medio", 10, 150.0, 100.0, 0.2, [10, 10, 10]),
        ArticuloInventario("C1", "Item Bajo", 10, 20.0, 50.0, 0.2, [10, 10, 10]),
    ]
    resultados = agente.analizar_inventario(articulos)
    mapa = {r.codigo: r for r in resultados}

    assert mapa["A1"].clase_abc == "A"
    assert mapa["B1"].clase_abc == "B"
    assert mapa["C1"].clase_abc == "C"


def test_regla_sobreinventario_y_escalamiento_en_z():
    agente = AgenteRotacionABCXYZ(presupuesto_maximo=500_000.0, capacidad_maxima=500)
    art = ArticuloInventario(
        codigo="TEST-CZ",
        nombre="Accesorio Erratico",
        stock_actual=150,
        costo_unitario=100.0,
        costo_orden=120.0,
        tasa_mantenimiento_anual=0.15,
        consumos_mensuales=[2, 30, 3, 40, 2, 13],
        politica_actual="Compra por Lote Grande",
    )
    resultados = agente.analizar_inventario([art])
    res = resultados[0]

    assert res.patron_xyz == "Z"
    assert res.estado_cobertura == "SOBREINVENTARIO"
    assert res.decision == "ESCALAMIENTO"
    assert any("ALERTA_SOBRECOBERTURA" in a for a in res.alertas)


def test_regla_aprobacion_cuadrante_ax_optimo():
    agente = AgenteRotacionABCXYZ(presupuesto_maximo=1_000_000.0, capacidad_maxima=500)
    art = ArticuloInventario(
        codigo="TEST-AX",
        nombre="Componente Estable",
        stock_actual=24,
        costo_unitario=5000.0,
        costo_orden=500.0,
        tasa_mantenimiento_anual=0.20,
        consumos_mensuales=[30, 30, 30, 30, 30, 30],
        politica_actual="Revision Continua EOQ",
    )
    res = agente.analizar_inventario([art])[0]

    assert res.cuadrante == "AX"
    assert res.estado_cobertura == "OPTIMO"
    assert res.decision == "APROBACION"


def test_carga_y_planeacion_desde_json():
    agente, articulos = AgenteRotacionABCXYZ.desde_json(RUTA_JSON)
    assert len(articulos) == 8

    resultados = agente.analizar_inventario(articulos)
    plan = agente.planificar_lotes_presupuesto(resultados)

    assert plan.cumple_restricciones is True
    assert plan.capital_proyectado <= agente.presupuesto_maximo
    assert plan.unidades_proyectadas <= agente.capacidad_maxima
    # Los articulos con sobreinventario deben proponer lote 0
    assert plan.lotes_propuestos["RAM001"] == 0
    assert plan.lotes_propuestos["PSU001"] == 0
    assert plan.lotes_propuestos["PASTA001"] == 0
    # El articulo critico con cobertura baja conserva su lote EOQ completo
    assert plan.lotes_propuestos["CPU001"] > 0


def test_archivo_cypher_contiene_nodos_y_consultas():
    contenido = RUTA_CYPHER.read_text(encoding="utf-8")
    assert "MERGE" in contenido
    assert "ProductoEnsamble" in contenido
    assert "CategoriaABC" in contenido
    assert "PatronXYZ" in contenido
    assert "RETURN" in contenido


def test_integracion_neo4j_si_esta_disponible():
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password")

    try:
        from neo4j import GraphDatabase

        with GraphDatabase.driver(uri, auth=(user, password)) as driver:
            driver.verify_connectivity()
    except Exception:
        pytest.skip("Servicio Neo4j no activo en el entorno actual")

    agente, articulos = AgenteRotacionABCXYZ.desde_json(RUTA_JSON)
    resultados = agente.analizar_inventario(articulos)
    conectado, registros = agente.sincronizar_neo4j(resultados)

    assert conectado is True
    assert len(registros) == len(articulos)
