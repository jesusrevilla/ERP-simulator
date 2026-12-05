import os
from datetime import datetime, timezone
from pymongo import MongoClient, ASCENDING


class MongoRecibosEntregasService:
    """Almacén documental de bitácoras y comprobantes de Recibos y Entregas (179019)."""

    def __init__(self, uri=None, db_name=None, client=None):
        self.uri = uri or os.getenv("MONGO_URI", "mongodb://localhost:27017")
        self.db_name = db_name or os.getenv("MONGO_DB", "erp_simulator_179019")
        self.client = client or MongoClient(self.uri)
        self.db = self.client[self.db_name]
        self.coleccion = self.db["recibos_entregas_docs"]
        self.coleccion.create_index([("folio", ASCENDING)], unique=True)

    def registrar_documento(
        self,
        folio,
        tipo_operacion,
        codigo_socio,
        nombre_socio,
        items,
        almacen="ALM-PRINCIPAL",
        metadatos=None,
    ):
        if tipo_operacion not in ("RECIBO", "ENTREGA"):
            raise ValueError("tipo_operacion debe ser 'RECIBO' o 'ENTREGA'.")
        if not items:
            raise ValueError("El documento debe contener al menos un ítem.")

        total_unidades = 0.0
        importe_total = 0.0
        for item in items:
            cantidad = float(item.get("cantidad", 0))
            valor_unit = float(item.get("costo_unitario", item.get("precio_unitario", 0)))
            if cantidad <= 0 or valor_unit < 0:
                raise ValueError(f"Valores inválidos en el ítem {item.get('sku')}")
            total_unidades += cantidad
            importe_total += cantidad * valor_unit

        documento = {
            "folio": folio,
            "tipo_operacion": tipo_operacion,
            "socio": {
                "codigo": codigo_socio,
                "nombre": nombre_socio,
            },
            "almacen": almacen,
            "items": items,
            "resumen": {
                "total_unidades": round(total_unidades, 2),
                "importe_total": round(importe_total, 2),
            },
            "estado": "REGISTRADO" if tipo_operacion == "RECIBO" else "REGISTRADA",
            "metadatos": metadatos or {"origen": "ERP-simulator", "matricula": "179019"},
            "fecha_registro": datetime.now(timezone.utc).isoformat(),
        }

        self.coleccion.insert_one(documento)
        documento.pop("_id", None)
        return documento

    def obtener_por_folio(self, folio):
        return self.coleccion.find_one({"folio": folio}, {"_id": 0})

    def resumen_por_tipo(self):
        pipeline = [
            {
                "$group": {
                    "_id": "$tipo_operacion",
                    "total_documentos": {"$sum": 1},
                    "unidades_acumuladas": {"$sum": "$resumen.total_unidades"},
                    "importe_acumulado": {"$sum": "$resumen.importe_total"},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        return list(self.coleccion.aggregate(pipeline))

    def close(self):
        if self.client:
            self.client.close()
