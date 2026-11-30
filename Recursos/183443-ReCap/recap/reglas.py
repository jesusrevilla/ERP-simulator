"""Motor de reglas (sistema experto) de ReCap: reglas R01 a R12.

No accede a bases de datos, por eso se puede probar de forma aislada.
Supuestos de diseño:
  - Los turnos se interpretan en UTC, igual que los timestamps de los eventos.
  - Una asignación debe caber completa en un turno de un solo día.
  - La carga se mide en la unidad de medida del recurso (por ejemplo, horas).
  - Capacidad efectiva diaria = capacidad_diaria * rendimiento.
"""
from __future__ import annotations

from datetime import timedelta

from .modelos import Hallazgo

TIPOS_RECURSO = ("maquina", "mano_obra", "otro")
ESTADOS = ("activo", "inactivo", "mantenimiento")
EPSILON = 1e-9

def _numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None

def validar_recurso_nuevo(datos: dict, existe: bool) -> list:
    """R01: datos obligatorios (incluida la unidad de medida). R04: código duplicado."""
    h = []
    codigo = str(datos.get("codigo") or "").strip()
    if not codigo:
        h.append(Hallazgo("R01", "El código del recurso está vacío"))
    if not str(datos.get("nombre") or "").strip():
        h.append(Hallazgo("R01", "El nombre del recurso está vacío"))
    if datos.get("tipo") not in TIPOS_RECURSO:
        h.append(Hallazgo("R01", f"Tipo de recurso inválido: {datos.get('tipo')!r}"))
    if not str(datos.get("unidad_medida") or "").strip():
        h.append(Hallazgo("R01", "La unidad de medida está vacía"))
    if codigo and existe:
        h.append(Hallazgo("R04", f"El código {codigo} ya existe"))
    return h


def validar_capacidad(datos: dict) -> list:
    """R02: capacidad negativa, unidades simultáneas menores a 1 o rendimiento no positivo."""
    h = []
    capacidad = _numero(datos.get("capacidad_diaria"))
    simultaneas = _numero(datos.get("unidades_simultaneas"))
    rendimiento = _numero(datos.get("rendimiento", 1))
    if capacidad is None or capacidad < 0:
        h.append(Hallazgo("R02", "La capacidad diaria es negativa o no es un número"))
    if simultaneas is None or simultaneas < 1:
        h.append(Hallazgo("R02", "Las unidades simultáneas deben ser al menos 1"))
    if rendimiento is None or rendimiento <= 0:
        h.append(Hallazgo("R02", "El rendimiento debe ser mayor a 0"))
    return h


def validar_turnos(turnos: list) -> list:
    """R03: turnos traslapados (o inválidos) dentro de un mismo calendario."""
    h = []
    por_dia = {}
    for t in turnos:
        if not 1 <= t.dia_semana <= 7:
            h.append(Hallazgo("R03", f"Día de la semana inválido: {t.dia_semana}"))
        if t.hora_fin <= t.hora_inicio:
            h.append(Hallazgo("R03", f"Turno con fin anterior al inicio el día {t.dia_semana}"))
        por_dia.setdefault(t.dia_semana, []).append(t)
    for dia, lista in por_dia.items():
        lista = sorted(lista, key=lambda t: t.hora_inicio)
        for a, b in zip(lista, lista[1:]):
            if b.hora_inicio < a.hora_fin:
                h.append(Hallazgo(
                    "R03",
                    f"Turnos traslapados el día {dia}: {a.hora_inicio:%H:%M}-{a.hora_fin:%H:%M} "
                    f"y {b.hora_inicio:%H:%M}-{b.hora_fin:%H:%M}"))
    return h

def _traslapa(ini_a, fin_a, ini_b, fin_b) -> bool:
    return ini_a < fin_b and ini_b < fin_a


def carga_del_dia(recurso, dia) -> float:
    return sum(a.carga for a in recurso.asignaciones if a.inicio.date() == dia)


def _dias_cubiertos(inicio, fin):
    ultimo = (fin - timedelta(microseconds=1)).date()
    dia = inicio.date()
    while dia <= ultimo:
        yield dia
        dia += timedelta(days=1)


def _cabe_en_turno(calendario, inicio, fin) -> bool:
    if inicio.date() != fin.date():
        return False
    for t in calendario.turnos:
        if t.dia_semana == inicio.isoweekday() and t.hora_inicio <= inicio.time() and fin.time() <= t.hora_fin:
            return True
    return False


def evaluar_disponibilidad(recurso, inicio, fin, carga) -> list:
    """R05 a R11. Devuelve los hallazgos que impiden la asignación.

    Lista vacía = recurso disponible (R12). Si no está vacía se aplica R13 (bloqueo).
    """
    if fin <= inicio:
        raise ValueError("El fin debe ser posterior al inicio")
    h = []
    if recurso.estado == "inactivo":
        h.append(Hallazgo("R05", f"{recurso.codigo} está inactivo"))
    if recurso.estado == "mantenimiento":
        h.append(Hallazgo("R06", f"{recurso.codigo} está en mantenimiento"))
    for m in recurso.mantenimientos:
        if _traslapa(inicio, fin, m.inicio, m.fin):
            h.append(Hallazgo(
                "R07",
                f"El horario se traslapa con un mantenimiento ({m.inicio:%Y-%m-%d %H:%M} a {m.fin:%Y-%m-%d %H:%M})"))
            break
    cal = recurso.calendario
    if cal is None:
        h.append(Hallazgo("R11", f"{recurso.codigo} no tiene calendario ligado"))
    else:
        if any(d in cal.dias_no_laborales for d in _dias_cubiertos(inicio, fin)):
            h.append(Hallazgo("R08", "El horario cae en un día no laborable"))
        if not _cabe_en_turno(cal, inicio, fin):
            h.append(Hallazgo("R09", "El horario queda fuera de los turnos del calendario"))
    cap = recurso.capacidad
    if cap is None:
        h.append(Hallazgo("R10", f"{recurso.codigo} no tiene capacidad definida"))
    else:
        efectiva = cap.capacidad_diaria * cap.rendimiento
        usada = carga_del_dia(recurso, inicio.date())
        if usada + carga > efectiva + EPSILON:
            h.append(Hallazgo("R10", f"Capacidad diaria excedida: {usada + carga:g} de {efectiva:g}"))
        simultaneas = sum(1 for a in recurso.asignaciones if _traslapa(inicio, fin, a.inicio, a.fin))
        if simultaneas + 1 > cap.unidades_simultaneas:
            h.append(Hallazgo("R10", f"Se excede el límite de {cap.unidades_simultaneas} asignación(es) simultánea(s)"))
    return h
