"""Agente 5 - UoM & Sourcing Parameter Resolver.

Ciclo del agente (percibir -> razonar -> actuar):
1. Percibir: lee el maestro de articulos, unidades, equivalencias, proveedores
   e Item_Vendor_Params (JSON o Neo4j).
2. Razonar:
   - Sub-agente Conversor UoM (BFS / A*) resuelve solicitudes de conversion.
   - Sub-agente Selector (MRV + Greedy) asigna proveedor y cantidad de compra.
3. Actuar: emite acciones (alertas, bloqueos, recomendaciones, aprobaciones
   automaticas y escalamientos) y, opcionalmente, las escribe en el grafo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from fractions import Fraction

from .models import Dataset
from .sourcing_selector import ItemDecision, SourcingConfig, SourcingSelector
from .uom_converter import ConversionResult, UomConverter, fmt

SEV_INFO, SEV_MEDIA, SEV_ALTA = "INFO", "MEDIA", "ALTA"


@dataclass
class AgentReport:
    run_id: str
    method: str
    rejected_conversions: list[dict] = field(default_factory=list)
    conversions: list[dict] = field(default_factory=list)
    algorithm_comparison: list[dict] = field(default_factory=list)
    sourcing: list[dict] = field(default_factory=list)
    mrv_trace: list[str] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    recommendations: list[dict] = field(default_factory=list)

    def summary(self) -> dict:
        counts: dict[str, int] = {}
        for a in self.actions:
            counts[a["type"]] = counts.get(a["type"], 0) + 1
        return counts

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "agente": "UoM & Sourcing Parameter Resolver (Agente 5)",
            "autor": "Francisco Javier Cruz Juarez - 177622",
            "metodo_conversion": self.method,
            "resumen_acciones": self.summary(),
            "equivalencias_rechazadas": self.rejected_conversions,
            "conversiones": self.conversions,
            "comparacion_bfs_vs_astar": self.algorithm_comparison,
            "abastecimiento": self.sourcing,
            "traza_mrv": self.mrv_trace,
            "acciones": self.actions,
            "recomendaciones_compra": self.recommendations,
        }


class UomSourcingAgent:
    def __init__(self, dataset: Dataset, method: str = "astar", config: SourcingConfig | None = None):
        self.ds = dataset
        self.method = method
        self.converter = UomConverter(dataset, method)
        self.selector = SourcingSelector(dataset, self.converter, config)

    # -- helpers ---------------------------------------------------------------
    @staticmethod
    def _action(report, type_, severity, message, item=None, vendor=None):
        report.actions.append(
            {"type": type_, "severity": severity, "message": message, "item": item, "vendor": vendor}
        )

    def convert(self, item: str, qty, src: str, dst: str, method: str | None = None) -> ConversionResult:
        return self.converter.convert(item, Fraction(str(qty)), src, dst, method)

    # -- ciclo principal -------------------------------------------------------
    def run(self) -> AgentReport:
        run_id = datetime.now(timezone.utc).strftime("RUN-%Y%m%dT%H%M%SZ")
        rep = AgentReport(run_id=run_id, method=self.method)

        # 0) Validacion del grafo de equivalencias (reglas R1/R2)
        for conv, why in self.converter.graph.rejected:
            rep.rejected_conversions.append(
                {"de": conv.from_uom, "a": conv.to_uom, "scope": conv.scope, "motivo": why}
            )
            self._action(
                rep, "ALERTA", SEV_MEDIA,
                f"Equivalencia {conv.from_uom}->{conv.to_uom} ({conv.scope}) rechazada: {why}",
                item=None if conv.scope == "GLOBAL" else conv.scope,
            )

        # 1) Solicitudes de conversion (transacciones de compra/venta/inventario)
        for req in self.ds.conversion_requests:
            res = self.converter.convert(req.item, req.qty, req.from_uom, req.to_uom)
            d = {"id": req.id, "contexto": req.context, **res.to_dict()}
            rep.conversions.append(d)
            if not res.ok:
                self._action(rep, "BLOQUEO", SEV_ALTA, f"{req.id}: {res.reason}", item=req.item)
            for w in res.warnings:
                self._action(rep, "ALERTA", SEV_MEDIA, f"{req.id}: {w}", item=req.item)

            bfs = self.converter.find_path(req.item, req.from_uom, req.to_uom, "bfs")
            ast = self.converter.find_path(req.item, req.from_uom, req.to_uom, "astar")
            rep.algorithm_comparison.append(
                {
                    "id": req.id,
                    "bfs_ruta": " -> ".join(bfs.units) if bfs else None,
                    "bfs_saltos": bfs.hops if bfs else None,
                    "bfs_exacta": bfs.exact if bfs else None,
                    "bfs_resultado": fmt(req.qty * bfs.factor) if bfs else None,
                    "astar_ruta": " -> ".join(ast.units) if ast else None,
                    "astar_saltos": ast.hops if ast else None,
                    "astar_exacta": ast.exact if ast else None,
                    "astar_resultado": fmt(req.qty * ast.factor) if ast else None,
                }
            )

        # 2) Seleccion de proveedor preferente y MOQ (MRV + Greedy)
        decisions, trace = self.selector.run()
        rep.mrv_trace = trace
        for dec in decisions:
            rep.sourcing.append(dec.to_dict())
            self._emit_sourcing_actions(rep, dec)
        return rep

    def _emit_sourcing_actions(self, rep: AgentReport, dec: ItemDecision) -> None:
        item = dec.item
        # Alerta si el proveedor preferente esta bloqueado o fue descartado
        for p in self.ds.params_for(item.code):
            vendor = self.ds.vendors.get(p.vendor)
            if p.preferred and vendor and not vendor.is_active:
                self._action(
                    rep, "ALERTA", SEV_ALTA if item.critical else SEV_MEDIA,
                    f"Proveedor preferente {p.vendor} ({vendor.name}) esta {vendor.status} para {item.code}; "
                    "actualizar el maestro de compras",
                    item=item.code, vendor=p.vendor,
                )

        if dec.status == "ESCALADO":
            motivos = "; ".join(f"{p.vendor}: {p.reason}" for p in dec.pruned) or "sin proveedores vinculados"
            self._action(
                rep, "ESCALAMIENTO", SEV_ALTA,
                f"{item.code}: requiere {fmt(dec.required)} {item.inventory_uom} y no hay proveedor valido "
                f"({motivos}). Escalar a Compras/Gerencia.",
                item=item.code,
            )
            return

        c = dec.chosen
        msg = (
            f"{item.code}: pedir {c.order_qty} {c.params.purchase_uom} a {c.params.vendor} ({c.vendor_name}), "
            f"LT {c.params.lead_time_days} d, entra {fmt(c.received_inventory, 2)} {item.inventory_uom} "
            f"(requerido {fmt(dec.required)}; sobrecompra {float(c.overbuy_ratio) * 100:.1f}%), "
            f"costo ${float(c.total_cost):,.2f} MXN"
        )
        if dec.status == "APROBACION_AUTOMATICA":
            self._action(rep, "APROBACION_AUTOMATICA", SEV_INFO, msg, item=item.code, vendor=c.params.vendor)
        else:
            razones = []
            if not c.params.preferred:
                razones.append("no es el proveedor preferente")
            if not c.exact_conversion:
                razones.append("conversion aproximada")
            if c.overbuy_ratio > Fraction(str(self.selector.cfg.auto_approve_max_overbuy)):
                razones.append("sobrecompra mayor al 20%")
            self._action(
                rep, "RECOMENDACION", SEV_MEDIA,
                msg + f". Requiere revision: {', '.join(razones)}",
                item=item.code, vendor=c.params.vendor,
            )
        if c.overbuy_ratio > Fraction(str(self.selector.cfg.alert_overbuy)):
            self._action(
                rep, "ALERTA", SEV_MEDIA,
                f"{item.code}: el MOQ/multiplo de {c.params.vendor} provoca sobrecompra de "
                f"{float(c.overbuy_ratio) * 100:.1f}%",
                item=item.code, vendor=c.params.vendor,
            )
        rep.recommendations.append(
            {
                "item": item.code,
                "vendor": c.params.vendor,
                "orderQty": c.order_qty,
                "purchaseUom": c.params.purchase_uom,
                "receivedQty": float(c.received_inventory),
                "overbuyPct": round(float(c.overbuy_ratio) * 100, 2),
                "heuristic": round(c.heuristic, 3),
                "status": dec.status,
            }
        )
