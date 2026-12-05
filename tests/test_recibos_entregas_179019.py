import json
from importlib import import_module
from pathlib import Path
from unittest.mock import MagicMock
import pytest

mongo_mod = import_module("Recibos y las entregas.mongodb_recibos_entregas_179019")
neo4j_mod = import_module("Recibos y las entregas.neo4j_recibos_entregas_179019")
integ_mod = import_module("Recibos y las entregas.integracion_pg_neo4j_recibos_179019")


class ColeccionMemoria:
    """Doble en memoria de una colección MongoDB para ejecutar pruebas unitarias."""

    def __init__(self):
        self.docs = []

    def create_index(self, *args, **kwargs):
        return None

    def insert_one(self, doc):
        if any(d.get("folio") == doc.get("folio") for d in self.docs):
            raise ValueError(f"Folio duplicado: {doc.get('folio')}")
        self.docs.append(dict(doc))

    def find_one(self, filtro, proyeccion=None):
        for d in self.docs:
            if all(d.get(k) == v for k, v in filtro.items()):
                copia = dict(d)
                if proyeccion and proyeccion.get("_id") == 0:
                    copia.pop("_id", None)
                return copia
        return None

    def aggregate(self, pipeline):
        agrupado = {}
        for d in self.docs:
            tipo = d["tipo_operacion"]
            if tipo not in agrupado:
                agrupado[tipo] = {
                    "_id": tipo,
                    "total_documentos": 0,
                    "unidades_acumuladas": 0.0,
                    "importe_acumulado": 0.0,
                }
            agrupado[tipo]["total_documentos"] += 1
            agrupado[tipo]["unidades_acumuladas"] += d["resumen"]["total_unidades"]
            agrupado[tipo]["importe_acumulado"] += d["resumen"]["importe_total"]
        return sorted(agrupado.values(), key=lambda x: x["_id"])


class ClienteMemoria:
    def __init__(self, coleccion):
        self._db = {"recibos_entregas_docs": coleccion}

    def __getitem__(self, name):
        return self._db

    def close(self):
        return None


def test_archivos_base_recibos_entregas_179019():
    base = Path("Recibos y las entregas")
    archivos_esperados = [
        base / "datos_recibos_entregas_179019.json",
        base / "schema_recibos_entregas_179019.sql",
        base / "consultas_y_procedimientos_recibos_179019.sql",
        base / "neo4j_recibos_entregas_179019.cypher",
    ]
    for archivo in archivos_esperados:
        assert archivo.exists(), f"Falta el archivo esperado: {archivo}"
        assert archivo.stat().st_size > 0, f"El archivo está vacío: {archivo}"


def test_json_datos_recibos_entregas_179019():
    ruta_json = Path("Recibos y las entregas/datos_recibos_entregas_179019.json")
    contenido = json.loads(ruta_json.read_text(encoding="utf-8"))
    assert isinstance(contenido, list)
    assert len(contenido) == 2
    folios = {item["folio"] for item in contenido}
    assert folios == {"REC-179019-001", "ENT-179019-001"}


def test_sql_y_cypher_contienen_objetos_clave():
    schema_sql = Path("Recibos y las entregas/schema_recibos_entregas_179019.sql").read_text(encoding="utf-8")
    proc_sql = Path("Recibos y las entregas/consultas_y_procedimientos_recibos_179019.sql").read_text(encoding="utf-8")
    cypher = Path("Recibos y las entregas/neo4j_recibos_entregas_179019.cypher").read_text(encoding="utf-8")

    for tabla in ("socios_negocio", "productos_inventario", "recibos_mercancia", "entregas_mercancia", "movimientos_inventario"):
        assert tabla in schema_sql

    assert "vw_trazabilidad_recibos_entregas" in proc_sql
    assert "sp_registrar_recibo" in proc_sql
    assert "sp_registrar_entrega" in proc_sql
    assert "EMITE_RECIBO" in cypher
    assert "RECIBE_ENTREGA" in cypher


