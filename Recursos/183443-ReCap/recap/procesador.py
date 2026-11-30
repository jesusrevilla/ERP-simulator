"""Procesador de eventos Resource.*: recibe, valida, decide y registra (3.2 y 3.4).
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime, time, timezone

from . import planificador, reglas
from .modelos import Hallazgo, Turno


def ahora():
    return datetime.now(timezone.utc)


def parse_fecha_hora(texto):
    dt = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class Procesador:
    def __init__(self, repo, grafo, bitacora, horizonte_dias=7):
        self.repo = repo
        self.grafo = grafo
        self.bitacora = bitacora
        self.horizonte_dias = horizonte_dias
        self._manejadores = {
            "Resource.Created": self._creado,
            "Resource.CapacityAssigned": self._capacidad,
            "Resource.CalendarLinked": self._calendario,
            "Resource.StatusChanged": self._estado,
            "Resource.MaintenanceScheduled": self._mantenimiento,
            "Resource.AvailabilityChecked": self._disponibilidad,
            "Resource.WhereUsedQueried": self._donde_se_usa,
        }

    # ------------------------------------------------------------ entrada principal
    def procesar(self, evento: dict) -> dict:
        tipo = evento.get("eventType")
        self.bitacora.registrar_evento(evento, "entrada")
        manejador = self._manejadores.get(tipo)
        if manejador is None:
            return self._resultado(tipo, None, "ignorado", detalle="Tipo de evento no soportado como entrada")
        try:
            return manejador(evento)
        except (KeyError, ValueError, TypeError) as error:
            codigo = (evento.get("payload") or {}).get("codigo")
            return self._rechazar(evento, codigo, [Hallazgo("R00", f"Evento mal formado: {error!r}")])

    # ------------------------------------------------------------ utilidades
    @staticmethod
    def _resultado(tipo, codigo, resultado, reglas_=None, **extra):
        res = {"tipo": tipo, "recurso": codigo, "resultado": resultado,
               "reglas": list(reglas_ or []), "alternativa": None, "escalado": False}
        res.update(extra)
        return res

    @staticmethod
    def _salida(tipo, origen, campo_ts, payload):
        """Evento emitido por el agente (ValidationFailed, ConflictDetected)."""
        ahora_iso = ahora().isoformat()
        return {"eventType": tipo, "eventTimestamp": ahora_iso, campo_ts: ahora_iso,
                "payload": payload, "referencia": origen.get("id")}

    def _auditar(self, evento, entidad, entidad_id, campo, antes, despues):
        self.bitacora.auditar(evento.get("usuario", "sistema"), entidad, entidad_id, campo, antes, despues)

    def _rechazar(self, evento, codigo, hallazgos):
        tipo = evento.get("eventType")
        errores = [{"regla": h.regla, "mensaje": h.mensaje} for h in hallazgos]
        codigos = sorted({h.regla for h in hallazgos})
        self.bitacora.registrar_evento(self._salida(
            "Resource.ValidationFailed", evento, "validatedAt",
            {"codigo": codigo, "evento": tipo, "errores": errores}), "agente")
        self.bitacora.registrar_decision({
            "evento": tipo, "recurso": codigo, "decision": "rechazada", "reglas": codigos,
            "errores": errores, "alternativa": None, "escalado": False})
        return self._resultado(tipo, codigo, "rechazado", codigos, errores=errores)

    def _recurso_o_rechazo(self, evento, codigo):
        rec = self.repo.obtener_recurso(codigo) if codigo else None
        if rec is None:
            return None, self._rechazar(evento, codigo, [Hallazgo("R00", f"El recurso {codigo} no existe")])
        return rec, None

    # ------------------------------------------------------------ datos maestros (R01 a R04)
    def _creado(self, evento):
        p = evento["payload"]
        codigo = str(p.get("codigo") or "").strip()
        existe = bool(codigo) and self.repo.existe_recurso(codigo)
        errores = reglas.validar_recurso_nuevo(p, existe)
        if errores:
            return self._rechazar(evento, codigo or None, errores)
        nombre, unidad = str(p["nombre"]).strip(), str(p["unidad_medida"]).strip()
        self.repo.crear_recurso(codigo, nombre, p["tipo"], unidad)
        self.grafo.sincronizar_recurso(self.repo.obtener_recurso(codigo))
        self._auditar(evento, "recurso", codigo, "creacion", None,
                      {"nombre": nombre, "tipo": p["tipo"], "unidad_medida": unidad})
        return self._resultado(evento["eventType"], codigo, "aceptado")

    def _capacidad(self, evento):
        p = evento["payload"]
        codigo = p.get("codigo")
        rec, rechazo = self._recurso_o_rechazo(evento, codigo)
        if rechazo:
            return rechazo
        errores = reglas.validar_capacidad(p)
        if errores:
            return self._rechazar(evento, codigo, errores)
        nueva = {"capacidad_diaria": float(p["capacidad_diaria"]),
                 "unidades_simultaneas": int(p["unidades_simultaneas"]),
                 "rendimiento": float(p.get("rendimiento", 1))}
        antes = asdict(rec.capacidad) if rec.capacidad else None
        self.repo.guardar_capacidad(codigo, **nueva)
        self._auditar(evento, "recurso", codigo, "capacidad", antes, nueva)
        return self._resultado(evento["eventType"], codigo, "aceptado")

    def _calendario(self, evento):
        p = evento["payload"]
        codigo = p.get("codigo")
        rec, rechazo = self._recurso_o_rechazo(evento, codigo)
        if rechazo:
            return rechazo
        nombre = p["calendario"]
        if p.get("turnos") is not None:
            turnos = [Turno(int(t["dia_semana"]), time.fromisoformat(t["hora_inicio"]),
                            time.fromisoformat(t["hora_fin"])) for t in p["turnos"]]
            errores = reglas.validar_turnos(turnos)
            if errores:
                return self._rechazar(evento, codigo, errores)
            dias = [(date.fromisoformat(d["fecha"]), d.get("motivo")) for d in p.get("dias_no_laborales", [])]
            self.repo.guardar_calendario(nombre, turnos, dias)
        elif not self.repo.existe_calendario(nombre):
            return self._rechazar(evento, codigo, [Hallazgo("R00", f"El calendario {nombre} no existe")])
        antes = rec.calendario.nombre if rec.calendario else None
        self.repo.vincular_calendario(codigo, nombre)
        self.grafo.sincronizar_recurso(self.repo.obtener_recurso(codigo))
        self._auditar(evento, "recurso", codigo, "calendario", antes, nombre)
        return self._resultado(evento["eventType"], codigo, "aceptado")

    # ------------------------------------------------------------ estado y mantenimiento (R17)
    def _estado(self, evento):
        p = evento["payload"]
        codigo, nuevo = p.get("codigo"), p.get("estado")
        rec, rechazo = self._recurso_o_rechazo(evento, codigo)
        if rechazo:
            return rechazo
        if nuevo not in reglas.ESTADOS:
            return self._rechazar(evento, codigo, [Hallazgo("R00", f"Estado inválido: {nuevo!r}")])
        antes = rec.estado
        self.repo.cambiar_estado(codigo, nuevo)
        self.grafo.sincronizar_recurso(self.repo.obtener_recurso(codigo))
        self._auditar(evento, "recurso", codigo, "estado", antes, nuevo)
        ordenes = []
        if nuevo in ("inactivo", "mantenimiento"):
            desde = parse_fecha_hora(evento["eventTimestamp"])
            ordenes = self._impacto(evento, codigo, desde, None, f"estado {nuevo}")
        return self._resultado(evento["eventType"], codigo, "aceptado",
                               ["R17"] if ordenes else [], ordenes_afectadas=ordenes)

    def _mantenimiento(self, evento):
        p = evento["payload"]
        codigo = p.get("codigo")
        rec, rechazo = self._recurso_o_rechazo(evento, codigo)
        if rechazo:
            return rechazo
        desde = parse_fecha_hora(evento["maintenanceFrom"])
        hasta = parse_fecha_hora(evento["maintenanceTo"])
        if hasta <= desde:
            return self._rechazar(evento, codigo, [Hallazgo("R00", "maintenanceTo debe ser posterior a maintenanceFrom")])
        tipo = p.get("tipo", "preventivo")
        if tipo not in ("preventivo", "correctivo"):
            return self._rechazar(evento, codigo, [Hallazgo("R00", f"Tipo de mantenimiento inválido: {tipo!r}")])
        self.repo.programar_mantenimiento(codigo, tipo, desde, hasta)
        self.grafo.sincronizar_recurso(self.repo.obtener_recurso(codigo))
        self._auditar(evento, "recurso", codigo, "mantenimiento", None,
                      {"tipo": tipo, "desde": desde, "hasta": hasta})
        ordenes = self._impacto(evento, codigo, desde, hasta, "mantenimiento programado")
        return self._resultado(evento["eventType"], codigo, "aceptado",
                               ["R17"] if ordenes else [], ordenes_afectadas=ordenes)

    def _impacto(self, evento, codigo, desde, hasta, motivo):
        """R17: órdenes con asignaciones aprobadas afectadas por un cambio de estado o mantenimiento."""
        afectadas = self.repo.asignaciones_afectadas(codigo, desde, hasta)
        if not afectadas:
            return []
        ordenes = [a["orden_codigo"] for a in afectadas]
        rutas = sorted({u["ruta"] for u in self.grafo.donde_se_usa(codigo)})
        self.bitacora.notificar(
            "impacto", f"{codigo}: {motivo}. Órdenes afectadas: {', '.join(ordenes)}", codigo,
            {"ordenes": afectadas, "rutas": rutas})
        self.bitacora.registrar_decision({
            "evento": evento["eventType"], "recurso": codigo, "decision": "alerta_impacto",
            "reglas": ["R17"], "ordenes_afectadas": ordenes, "rutas": rutas,
            "alternativa": None, "escalado": False})
        return ordenes

    # ------------------------------------------------------------ disponibilidad (R05 a R16)
    def _disponibilidad(self, evento):
        p = evento["payload"]
        codigo = p.get("codigo")
        rec, rechazo = self._recurso_o_rechazo(evento, codigo)
        if rechazo:
            return rechazo
        inicio, fin = parse_fecha_hora(p["inicio"]), parse_fecha_hora(p["fin"])
        carga = float(p.get("carga", 1))
        if carga <= 0:
            raise ValueError("La carga debe ser positiva")
        orden, ruta = p.get("orden_codigo", "SIN-ORDEN"), p.get("ruta_codigo")
        tipo = evento["eventType"]

        motivos = reglas.evaluar_disponibilidad(rec, inicio, fin, carga)
        if not motivos:  # R12
            self.repo.crear_asignacion(codigo, orden, ruta, inicio, fin, carga, "aprobada")
            self.bitacora.registrar_decision({
                "evento": tipo, "recurso": codigo, "orden": orden, "decision": "aprobada",
                "reglas": ["R12"], "alternativa": None, "escalado": False})
            self._auditar(evento, "asignacion", codigo, "aprobada", None,
                          {"orden": orden, "inicio": inicio, "fin": fin, "carga": carga})
            return self._resultado(tipo, codigo, "aprobada", ["R12"])

        # R13: bloqueo, notificación y búsqueda de alternativa
        detalle = [{"regla": m.regla, "mensaje": m.mensaje} for m in motivos]
        disparadas = sorted({m.regla for m in motivos})
        self.repo.crear_asignacion(codigo, orden, ruta, inicio, fin, carga, "bloqueada")
        self.bitacora.registrar_evento(self._salida(
            "Resource.ConflictDetected", evento, "detectedAt",
            {"codigo": codigo, "orden": orden, "inicio": inicio.isoformat(), "fin": fin.isoformat(),
             "motivos": detalle}), "agente")
        self.bitacora.notificar(
            "bloqueo", f"{codigo} no disponible para {orden} ({', '.join(disparadas)})", codigo,
            {"motivos": detalle})

        sustitutos = [s for s in (self.repo.obtener_recurso(c) for c in self.grafo.sustitutos(codigo)) if s]
        alt = planificador.buscar_alternativa(rec, sustitutos, inicio, fin, carga, self.horizonte_dias)
        if alt:  # R14 o R15
            alt_dict = {"tipo": alt.tipo, "recurso": alt.recurso, "inicio": alt.inicio,
                        "fin": alt.fin, "regla": alt.regla}
            self.bitacora.notificar(
                "recomendacion",
                f"Se recomienda {alt.tipo} {alt.recurso} el {alt.inicio:%Y-%m-%d %H:%M} para {orden}",
                codigo, alt_dict)
            aplicadas = disparadas + ["R13", alt.regla]
        else:  # R16
            alt_dict = None
            self.bitacora.notificar(
                "escalamiento",
                f"Sin sustituto ni horario en {self.horizonte_dias} días para {codigo} ({orden}); requiere al planeador",
                codigo, {"orden": orden, "motivos": detalle})
            aplicadas = disparadas + ["R13", "R16"]

        self.bitacora.registrar_decision({
            "evento": tipo, "recurso": codigo, "orden": orden, "decision": "bloqueada",
            "reglas": aplicadas, "motivos": detalle, "alternativa": alt_dict, "escalado": alt is None})
        self._auditar(evento, "asignacion", codigo, "bloqueo", None, {"orden": orden, "reglas": disparadas})
        return self._resultado(tipo, codigo, "bloqueada", aplicadas, alternativa=alt_dict, escalado=alt is None)

    # ------------------------------------------------------------ consulta where-used
    def _donde_se_usa(self, evento):
        codigo = evento["payload"].get("codigo")
        rec, rechazo = self._recurso_o_rechazo(evento, codigo)
        if rechazo:
            return rechazo
        usos = self.grafo.donde_se_usa(codigo)
        self.bitacora.registrar_decision({
            "evento": evento["eventType"], "recurso": codigo, "decision": "consulta", "reglas": [],
            "usos": usos, "alternativa": None, "escalado": False})
        return self._resultado(evento["eventType"], codigo, "consulta", usos=usos)
