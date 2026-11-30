"""Pruebas del planificador: R14 (sustituto), R15 (siguiente horario) y R16 (sin alternativa)."""
import sys
from datetime import date, datetime, time, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recap.modelos import Calendario, Capacidad, Intervalo, Recurso, Turno  # noqa: E402
from recap.planificador import buscar_alternativa  # noqa: E402


def dt(texto):
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc)


def recurso(codigo, tipo="maquina", unidad="horas", estado="activo"):
    cal = Calendario("M", [Turno(d, time(8), time(16)) for d in range(1, 6)], set())
    return Recurso(codigo, codigo, tipo, unidad, estado, cal, Capacidad(8, 1, 1.0))


INI, FIN = dt("2026-12-02T09:00:00"), dt("2026-12-02T13:00:00")


def test_elige_el_sustituto_con_menor_carga():
    original, a, b = recurso("R-0"), recurso("S-A"), recurso("S-B")
    a.asignaciones.append(Intervalo(dt("2026-12-02T14:00:00"), dt("2026-12-02T15:00:00"), 3))
    alt = buscar_alternativa(original, [a, b], INI, FIN, 2)
    assert (alt.tipo, alt.recurso, alt.regla) == ("sustituto", "S-B", "R14")


def test_ignora_sustitutos_inactivos_o_de_otro_tipo_o_unidad():
    original = recurso("R-0")
    malos = [recurso("S-1", estado="inactivo"), recurso("S-2", tipo="mano_obra"), recurso("S-3", unidad="piezas")]
    alt = buscar_alternativa(original, malos, INI, FIN, 2)
    assert (alt.tipo, alt.regla) == ("horario", "R15")


def test_recomienda_siguiente_horario_cuando_no_hay_sustituto():
    original = recurso("R-0")
    original.asignaciones.append(Intervalo(dt("2026-12-02T08:00:00"), dt("2026-12-02T16:00:00"), 8))
    alt = buscar_alternativa(original, [], INI, FIN, 4)
    assert alt.recurso == "R-0" and alt.inicio == dt("2026-12-03T09:00:00")


def test_sin_alternativa_devuelve_none_para_escalar():
    original = recurso("R-0", estado="inactivo")
    assert buscar_alternativa(original, [], INI, FIN, 2, horizonte_dias=7) is None


def test_respeta_el_horizonte():
    original = recurso("R-0")
    for dia in range(2, 5):  # ocupado el 2, 3 y 4 de diciembre
        original.asignaciones.append(
            Intervalo(dt(f"2026-12-0{dia}T08:00:00"), dt(f"2026-12-0{dia}T16:00:00"), 8))
    # El 5 y 6 caen en fin de semana (R09), así que el primer hueco es el lunes 7 (a 5 días)
    assert buscar_alternativa(original, [], INI, FIN, 4, horizonte_dias=4) is None
    alt = buscar_alternativa(original, [], INI, FIN, 4, horizonte_dias=5)
    assert alt is not None and alt.inicio == dt("2026-12-07T09:00:00")