def test_registro_consulta_y_resumen_mongodb_179019():
    col = ColeccionMemoria()
    servicio = mongo_mod.MongoRecibosEntregasService(client=ClienteMemoria(col))

    recibo = servicio.registrar_documento(
        folio="REC-179019-002",
        tipo_operacion="RECIBO",
        codigo_socio="P-0001",
        nombre_socio="Proveedora Industrial del Centro",
        items=[{"sku": "SKU-1001", "cantidad": 20, "costo_unitario": 300.0}],
    )
    entrega = servicio.registrar_documento(
        folio="ENT-179019-002",
        tipo_operacion="ENTREGA",
        codigo_socio="C-0001",
        nombre_socio="Comercializadora Potosina",
        items=[{"sku": "SKU-1001", "cantidad": 5, "precio_unitario": 450.0}],
    )

    assert recibo["resumen"]["importe_total"] == 6000.0
    assert entrega["resumen"]["total_unidades"] == 5.0

    encontrado = servicio.obtener_por_folio("REC-179019-002")
    assert encontrado is not None
    assert encontrado["socio"]["codigo"] == "P-0001"

    resumen = servicio.resumen_por_tipo()
    assert len(resumen) == 2
    assert resumen[0]["_id"] == "ENTREGA"
    assert resumen[1]["_id"] == "RECIBO"


def test_validaciones_negativas_mongodb_y_neo4j():
    col = ColeccionMemoria()
    servicio_mongo = mongo_mod.MongoRecibosEntregasService(client=ClienteMemoria(col))

    with pytest.raises(ValueError):
        servicio_mongo.registrar_documento(
            folio="REC-179019-ERR1",
            tipo_operacion="OTRO",
            codigo_socio="P-0001",
            nombre_socio="Proveedora Industrial del Centro",
            items=[{"sku": "SKU-1001", "cantidad": 5, "costo_unitario": 100.0}],
        )

    with pytest.raises(ValueError):
        servicio_mongo.registrar_documento(
            folio="REC-179019-ERR2",
            tipo_operacion="RECIBO",
            codigo_socio="P-0001",
            nombre_socio="Proveedora Industrial del Centro",
            items=[{"sku": "SKU-1001", "cantidad": 0, "costo_unitario": 100.0}],
        )

    servicio_neo4j = neo4j_mod.Neo4jRecibosEntregasService.__new__(neo4j_mod.Neo4jRecibosEntregasService)
    with pytest.raises(ValueError):
        servicio_neo4j.registrar_entrega_grafo(
            folio="ENT-179019-ERR",
            codigo_cliente="C-0001",
            nombre_cliente="Comercializadora Potosina",
            sku="SKU-1001",
            nombre_producto="Sensor Óptico Industrial",
            cantidad=-3,
            precio_unitario=480.0,
        )


def test_integracion_pg_neo4j_y_consistencia():
    cursor_mock = MagicMock()
    cursor_mock.fetchone.return_value = ("SKU-1001", "Sensor Óptico Industrial", 38.0, 50.0, 12.0)
    pg_conn_mock = MagicMock()
    pg_conn_mock.cursor.return_value.__enter__.return_value = cursor_mock

    neo4j_mock = MagicMock()
    neo4j_mock.registrar_recibo_grafo.return_value = {"folio": "REC-179019-003", "sku": "SKU-1001", "cantidad": 10.0}

    integrador = integ_mod.IntegradorRecibosEntregas179019(pg_conn=pg_conn_mock, neo4j_service=neo4j_mock)

    datos_pg = integrador.obtener_trazabilidad_pg("SKU-1001")
    assert datos_pg["encontrado"] is True
    assert datos_pg["stock_actual"] == 38.0

    res_grafo = integrador.sincronizar_recibo_a_grafo(
        folio="REC-179019-003",
        codigo_proveedor="P-0001",
        nombre_proveedor="Proveedora Industrial del Centro",
        sku="SKU-1001",
        nombre_producto="Sensor Óptico Industrial",
        cantidad=10,
        costo_unitario=300.0,
    )
    assert res_grafo["folio"] == "REC-179019-003"

    assert integrador.verificar_consistencia(
        datos_pg,
        {"sku": "SKU-1001", "total_recibido": 50.0, "total_entregado": 12.0},
    ) is True
    assert integrador.verificar_consistencia(
        datos_pg,
        {"sku": "SKU-1001", "total_recibido": 45.0, "total_entregado": 12.0},
    ) is False
