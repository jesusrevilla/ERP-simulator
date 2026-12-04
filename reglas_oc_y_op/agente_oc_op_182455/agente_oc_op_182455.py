from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

try:
    from neo4j import GraphDatabase
    NEO4J_AVAILABLE = True
except ImportError:
    GraphDatabase = None
    NEO4J_AVAILABLE = False


class ReglaNegocioError(Exception):
    """Error lanzado cuando se incumple una regla o integridad del ERP."""


@dataclass
class MaterialERP:
    id: str
    descripcion: str
    stock_fisico: float
    stock_reservado: float = 0.0
    stock_en_transito: float = 0.0
    punto_reorden: float = 0.0
    cantidad_lote: float = 1.0

    @property
    def disponible_mrp(self) -> float:
        return self.stock_fisico - self.stock_reservado + self.stock_en_transito


@dataclass
class OrdenCompraERP:
    id: str
    proveedor_id: str
    proveedor_activo: bool
    estado: str  # Pendiente, Parcialmente Recibida, Recibida, Pagada
    recibida: bool
    items: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class OrdenProduccionERP:
    id: str
    producto_id: str
    cantidad: int
    estado: str  # Planeada, En Proceso, Completada, Cancelada
    bom_vigente: bool = True
    componentes: dict[str, float] = field(default_factory=dict)


