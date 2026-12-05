"""ItemMaster Guardian & Inventory Optimizer - Agente 2 del Maestro de Artículos (185348).

Sub-agente Supervisor de Estructuras (simbólico-lógico):
    * Model checking sobre la base de conocimiento (kb.py) para autorizar movimientos,
      órdenes de compra/producción y cambios de ciclo de vida.
    * DFS sobre la BOM (bom.py) para dependencias directas e indirectas, ciclos y explosión.
Sub-agente Optimizador de Umbrales:
    * Hill Climbing con lead time (optimizer.py) para ReorderPoint y EarlyWarningThreshold.
    * Monitoreo de existencias contra EarlyWarning / ReorderPoint / SafetyStock / cero.

Eventos (item_master_events_182239.json): EVT-402 ItemObsoletedEvent / cambio de estado,
EVT-301 BOMAttachedToItemEvent, EVT-403 ApprovedSupplierLinkedEvent. Además valida
Entradas, Salidas y Transferencias del BPMN item-master.mmd.
"""

from __future__ import annotations

import math
from dataclasses import asdict
from datetime import date, timedelta

from .bom import BomGraph
from .kb import FACT_SYMBOLS, ask
from .optimizer import hill_climb
from .repositories import AuditLog, PgRepository

VIGENTES = ("Activo", "En Desarrollo")
TRANSITIONS = {   # estado actual -> {estado nuevo: regla que lo autoriza}
    "En Desarrollo": {"Activo": "PuedeActivar"},
    "Activo": {"Suspendido": "PuedeSuspender", "Obsoleto": "PuedeObsoletar"},
    "Suspendido": {"Activo": "PuedeActivar", "Obsoleto": "PuedeObsoletar"},
    "Obsoleto": {},
}


