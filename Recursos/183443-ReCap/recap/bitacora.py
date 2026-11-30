"""Bitácora en MongoDB: eventos, decisiones, notificaciones y auditoría (3.4)."""
from __future__ import annotations

from datetime import datetime, timezone

from pymongo import ASCENDING, MongoClient

COLECCIONES = ("eventos", "decisiones", "notificaciones", "auditoria")


def _ahora():
    return datetime.now(timezone.utc)


class Bitacora:
    def __init__(self, uri, nombre_db="recap"):
        self.cliente = MongoClient(uri, serverSelectionTimeoutMS=3000)
        self.db = self.cliente[nombre_db]

    def cerrar(self):
        self.cliente.close()

    def reiniciar(self):
        self.cliente.drop_database(self.db.name)
        self.db.eventos.create_index([("eventType", ASCENDING)])
        self.db.eventos.create_index([("payload.codigo", ASCENDING), ("eventTimestamp", ASCENDING)])
        self.db.decisiones.create_index([("recurso", ASCENDING), ("creadoEn", ASCENDING)])
        self.db.notificaciones.create_index([("estado", ASCENDING), ("tipo", ASCENDING)])
        self.db.auditoria.create_index([("entidad", ASCENDING), ("entidadId", ASCENDING)])

    def registrar_evento(self, evento: dict, origen: str):
        """Guarda un evento recibido (origen 'entrada') o emitido por el agente (origen 'agente')."""
        doc = dict(evento)
        doc.update(origen=origen, recibidoEn=_ahora())
        return self.db.eventos.insert_one(doc).inserted_id

    def registrar_decision(self, decision: dict):
        doc = dict(decision)
        doc["creadoEn"] = _ahora()
        return self.db.decisiones.insert_one(doc).inserted_id

    def notificar(self, tipo, mensaje, recurso, detalle=None):
        doc = {
            "tipo": tipo, "mensaje": mensaje, "recurso": recurso, "destinatario": "planeador",
            "estado": "pendiente", "detalle": detalle, "creadoEn": _ahora(),
        }
        return self.db.notificaciones.insert_one(doc).inserted_id

    def auditar(self, usuario, entidad, entidad_id, campo, antes, despues):
        """Guarda el cambio en `auditoria` y emite el evento Resource.AuditRecorded."""
        ahora = _ahora()
        self.db.auditoria.insert_one({
            "usuario": usuario, "entidad": entidad, "entidadId": entidad_id, "campo": campo,
            "antes": antes, "despues": despues, "auditedAt": ahora,
        })
        self.registrar_evento({
            "eventType": "Resource.AuditRecorded",
            "eventTimestamp": ahora.isoformat(),
            "auditedAt": ahora.isoformat(),
            "payload": {"codigo": entidad_id, "usuario": usuario, "entidad": entidad, "campo": campo},
        }, "agente")

    def resumen(self) -> dict:
        return {nombre: self.db[nombre].count_documents({}) for nombre in COLECCIONES}

    def notificaciones_por_tipo(self) -> dict:
        filas = self.db.notificaciones.aggregate([{"$group": {"_id": "$tipo", "total": {"$sum": 1}}}])
        return {f["_id"]: f["total"] for f in sorted(filas, key=lambda f: f["_id"])}
