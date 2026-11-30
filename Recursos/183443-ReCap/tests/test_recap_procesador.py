"""Repite eventos_ejemplo.json contra dobles en memoria y valida cada escenario (T01 a T19)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recap_fakes import crear_entorno, utc  # noqa: E402

RUTA_EVENTOS = Path(__file__).resolve().parents[1] / "eventos_ejemplo.json"
_CACHE = {}


def corrida():
    if not _CACHE:
        repo, grafo, bitacora, proc = crear_entorno()
        eventos = json.loads(RUTA_EVENTOS.read_text(encoding="utf-8"))
        _CACHE["res"] = {ev["id"]: proc.procesar(ev) for ev in eventos}
        _CACHE.update(repo=repo, bitacora=bitacora, proc=proc)
    return _CACHE


def res(id_evento):
    return corrida()["res"][id_evento]


def test_altas_y_validaciones_de_datos_maestros():
    assert res("E01")["resultado"] == "aceptado"
    assert (res("E02")["resultado"], res("E02")["reglas"]) == ("rechazado", ["R01"])
    assert (res("E03")["resultado"], res("E03")["reglas"]) == ("rechazado", ["R04"])
    assert (res("E04")["resultado"], res("E04")["reglas"]) == ("rechazado", ["R02"])
    assert res("E05")["resultado"] == "aceptado"
    assert (res("E06")["resultado"], res("E06")["reglas"]) == ("rechazado", ["R03"])
    assert res("E07")["resultado"] == "aceptado"


def test_t12_aprobacion():
    assert (res("E08")["resultado"], res("E08")["reglas"]) == ("aprobada", ["R12"])


def test_t10_t13_capacidad_excedida_y_sustituto():
    r = res("E09")
    assert r["resultado"] == "bloqueada" and r["reglas"] == ["R10", "R13", "R14"]
    assert (r["alternativa"]["tipo"], r["alternativa"]["recurso"]) == ("sustituto", "ENS-02")


def test_t14_siguiente_horario():
    r = res("E10")
    assert r["reglas"] == ["R10", "R13", "R15"]
    assert r["alternativa"]["tipo"] == "horario" and r["alternativa"]["inicio"] == utc("2026-12-02T08:00:00Z")


def test_t05_t06_t09_t11_escalan_al_planeador():
    casos = {"E11": ["R05", "R13", "R16"], "E12": ["R06", "R13", "R16"],
             "E15": ["R09", "R13", "R16"], "E16": ["R11", "R13", "R16"]}
    for id_evento, esperado in casos.items():
        assert res(id_evento)["reglas"] == esperado, id_evento
        assert res(id_evento)["escalado"] is True and res(id_evento)["alternativa"] is None


def test_t07_mantenimiento_programado():
    r = res("E13")
    assert r["reglas"] == ["R07", "R13", "R14"] and r["alternativa"]["recurso"] == "ENS-02"


def test_t08_dia_no_laborable_recomienda_otro_dia():
    r = res("E14")
    assert r["reglas"] == ["R08", "R13", "R15"]
    assert r["alternativa"]["inicio"] == utc("2026-12-28T08:00:00Z")


def test_t19_varios_motivos():
    assert res("E17")["reglas"] == ["R06", "R09", "R13", "R16"]


def test_t18_where_used():
    r = res("E18")
    assert r["resultado"] == "consulta" and {u["orden"] for u in r["usos"]} == {"OC-1001", "OC-1002"}


def test_t16_impacto_en_ordenes():
    assert res("E19")["ordenes_afectadas"] == ["OC-1001"] and res("E19")["reglas"] == ["R17"]
    assert res("E20")["ordenes_afectadas"] == ["OC-1002"] and res("E20")["reglas"] == ["R17"]


def test_t17_auditoria_de_cada_cambio():
    # alta, capacidad, calendario, 1 aprobada, 9 bloqueos, mantenimiento y cambio de estado
    assert len(corrida()["bitacora"].auditoria) == 15
    assert all(a["usuario"] == "planeador01" for a in corrida()["bitacora"].auditoria)


def test_notificaciones_por_tipo():
    tipos = [n["tipo"] for n in corrida()["bitacora"].notificaciones]
    assert {t: tipos.count(t) for t in set(tipos)} == {"bloqueo": 9, "recomendacion": 4, "escalamiento": 5, "impacto": 2}


def test_eventos_emitidos_por_el_agente():
    emitidos = [e["eventType"] for origen, e in corrida()["bitacora"].eventos if origen == "agente"]
    assert emitidos.count("Resource.ValidationFailed") == 4
    assert emitidos.count("Resource.ConflictDetected") == 9


def test_las_asignaciones_bloqueadas_no_consumen_capacidad():
    repo = corrida()["repo"]
    assert len([a for a in repo.asignaciones if a["estado"] == "bloqueada"]) == 9


def test_r00_recurso_inexistente_y_evento_mal_formado():
    proc = corrida()["proc"]
    r = proc.procesar({"eventType": "Resource.StatusChanged", "payload": {"codigo": "NO-EXISTE", "estado": "inactivo"}})
    assert (r["resultado"], r["reglas"]) == ("rechazado", ["R00"])
    r = proc.procesar({"eventType": "Resource.AvailabilityChecked", "payload": {"codigo": "ENS-02"}})
    assert (r["resultado"], r["reglas"]) == ("rechazado", ["R00"])
    r = proc.procesar({"eventType": "Resource.Desconocido", "payload": {}})
    assert r["resultado"] == "ignorado"
