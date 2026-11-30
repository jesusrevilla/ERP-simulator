"""Pruebas unitarias del motor de reglas: una por regla R01 a R12."""
import sys
from datetime import date, datetime, time, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recap import reglas  # noqa: E402
from recap.modelos import Calendario, Capacidad, Intervalo, Recurso, Turno  # noqa: E402


def dt(texto):
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


def recurso_base():
    cal = Calendario("Matutino", [Turno(d, time(8), time(16)) for d in range(1, 6)], {date(2026, 12, 25)})
    return Recurso("T-01", "Prueba", "maquina", "horas", "activo", cal, Capacidad(8, 1, 1.0))


def codigos(hallazgos):
    return sorted({h.regla for h in hallazgos})


def evaluar(rec, inicio="2026-12-02T09:00:00", fin="2026-12-02T13:00:00", carga=4):
    return codigos(reglas.evaluar_disponibilidad(rec, dt(inicio), dt(fin), carga))


DATOS_OK = {"codigo": "A-1", "nombre": "Recurso A", "tipo": "maquina", "unidad_medida": "horas"}


def test_alta_valida():
    assert reglas.validar_recurso_nuevo(DATOS_OK, False) == []


def test_r01_unidad_vacia():
    assert codigos(reglas.validar_recurso_nuevo({**DATOS_OK, "unidad_medida": "  "}, False)) == ["R01"]


def test_r01_tipo_invalido():
    assert codigos(reglas.validar_recurso_nuevo({**DATOS_OK, "tipo": "robot"}, False)) == ["R01"]


def test_r04_codigo_duplicado():
    assert codigos(reglas.validar_recurso_nuevo(DATOS_OK, True)) == ["R04"]


def test_r02_capacidad_invalida():
    for datos in ({"capacidad_diaria": -1, "unidades_simultaneas": 1},
                  {"capacidad_diaria": 8, "unidades_simultaneas": 0},
                  {"capacidad_diaria": 8, "unidades_simultaneas": 1, "rendimiento": 0},
                  {"capacidad_diaria": "x", "unidades_simultaneas": 1}):
        assert codigos(reglas.validar_capacidad(datos)) == ["R02"], datos


def test_capacidad_valida():
    assert reglas.validar_capacidad({"capacidad_diaria": 0, "unidades_simultaneas": 1}) == []


def test_r03_turnos_traslapados():
    traslapados = [Turno(1, time(8), time(16)), Turno(1, time(14), time(22))]
    assert codigos(reglas.validar_turnos(traslapados)) == ["R03"]


def test_r03_turnos_contiguos_o_en_otro_dia_son_validos():
    assert reglas.validar_turnos([Turno(1, time(8), time(16)), Turno(1, time(16), time(22))]) == []
    assert reglas.validar_turnos([Turno(1, time(8), time(16)), Turno(2, time(8), time(16))]) == []


def test_r12_recurso_disponible():
    assert evaluar(recurso_base()) == []


def test_r05_inactivo():
    rec = recurso_base()
    rec.estado = "inactivo"
    assert evaluar(rec) == ["R05"]


def test_r06_en_mantenimiento():
    rec = recurso_base()
    rec.estado = "mantenimiento"
    assert evaluar(rec) == ["R06"]


def test_r07_traslape_con_mantenimiento():
    rec = recurso_base()
    rec.mantenimientos.append(Intervalo(dt("2026-12-02T12:00:00"), dt("2026-12-02T15:00:00")))
    assert evaluar(rec) == ["R07"]


def test_r07_mantenimiento_que_termina_justo_al_inicio_no_traslapa():
    rec = recurso_base()
    rec.mantenimientos.append(Intervalo(dt("2026-12-02T07:00:00"), dt("2026-12-02T09:00:00")))
    assert evaluar(rec) == []


def test_r08_dia_no_laborable():
    assert evaluar(recurso_base(), "2026-12-25T09:00:00", "2026-12-25T13:00:00") == ["R08"]


def test_r09_fuera_de_turno():
    rec = recurso_base()
    assert evaluar(rec, "2026-12-02T07:00:00", "2026-12-02T09:00:00") == ["R09"]
    assert evaluar(rec, "2026-12-02T15:00:00", "2026-12-02T17:00:00") == ["R09"]
    assert evaluar(rec, "2026-12-05T09:00:00", "2026-12-05T11:00:00") == ["R09"]  # sábado
    assert evaluar(rec, "2026-12-02T15:00:00", "2026-12-03T01:00:00") == ["R09"]  # cruza medianoche


def test_r10_capacidad_diaria_excedida():
    rec = recurso_base()
    rec.asignaciones.append(Intervalo(dt("2026-12-02T08:00:00"), dt("2026-12-02T09:00:00"), 6))
    assert evaluar(rec, carga=4) == ["R10"]


def test_r10_capacidad_exacta_es_valida():
    rec = recurso_base()
    rec.asignaciones.append(Intervalo(dt("2026-12-02T08:00:00"), dt("2026-12-02T09:00:00"), 4))
    assert evaluar(rec, carga=4) == []


def test_r10_rendimiento_reduce_la_capacidad():
    rec = recurso_base()
    rec.capacidad = Capacidad(8, 1, 0.5)
    assert evaluar(rec, carga=5) == ["R10"]


def test_r10_asignaciones_simultaneas():
    rec = recurso_base()
    rec.asignaciones.append(Intervalo(dt("2026-12-02T09:00:00"), dt("2026-12-02T10:00:00"), 1))
    assert evaluar(rec, "2026-12-02T09:30:00", "2026-12-02T10:30:00", 1) == ["R10"]


def test_r10_sin_capacidad_definida():
    rec = recurso_base()
    rec.capacidad = None
    assert evaluar(rec) == ["R10"]


def test_r11_sin_calendario():
    rec = recurso_base()
    rec.calendario = None
    assert evaluar(rec) == ["R11"]


def test_varios_motivos_a_la_vez():
    rec = recurso_base()
    rec.estado = "mantenimiento"
    assert evaluar(rec, "2026-12-05T09:00:00", "2026-12-05T11:00:00") == ["R06", "R09"]


def test_intervalo_invalido_lanza_error():
    try:
        evaluar(recurso_base(), "2026-12-02T10:00:00", "2026-12-02T10:00:00")
    except ValueError:
        return
    raise AssertionError("Debió lanzar ValueError")
