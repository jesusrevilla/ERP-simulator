"""Dobles en memoria de PostgreSQL, Neo4j y MongoDB para probar el procesador sin bases de datos."""
import sys
from datetime import date, datetime, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from recap.modelos import Calendario, Capacidad, Intervalo, Recurso, Turno  # noqa: E402
from recap.procesador import Procesador  # noqa: E402


def utc(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


class RepoFalso:
    def __init__(self):
        self.recursos = {}
        self.calendarios = {}
        self.asignaciones = []  # dicts: codigo, orden_codigo, ruta_codigo, inicio, fin, carga, estado

    def existe_recurso(self, codigo):
        return codigo in self.recursos

    def existe_calendario(self, nombre):
        return nombre in self.calendarios

    def obtener_recurso(self, codigo):
        rec = self.recursos.get(codigo)
        if rec is not None:
            rec.asignaciones = [Intervalo(a["inicio"], a["fin"], a["carga"]) for a in self.asignaciones
                                if a["codigo"] == codigo and a["estado"] == "aprobada"]
        return rec

    def crear_recurso(self, codigo, nombre, tipo, unidad_medida):
        self.recursos[codigo] = Recurso(codigo, nombre, tipo, unidad_medida)

    def guardar_capacidad(self, codigo, capacidad_diaria, unidades_simultaneas, rendimiento):
        self.recursos[codigo].capacidad = Capacidad(capacidad_diaria, unidades_simultaneas, rendimiento)

    def guardar_calendario(self, nombre, turnos, dias):
        self.calendarios[nombre] = Calendario(nombre, list(turnos), {fecha for fecha, _ in dias})

    def vincular_calendario(self, codigo, nombre):
        self.recursos[codigo].calendario = self.calendarios[nombre]

    def cambiar_estado(self, codigo, estado):
        self.recursos[codigo].estado = estado

    def programar_mantenimiento(self, codigo, tipo, desde, hasta):
        self.recursos[codigo].mantenimientos.append(Intervalo(desde, hasta))

    def crear_asignacion(self, codigo, orden, ruta, inicio, fin, carga, estado):
        self.asignaciones.append({"codigo": codigo, "orden_codigo": orden, "ruta_codigo": ruta,
                                  "inicio": inicio, "fin": fin, "carga": carga, "estado": estado})

    def asignaciones_afectadas(self, codigo, desde, hasta=None):
        return [{"orden_codigo": a["orden_codigo"], "ruta_codigo": a["ruta_codigo"],
                 "inicio": a["inicio"], "fin": a["fin"]}
                for a in self.asignaciones
                if a["codigo"] == codigo and a["estado"] == "aprobada" and a["fin"] > desde
                and (hasta is None or a["inicio"] < hasta)]


class GrafoFalso:
    def __init__(self, sustitutos, usos):
        self._sustitutos = sustitutos
        self._usos = usos
        self.sincronizados = []

    def sincronizar_recurso(self, rec):
        self.sincronizados.append(rec.codigo)

    def sustitutos(self, codigo):
        return list(self._sustitutos.get(codigo, []))

    def donde_se_usa(self, codigo):
        return list(self._usos.get(codigo, []))


class BitacoraFalsa:
    def __init__(self):
        self.eventos, self.decisiones, self.notificaciones, self.auditoria = [], [], [], []

    def registrar_evento(self, evento, origen):
        self.eventos.append((origen, evento))

    def registrar_decision(self, decision):
        self.decisiones.append(decision)

    def notificar(self, tipo, mensaje, recurso, detalle=None):
        self.notificaciones.append({"tipo": tipo, "mensaje": mensaje, "recurso": recurso})

    def auditar(self, usuario, entidad, entidad_id, campo, antes, despues):
        self.auditoria.append({"usuario": usuario, "entidad": entidad, "id": entidad_id, "campo": campo,
                               "antes": antes, "despues": despues})


def crear_entorno():
    """Replica los datos de sql/seed.sql y cypher/grafo.cypher en memoria."""
    repo = RepoFalso()
    matutino = Calendario("Matutino", [Turno(d, time(8), time(16)) for d in range(1, 6)], {date(2026, 12, 25)})
    repo.calendarios["Matutino"] = matutino

    def alta(codigo, nombre, tipo, estado, con_calendario=True):
        repo.recursos[codigo] = Recurso(codigo, nombre, tipo, "horas", estado,
                                        matutino if con_calendario else None, Capacidad(8, 1, 1.0))

    alta("ENS-01", "Ensambladora línea 1", "maquina", "activo")
    alta("ENS-02", "Ensambladora línea 2", "maquina", "activo")
    alta("SOL-01", "Soldadora 1", "maquina", "mantenimiento")
    alta("OP-01", "Operador de ensamble", "mano_obra", "activo")
    alta("PRU-01", "Banco de pruebas", "maquina", "inactivo")
    alta("INS-01", "Estación de inspección", "maquina", "activo", con_calendario=False)
    repo.recursos["ENS-01"].mantenimientos.append(
        Intervalo(utc("2026-12-03T10:00:00Z"), utc("2026-12-03T14:00:00Z")))
    repo.crear_asignacion("ENS-01", "OC-1001", "RUT-ENS", utc("2026-12-01T08:00:00Z"),
                          utc("2026-12-01T14:00:00Z"), 6, "aprobada")
    repo.crear_asignacion("OP-01", "OC-1002", "RUT-ENS", utc("2026-12-01T08:00:00Z"),
                          utc("2026-12-01T12:00:00Z"), 4, "aprobada")
    usos = {"ENS-01": [{"ruta": "RUT-ENS", "operacion": "OPE-ENSAMBLE", "orden": "OC-1001"},
                       {"ruta": "RUT-ENS", "operacion": "OPE-ENSAMBLE", "orden": "OC-1002"}],
            "OP-01": [{"ruta": "RUT-ENS", "operacion": "OPE-MONTAJE", "orden": "OC-1001"},
                      {"ruta": "RUT-ENS", "operacion": "OPE-MONTAJE", "orden": "OC-1002"}]}
    grafo = GrafoFalso({"ENS-01": ["ENS-02"], "ENS-02": ["ENS-01"]}, usos)
    bitacora = BitacoraFalsa()
    return repo, grafo, bitacora, Procesador(repo, grafo, bitacora, horizonte_dias=7)