class AgenteReglasOCOP:
    """Agente de validacion y planeacion de reglas para OC y OP."""

    ESTADOS_OC_VALIDOS = {"Pendiente", "Parcialmente Recibida", "Recibida", "Pagada"}
    ESTADOS_OP_VALIDOS = {"Planeada", "En Proceso", "Completada", "Cancelada"}

    def __init__(self, uri: str | None = None, user: str | None = None, password: str | None = None):
        self.driver = None
        self.modo_neo4j = False
        uri_val = uri or os.getenv("NEO4J_URI")
        user_val = user or os.getenv("NEO4J_USER")
        pass_val = password or os.getenv("NEO4J_PASSWORD")

        if NEO4J_AVAILABLE and uri_val and user_val and pass_val:
            try:
                self.driver = GraphDatabase.driver(uri_val, auth=(user_val, pass_val))
                self.driver.verify_connectivity()
                self.modo_neo4j = True
            except Exception:
                self.driver = None
                self.modo_neo4j = False

    def cerrar(self) -> None:
        if self.driver is not None:
            self.driver.close()

    def calcular_demanda_bruta(self, forecast: float, pedidos_reales: float) -> float:
        if forecast < 0 or pedidos_reales < 0:
            raise ReglaNegocioError("Forecast y pedidos reales deben ser mayores o iguales a cero.")
        return max(forecast, pedidos_reales)

    def calcular_demanda_neta(self, forecast: float, pedidos_reales: float, inventario_disponible: float) -> float:
        if inventario_disponible < 0:
            raise ReglaNegocioError("El inventario disponible no puede ser negativo.")
        bruta = self.calcular_demanda_bruta(forecast, pedidos_reales)
        return max(0.0, bruta - inventario_disponible)

    def explosion_bom(self, cantidad_op: int, bom: dict[str, float]) -> dict[str, float]:
        if cantidad_op <= 0:
            raise ReglaNegocioError("La cantidad de la OP debe ser mayor a cero.")
        if not bom:
            raise ReglaNegocioError("La OP requiere un BOM vigente con componentes.")
        explosion: dict[str, float] = {}
        for material_id, req_por_unidad in bom.items():
            if req_por_unidad < 0:
                raise ReglaNegocioError(f"Requerimiento negativo en BOM para {material_id}.")
            explosion[material_id] = cantidad_op * req_por_unidad
        return explosion

    def evaluar_reorden(self, material: MaterialERP) -> dict[str, Any]:
        if any(v < 0 for v in (material.stock_fisico, material.stock_reservado, material.stock_en_transito, material.punto_reorden)):
            raise ReglaNegocioError("Los valores de inventario y punto de reorden no pueden ser negativos.")

        if material.disponible_mrp < material.punto_reorden:
            faltante = material.punto_reorden - material.disponible_mrp
            return {
                "accion": "RECOMENDACION",
                "material_id": material.id,
                "sugerir_oc": True,
                "cantidad_sugerida": faltante,
                "disponible_mrp": material.disponible_mrp,
                "punto_reorden": material.punto_reorden,
            }

        return {
            "accion": "APROBACION",
            "material_id": material.id,
            "sugerir_oc": False,
            "cantidad_sugerida": 0.0,
            "disponible_mrp": material.disponible_mrp,
            "punto_reorden": material.punto_reorden,
        }

    def validar_pago_oc(self, oc: OrdenCompraERP) -> dict[str, Any]:
        if oc.estado not in self.ESTADOS_OC_VALIDOS:
            raise ReglaNegocioError(f"Estado de OC no valido: {oc.estado}")
        if not oc.proveedor_id or not oc.proveedor_activo:
            return {
                "accion": "ESCALAMIENTO",
                "oc_id": oc.id,
                "autorizado": False,
                "motivo": "Proveedor inactivo o faltante.",
            }
        for item in oc.items:
            if item.get("cantidad", 0) < 0 or item.get("precio_unitario", 0) < 0:
                raise ReglaNegocioError("Cantidad y precio unitario deben ser mayores o iguales a cero.")

        if not oc.recibida or oc.estado != "Recibida":
            return {
                "accion": "ALERTA",
                "oc_id": oc.id,
                "autorizado": False,
                "motivo": f"No se puede pagar OC en estado '{oc.estado}' sin recepcion confirmada.",
            }

        return {
            "accion": "APROBACION",
            "oc_id": oc.id,
            "autorizado": True,
            "motivo": "OC recibida y validada para pago.",
        }

    def evaluar_liberacion_op(self, op: OrdenProduccionERP, materiales: dict[str, MaterialERP]) -> dict[str, Any]:
        if op.estado not in self.ESTADOS_OP_VALIDOS:
            raise ReglaNegocioError(f"Estado de OP no valido: {op.estado}")
        if not op.bom_vigente or not op.componentes:
            return {
                "accion": "ESCALAMIENTO",
                "op_id": op.id,
                "puede_iniciar": False,
                "motivo": "La OP no cuenta con BOM vigente.",
            }

        requerimientos = self.explosion_bom(op.cantidad, op.componentes)
        faltantes: list[dict[str, Any]] = []

        for mat_id, cant_req in requerimientos.items():
            mat = materiales.get(mat_id)
            if mat is None or mat.stock_fisico < cant_req:
                faltantes.append(
                    {
                        "material_id": mat_id,
                        "requerido": cant_req,
                        "stock_fisico": mat.stock_fisico if mat else 0.0,
                    }
                )

        if faltantes:
            return {
                "accion": "ALERTA",
                "op_id": op.id,
                "puede_iniciar": False,
                "faltantes": faltantes,
                "motivo": "Stock fisico insuficiente para reservar componentes de la OP.",
            }

        for mat_id, cant_req in requerimientos.items():
            mat = materiales[mat_id]
            mat.stock_fisico -= cant_req
            mat.stock_reservado += cant_req

        op.estado = "En Proceso"
        return {
            "accion": "APROBACION",
            "op_id": op.id,
            "puede_iniciar": True,
            "estado_op": op.estado,
            "componentes_reservados": requerimientos,
        }


if __name__ == "__main__":
    agente = AgenteReglasOCOP()
    try:
        mat_cpu = MaterialERP(id="CPU-R7", descripcion="CPU Ryzen 7", stock_fisico=12, stock_reservado=2, stock_en_transito=0, punto_reorden=15)
        op_pc = OrdenProduccionERP(
            id="OP-001",
            producto_id="PC-GAMING",
            cantidad=5,
            estado="Planeada",
            bom_vigente=True,
            componentes={"CPU-R7": 1.0, "RAM-16G": 2.0},
        )
        mats = {
            "CPU-R7": mat_cpu,
            "RAM-16G": MaterialERP(id="RAM-16G", descripcion="RAM 16GB DDR5", stock_fisico=20, punto_reorden=8),
        }
        print("Reorden CPU:", agente.evaluar_reorden(mat_cpu))
        print("Liberacion OP:", agente.evaluar_liberacion_op(op_pc, mats))
        print("Demanda bruta (100 vs 40):", agente.calcular_demanda_bruta(100, 40))
    finally:
        agente.cerrar()