class ItemMasterGuardian:
    def __init__(self, repo: PgRepository, audit: AuditLog | None = None, neo4j=None):
        self.repo = repo
        self.audit = audit or AuditLog()
        self.neo4j = neo4j
        self.refresh()

    def refresh(self):
        self.items = self.repo.items()
        self.bom = BomGraph(self.repo.bom_edges())

    # ------------------------------------------------------------------
    # Hechos para la base de conocimiento
    # ------------------------------------------------------------------
    def facts(self, sku: str, **context) -> dict[str, bool]:
        it = self.items[sku]
        has_bom = sku in self.bom.children
        components = self.bom.explode(sku) if has_bom else []
        users = self.bom.where_used(sku)
        f = {s: False for s in FACT_SYMBOLS}
        f.update({
            "Activo": it["status"] == "Activo", "Obsoleto": it["status"] == "Obsoleto",
            "EnDesarrollo": it["status"] == "En Desarrollo", "Suspendido": it["status"] == "Suspendido",
            "BloqueoCalidad": bool(it["quality_hold"]),
            "EsComprado": it["procurement"] == "COMPRA", "EsFabricado": it["procurement"] == "FABRICACION",
            "ProveedorAprobado": bool(it["approved_supplier"]),
            "TieneBOM": has_bom,
            "ComponentesActivos": has_bom and all(
                self.items[n.sku]["status"] == "Activo" and not self.items[n.sku]["quality_hold"] for n in components),
            "UsadoEnBOMActiva": any(self.items[n.sku]["status"] in VIGENTES for n in users),
        })
        f.update({k: bool(v) for k, v in context.items()})
        return f

    def _infer(self, action: str, sku: str, **context):
        inf = ask(action, self.facts(sku, **context))
        if not inf.consistent:
            inf.failed_conditions = ["estado del artículo inconsistente: la base de conocimiento no tiene modelo"]
        return inf

    def _inactive_components(self, sku: str) -> list[dict]:
        return [{"sku": n.sku, "estado": self.items[n.sku]["status"], "camino": " > ".join(n.path),
                 "bloqueo_calidad": bool(self.items[n.sku]["quality_hold"])}
                for n in self.bom.explode(sku)
                if self.items[n.sku]["status"] != "Activo" or self.items[n.sku]["quality_hold"]]

    # ------------------------------------------------------------------
    # Movimientos de almacén (BPMN item-master.mmd)
    # ------------------------------------------------------------------
    def validar_movimiento(self, tipo: str, sku: str, cantidad: float, origen: str | None = None,
                           destino: str | None = None, ejecutar: bool = False, usuario: str = "guardian-185348") -> dict:
        tipo = tipo.upper()
        self.refresh()
        whs = self.repo.warehouses()
        out = {"tipo": tipo, "sku": sku, "cantidad": cantidad, "origen": origen, "destino": destino}
        if sku not in self.items:
            out.update(decision="RECHAZADO", fin="Fin Rechazado", motivos=[f"{sku} no existe en Item_Master"])
            self.audit.record("InventoryMovementValidated", sku, "RECHAZADO", out)
            return out
        stock_origen = self.repo.stock_at(sku, origen) if origen else None
        ctx = {"StockSuficiente": stock_origen is not None and stock_origen >= cantidad,
               "OrigenActivo": whs.get(origen, False), "DestinoActivo": whs.get(destino, False)}
        action = {"ENTRADA": "PuedeEntrada", "SALIDA": "PuedeSalida", "TRANSFERENCIA": "PuedeTransferencia"}[tipo]
        inf = self._infer(action, sku, **ctx)
        out.update(regla=action, modelos_revisados=inf.models_checked, stock_origen_antes=stock_origen,
                   motivos=inf.failed_conditions)
        if cantidad <= 0:
            inf.allowed = False
            out["motivos"] = ["la cantidad debe ser mayor que 0"]
        if not inf.allowed:
            out.update(decision="RECHAZADO", fin="Fin Rechazado")
            if not ctx["StockSuficiente"] and tipo != "ENTRADA":
                out["regla_bpmn"] = "Cero Inventario Negativo"
        elif not ejecutar:
            out.update(decision="AUTORIZADO", fin="(sin ejecutar)")
        else:
            try:
                out["movement_id"] = self.repo.execute_movement(tipo, sku, cantidad, origen, destino, usuario)
                out.update(decision="PROCESADO", fin="Fin Procesado")
                if origen:
                    out["stock_origen_despues"] = self.repo.stock_at(sku, origen)
                if destino:
                    out["stock_destino_despues"] = self.repo.stock_at(sku, destino)
            except Exception as exc:          # la BD hizo ROLLBACK
                out.update(decision="RECHAZADO", fin="Fin Rechazado", motivos=[f"ROLLBACK: {exc}".strip()])
        self.audit.record("InventoryMovementValidated", sku, out["decision"], out)
        return out

    # ------------------------------------------------------------------
    # Órdenes de compra y producción (EVT-402: obsoletos bloqueados)
    # ------------------------------------------------------------------
    def validar_orden(self, tipo: str, sku: str, cantidad: float) -> dict:
        tipo = tipo.upper()
        self.refresh()
        action = {"COMPRA": "PuedeComprar", "PRODUCCION": "PuedeProducir"}[tipo]
        inf = self._infer(action, sku)
        out = {"tipo": tipo, "sku": sku, "cantidad": cantidad, "regla": action,
               "modelos_revisados": inf.models_checked, "motivos": inf.failed_conditions}
        if tipo == "PRODUCCION" and sku in self.bom.children:
            req = self.bom.requirements(sku, cantidad)
            out["explosion_dfs"] = {k: round(v, 4) for k, v in sorted(req.items())}
            out["faltantes"] = [{"sku": k, "requerido": v, "disponible": float(self.items[k]["stock"])}
                                for k, v in sorted(req.items()) if float(self.items[k]["stock"]) < v]
            out["componentes_no_activos"] = self._inactive_components(sku)
        if not inf.allowed:
            out["decision"] = "RECHAZADA"
        elif out.get("faltantes"):
            out["decision"] = "APROBADA_CON_FALTANTES"
        else:
            out["decision"] = "APROBADA"
        self.audit.record(f"{tipo.title()}OrderValidated", sku, out["decision"], out)
        return out

    # ------------------------------------------------------------------
    # EVT-402: ciclo de vida
    # ------------------------------------------------------------------
    def cambiar_estado(self, sku: str, nuevo: str, motivo: str, sustituto: str | None = None,
                       aplicar_sustituto: bool = False) -> dict:
        self.refresh()
        it = self.items[sku]
        actual = it["status"]
        out = {"sku": sku, "estado_actual": actual, "estado_nuevo": nuevo, "motivo": motivo}
        rule = TRANSITIONS.get(actual, {}).get(nuevo)
        if not rule:
            out.update(decision="RECHAZADO",
                       motivos=[f"Transición {actual} -> {nuevo} no permitida en el ciclo de vida"])
            self.audit.record("ItemLifecycleChangeRequested", sku, "RECHAZADO", out)
            return out

        users = self.bom.where_used(sku)
        affected = [{"sku": n.sku, "estado": self.items[n.sku]["status"], "nivel": n.depth, "camino": " < ".join(n.path)}
                    for n in users if self.items[n.sku]["status"] in VIGENTES]
        out["dependencias_dfs"] = affected
        sub_ok = False
        if sustituto:
            s = self.items.get(sustituto)
            sub_ok = bool(s and sustituto != sku and s["status"] == "Activo" and not s["quality_hold"]
                          and sustituto not in {n.sku for n in users})
            out["sustituto"] = {"sku": sustituto, "valido": sub_ok}
        inf = self._infer(rule, sku, TieneSustituto=sub_ok)
        out.update(regla=rule, modelos_revisados=inf.models_checked, motivos=inf.failed_conditions)
        if rule == "PuedeActivar" and it["procurement"] == "FABRICACION":
            out["componentes_no_activos"] = self._inactive_components(sku)

        if not inf.allowed:
            out["decision"] = "RECHAZADO"
            if affected:
                out["escalamiento"] = (f"{len(affected)} ensamble(s) vigentes dependen de {sku}: "
                                       f"{', '.join(a['sku'] for a in affected)}. Ingeniería debe definir sustituto.")
                self.repo.open_alert(sku, "DEPENDENCIA_BOM", "ALTA", out["escalamiento"])
            self.audit.record("ItemLifecycleChangeRequested", sku, "RECHAZADO", out)
            return out

        self.repo.change_status(sku, nuevo, motivo)
        out["decision"] = "APROBADO"
        out["evento"] = {"Obsoleto": "ItemObsoletedEvent", "Activo": "ItemActivatedEvent",
                         "Suspendido": "ItemSuspendedEvent"}[nuevo]
        if nuevo == "Obsoleto" and sustituto and sub_ok and aplicar_sustituto:
            direct = [p for p, _ in self.bom.parents.get(sku, []) if self.items[p]["status"] in VIGENTES]
            safe = [p for p in direct if not self.bom.would_create_cycle(p, sustituto)]
            out["boms_actualizadas"] = self.repo.replace_component(sku, sustituto, safe)
            out["boms_reemplazo"] = safe
        if nuevo in ("Obsoleto", "Suspendido"):
            out["efecto"] = "Compras, producción y salidas bloqueadas por la base de conocimiento"
        self.audit.record(out["evento"], sku, "APROBADO", out)
        self.refresh()
        return out

    # ------------------------------------------------------------------
    # EVT-301: vincular componente a la BOM
    # ------------------------------------------------------------------
    def vincular_bom(self, padre: str, componente: str, cantidad: float) -> dict:
        self.refresh()
        out = {"padre": padre, "componente": componente, "cantidad": cantidad, "motivos": []}
        for s in (padre, componente):
            if s not in self.items:
                out["motivos"].append(f"{s} no existe")
        if not out["motivos"]:
            p = self.items[padre]
            if p["procurement"] != "FABRICACION":
                out["motivos"].append(f"{padre} es de compra; solo un artículo fabricado tiene BOM")
            if p["status"] == "Obsoleto":
                out["motivos"].append(f"{padre} está Obsoleto")
            if cantidad <= 0:
                out["motivos"].append("la cantidad debe ser mayor que 0")
            inf = self._infer("PuedeUsarEnBOM", componente)
            out["modelos_revisados"] = inf.models_checked
            out["motivos"] += [f"{componente}: {m}" for m in inf.failed_conditions]
            cycle = self.bom.would_create_cycle(padre, componente)
            out["nodos_visitados_dfs"] = self.bom.visited_count
            if cycle:
                out["motivos"].append("dependencia circular: " + " -> ".join(cycle))
                out["ciclo"] = cycle
        if out["motivos"]:
            out["decision"] = "RECHAZADO"
        else:
            self.repo.insert_bom(padre, componente, cantidad)
            out["decision"] = "APROBADO"
            out["evento"] = "BOMAttachedToItemEvent"
        self.audit.record("BOMAttachedToItemEvent", padre, out["decision"], out)
        self.refresh()
        return out

    # ------------------------------------------------------------------
    # EVT-403: proveedor aprobado + recalcular punto de reorden
    # ------------------------------------------------------------------
    def vincular_proveedor(self, sku: str, proveedor: str, lead_time: int, minimo: float, aprobado: bool) -> dict:
        self.repo.upsert_supplier_link(sku, proveedor, lead_time, minimo, aprobado)
        self.refresh()
        out = {"sku": sku, "proveedor": proveedor, "lead_time": lead_time, "minimo": minimo, "aprobado": aprobado,
               "evento": "ApprovedSupplierLinkedEvent"}
        if aprobado and self.items[sku]["status"] == "Activo":
            out["reoptimizacion"] = self.optimizar_umbrales([sku])[0]
        self.audit.record("ApprovedSupplierLinkedEvent", sku, "REGISTRADO", out)
        return out

    # ------------------------------------------------------------------
    # Optimizador de umbrales (Hill Climbing)
    # ------------------------------------------------------------------
    def optimizar_umbrales(self, skus: list[str] | None = None, persistir: bool = True) -> list[dict]:
        self.refresh()
        out = []
        for sku in skus or sorted(self.items):
            it = self.items[sku]
            if it["status"] != "Activo" or it["procurement"] != "COMPRA":
                continue
            sup = self.repo.preferred_supplier(sku)
            if not sup or not sup["approved"]:
                out.append({"sku": sku, "decision": "SIN_PROVEEDOR", "detalle": "No hay proveedor aprobado"})
                continue
            demand = self.repo.daily_demand(sku)
            if sum(demand) == 0:
                out.append({"sku": sku, "decision": "SIN_CONSUMO", "detalle": "Sin salidas en 120 días"})
                continue
            climb = hill_climb(demand, float(it["reorder_point"]), float(it["safety_stock"]),
                               int(sup["lead_time"]), float(it["cost"]), float(sup["min_order_qty"]))
            row = {"sku": sku, "decision": "AJUSTADO" if climb.best.reorder_point != int(it["reorder_point"]) else "SIN_CAMBIO",
                   "lead_time": climb.lead_time, "lote_q": climb.order_qty, "dominio": climb.domain,
                   "rop_anterior": float(it["reorder_point"]), "rop_nuevo": climb.best.reorder_point,
                   "ewt_anterior": float(it["early_warning"]), "ewt_nuevo": climb.early_warning,
                   "costo_anterior": climb.start.cost, "costo_nuevo": climb.best.cost,
                   "fill_rate_anterior": climb.start.fill_rate, "fill_rate_nuevo": climb.best.fill_rate,
                   "iteraciones": climb.iterations, "trayectoria": climb.trajectory}
            if persistir:
                self.repo.save_policy(sku, climb, float(it["reorder_point"]), float(it["early_warning"]))
            out.append(row)
            self.audit.record("ReorderPointOptimized", sku, row["decision"], row)
        self.refresh()
        return out

    # ------------------------------------------------------------------
    # Monitoreo de existencias
    # ------------------------------------------------------------------
    def monitorear_stock(self) -> list[dict]:
        self.refresh()
        alerts = []
        for sku, it in sorted(self.items.items()):
            if it["status"] != "Activo":
                continue
            stock, ss = float(it["stock"]), float(it["safety_stock"])
            rop, ewt = float(it["reorder_point"]), float(it["early_warning"])
            used = any(self.items[n.sku]["status"] in VIGENTES for n in self.bom.where_used(sku))
            level = None
            if stock <= 0 and (used or rop > 0):
                level = ("CERO_CRITICO", "ALTA", "sin existencias")
            elif rop > 0 and stock <= ss:
                level = ("BAJO_SAFETY_STOCK", "ALTA", f"{stock:g} <= SafetyStock {ss:g}")
            elif rop > 0 and stock <= rop:
                level = ("PUNTO_REORDEN", "MEDIA", f"{stock:g} <= ReorderPoint {rop:g}")
            elif ewt > 0 and stock <= ewt:
                level = ("ALERTA_TEMPRANA", "BAJA", f"{stock:g} <= EarlyWarningThreshold {ewt:g}")
            keep = set()
            if level:
                sup = self.repo.preferred_supplier(sku)
                action = "Revisar abastecimiento"
                if sup and it["procurement"] == "COMPRA":
                    demand = self.repo.daily_demand(sku)
                    mean = sum(demand) / len(demand) if demand else 0
                    days_left = math.floor(stock / mean) if mean else None
                    arrival = date.today() + timedelta(days=int(sup["lead_time"]))
                    action = (f"Solicitar compra a {sup['supplier']} (lead time {sup['lead_time']} d, llegada {arrival}); "
                              + (f"cobertura actual ≈ {days_left} días" if days_left is not None else "sin consumo"))
                elif it["procurement"] == "FABRICACION":
                    action = "Programar orden de producción"
                msg = f"{level[2]}. {action}"
                self.repo.open_alert(sku, level[0], level[1], msg)
                keep.add(level[0])
                alerts.append({"sku": sku, "tipo": level[0], "severidad": level[1], "stock": stock,
                               "safety_stock": ss, "reorder_point": rop, "early_warning": ewt, "accion": msg})
            self.repo.close_alerts(sku, keep | {"DEPENDENCIA_BOM", "ESTRUCTURA", "SIN_PROVEEDOR"})
        self.audit.record("StockMonitorRun", None, "ALERTAS" if alerts else "SIN_ALERTAS", {"alertas": alerts})
        return alerts

    # ------------------------------------------------------------------
    # Auditoría de estructuras
    # ------------------------------------------------------------------
    def auditar_estructuras(self) -> dict:
        self.refresh()
        findings = {"ciclos": self.bom.cycles(), "estructuras_con_componentes_bloqueados": [],
                    "comprados_sin_proveedor": [], "verificacion_neo4j": None}
        for sku, it in sorted(self.items.items()):
            if it["status"] in VIGENTES and sku in self.bom.children:
                bad = self._inactive_components(sku)
                if bad:
                    findings["estructuras_con_componentes_bloqueados"].append({"sku": sku, "estado": it["status"],
                                                                              "componentes": bad})
                    if it["status"] == "Activo":
                        self.repo.open_alert(sku, "ESTRUCTURA", "ALTA",
                                             f"BOM activa con componentes no activos: {[b['sku'] for b in bad]}")
            if it["status"] == "Activo" and it["procurement"] == "COMPRA" and not it["approved_supplier"]:
                findings["comprados_sin_proveedor"].append(sku)
                self.repo.open_alert(sku, "SIN_PROVEEDOR", "MEDIA", "Artículo activo de compra sin proveedor aprobado")
        if self.neo4j:
            self.neo4j.load(self.items, self.repo.bom_edges())
            checks = {}
            for sku in ("MB-B650", "CPU-RYZEN-7", "PSU-650W"):
                dfs = sorted({n.sku for n in self.bom.where_used(sku)})
                checks[sku] = {"dfs": dfs, "cypher": self.neo4j.where_used(sku)}
                checks[sku]["coinciden"] = checks[sku]["dfs"] == checks[sku]["cypher"]
            findings["verificacion_neo4j"] = checks
        self.audit.record("StructureAuditRun", None,
                          "CON_HALLAZGOS" if any(findings[k] for k in ("ciclos", "estructuras_con_componentes_bloqueados",
                                                                         "comprados_sin_proveedor")) else "SIN_HALLAZGOS",
                          findings)
        return findings
