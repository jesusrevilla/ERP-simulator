#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Agente de Inteligencia Artificial - Módulo Reglas de Órdenes de Compra (OC)
y Órdenes de Producción (OP) para el Simulador ERP (TechAssembly S.A.)

Soporte a Neo4j + Cypher (Knowledge Graph)
"""

import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Opcional: conexión a Neo4j
# pip install neo4j
# ---------------------------------------------------------------------------
try:
    from neo4j import GraphDatabase
    NEO4J_DISPONIBLE = True
except ImportError:
    NEO4J_DISPONIBLE = False


@dataclass
class ResultadoValidacion:
    exito: bool
    codigo_estado: str
    mensaje: str
    tipo: str = "INFO"  # INFO, WARNING, ERROR, BLOCKER
    detalles: Dict[str, Any] = field(default_factory=dict)
    cypher: Optional[str] = None  # Query Cypher asociada a la validación


class AgenteReglasOCyOP:
    """
    Agente experto en reglas de negocio de Órdenes de Compra y Órdenes de Producción.
    Incluye motor de reglas + consultas Cypher para Neo4j.
    """

    def __init__(self, empresa: str = "TechAssembly S.A.",
                 neo4j_uri: str = None, neo4j_user: str = None, neo4j_password: str = None):
        self.empresa = empresa
        self.reglas = self._cargar_base_conocimiento()
        self.historial_eventos: List[Dict] = []
        self.driver = None

        if neo4j_uri and NEO4J_DISPONIBLE:
            try:
                self.driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
                print("[INFO] Conexión a Neo4j establecida.")
            except Exception as e:
                print(f"[WARN] No se pudo conectar a Neo4j: {e}")

    def _cargar_base_conocimiento(self) -> Dict[str, str]:
        return {
            "RN-OC-01": "Lote mínimo (MOQ) y múltiplo de empaque (MPQ).",
            "RN-OC-02": "Proveedor debe estar Activo y Homologado.",
            "RN-OC-03": "Tolerancia de recepción.",
            "RN-OC-04": "Inmutabilidad de OC con recepciones.",
            "RN-OC-05": "Horizonte fijo (alerta al comprador).",
            "RN-OP-01": "OP requiere BOM y Ruta activa.",
            "RN-OP-02": "Stock libre suficiente antes de liberar OP.",
            "RN-OP-03": "Cálculo de merma.",
            "RN-OP-04": "Prohibido inventario negativo.",
            "RN-OP-05": "Secuencia de operaciones.",
            "RN-OP-06": "Condiciones de cierre de OP.",
            "INTEGRIDAD": "Transacciones ACID y stock nunca negativo.",
            "3-WAY-MATCH": "Pago solo con OC + Recepción + Factura.",
        }

    def obtener_cypher_integridad(self) -> Dict[str, str]:
        return {
            "stock_invalido": """
                MATCH (m:Material)
                WHERE m.stock_fisico < 0 OR m.stock_reservado < 0
                   OR m.stock_reservado > m.stock_fisico
                RETURN "stock invalido" AS violacion, m.id AS nodo
            """,
            "oc_sin_proveedor_activo": """
                MATCH (oc:OrdenCompra)
                WHERE NOT EXISTS {
                    MATCH (oc)-[:SOLICITADA_A]->(:Proveedor {activo: true})
                }
                RETURN "OC sin proveedor activo" AS violacion, oc.id AS nodo
            """,
            "oc_pagada_sin_recepcion": """
                MATCH (oc:OrdenCompra)-[i:PIDE]->(:Material)
                WHERE oc.estado = "Pagada" AND i.cantidad_recibida < i.cantidad
                RETURN "pago sin recepcion" AS violacion, oc.id AS nodo
            """,
            "op_sin_bom": """
                MATCH (op:OrdenProduccion)
                WHERE NOT EXISTS {
                    MATCH (op)-[:PRODUCE]->(pt:ProductoTerminado)
                    WHERE pt.bom_vigente = true
                      AND EXISTS { MATCH (pt)-[:REQUIERE]->(:Material) }
                }
                RETURN "OP sin BOM vigente" AS violacion, op.id AS nodo
            """,
            "op_en_proceso_sin_reserva": """
                MATCH (op:OrdenProduccion)-[c:CONSUME]->(m:Material)
                WHERE op.estado = "En Proceso"
                  AND m.stock_reservado < c.cantidad_requerida
                RETURN "OP En Proceso sin reserva" AS violacion, op.id AS nodo
            """,
            "sugerir_oc_por_reorden": """
                MATCH (m:Material)
                WITH m, m.stock_fisico - m.stock_reservado + coalesce(m.stock_transito, 0) AS disponible
                WHERE disponible < m.punto_reorden
                RETURN m.id AS material, disponible, m.punto_reorden AS punto_reorden
            """,
            "explosion_bom": """
                MATCH (pt:ProductoTerminado {id: $producto_id})-[r:REQUIERE]->(m:Material)
                RETURN m.id AS material,
                       r.cantidad_requerida * $cantidad AS necesaria,
                       m.stock_fisico - m.stock_reservado AS disponible
            """
        }

    def ejecutar_cypher(self, query: str, parameters: Dict = None) -> List[Dict]:
        if not self.driver:
            return [{"info": "Sin conexión a Neo4j. Query generada pero no ejecutada."}]
        with self.driver.session() as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def validar_proveedor(self, proveedor: Dict[str, Any]) -> ResultadoValidacion:
        estatus = proveedor.get("estatus", "").upper()
        homologado = proveedor.get("homologado", False)
        cypher = self.obtener_cypher_integridad()["oc_sin_proveedor_activo"]
        if estatus in ("INACTIVO", "BLOQUEADO", "SUSPENDIDO") or not homologado:
            return ResultadoValidacion(
                False, "SUPPLIER_BLOCKED_OR_INACTIVE",
                f"RN-OC-02: Proveedor '{proveedor.get('nombre', 'N/A')}' bloqueado o inactivo.",
                "ERROR", cypher=cypher
            )
        return ResultadoValidacion(True, "SUPPLIER_VALIDATED",
                                    "RN-OC-02: Proveedor activo y homologado.", "INFO", cypher=cypher)

    def ajustar_lote_oc(self, necesidad: float, moq: float, mpq: float) -> Tuple[float, ResultadoValidacion]:
        if necesidad <= 0:
            return 0, ResultadoValidacion(False, "INVALID_QTY", "Cantidad debe ser mayor a cero.", "ERROR")
        cantidad = max(necesidad, moq)
        if mpq > 0:
            cantidad = ((cantidad + mpq - 1) // mpq) * mpq
        return cantidad, ResultadoValidacion(
            True, "LOT_SIZE_ADJUSTED",
            f"RN-OC-01: Cantidad ajustada de {necesidad} a {cantidad} (MOQ={moq}, MPQ={mpq}).",
            "INFO", {"cantidad_final": cantidad}
        )

    def validar_recepcion(self, cantidad_pedida: float, cantidad_recibida: float,
                          tolerancia_pct: float = 5.0) -> ResultadoValidacion:
        max_permitido = cantidad_pedida * (1 + tolerancia_pct / 100)
        cypher = self.obtener_cypher_integridad()["oc_pagada_sin_recepcion"]
        if cantidad_recibida > max_permitido:
            return ResultadoValidacion(
                False, "RECEIPT_TOLERANCE_EXCEEDED",
                f"RN-OC-03: Recepción rechazada. Recibido {cantidad_recibida} > máximo {max_permitido:.2f}.",
                "ERROR", cypher=cypher
            )
        return ResultadoValidacion(True, "RECEIPT_WITHIN_TOLERANCE",
                                    f"RF-08 / RN-OC-03: Recepción dentro de tolerancia.", "INFO", cypher=cypher)

    def validar_liberacion_op(self, componentes_requeridos: List[Dict],
                              inventario: Dict[str, float]) -> ResultadoValidacion:
        faltantes = []
        for comp in componentes_requeridos:
            mat = comp["material_id"]
            req = comp["cantidad"]
            disponible = inventario.get(mat, 0)
            if disponible < req:
                faltantes.append(f"{mat} (req={req}, disponible={disponible})")
        cypher = self.obtener_cypher_integridad()["op_en_proceso_sin_reserva"]
        if faltantes:
            return ResultadoValidacion(
                False, "INSUFFICIENT_STOCK",
                f"RN-OP-02: Stock insuficiente. Faltantes: {', '.join(faltantes)}.",
                "BLOCKER", cypher=cypher
            )
        return ResultadoValidacion(True, "STOCK_RESERVED",
                                    "RN-OP-02: Stock suficiente. Materiales reservados.", "INFO", cypher=cypher)

    def validar_cierre_op(self, produccion_planeada: float, produccion_real: float,
                          consumos_completos: bool, entregas_pt_completas: bool) -> ResultadoValidacion:
        if not consumos_completos or not entregas_pt_completas:
            return ResultadoValidacion(False, "OP_CLOSE_BLOCKED",
                                        "RN-OP-06: No se puede cerrar. Consumos o entregas incompletos.", "ERROR")
        return ResultadoValidacion(True, "OP_CLOSED",
                                    f"RN-OP-06: OP cerrada. Real={produccion_real} vs Planeada={produccion_planeada}.", "INFO")

    def procesar_evento(self, evento: Dict[str, Any]) -> Dict[str, Any]:
        tipo = evento.get("event_type", "").upper()
        detalles = evento.get("details", {})
        resultado = None

        if tipo in ("PO_CREATED", "OC_CREADA", "EVT-OC"):
            resultado = self.validar_proveedor(detalles.get("proveedor", {}))
        elif tipo in ("PO_RECEIVED", "RECEPCION_OC"):
            resultado = self.validar_recepcion(
                detalles.get("cantidad_pedida", 0),
                detalles.get("cantidad_recibida", 0),
                detalles.get("tolerancia_pct", 5.0)
            )
        elif tipo in ("WO_RELEASE", "OP_LIBERADA"):
            resultado = self.validar_liberacion_op(
                detalles.get("componentes", []),
                detalles.get("inventario", {})
            )
        elif tipo in ("WO_COMPLETED", "OP_CERRADA"):
            resultado = self.validar_cierre_op(
                detalles.get("planeada", 0),
                detalles.get("real", 0),
                detalles.get("consumos_completos", False),
                detalles.get("entregas_completas", False)
            )
        else:
            resultado = ResultadoValidacion(True, "EVENT_PROCESSED",
                                             f"Evento '{tipo}' registrado.", "INFO")

        evento_enriquecido = {
            **evento,
            "timestamp_procesado": datetime.now(timezone.utc).isoformat(),
            "agente": "AgenteReglasOCyOP",
            "resultado_validacion": {
                "exito": resultado.exito,
                "codigo_estado": resultado.codigo_estado,
                "tipo": resultado.tipo,
                "mensaje": resultado.mensaje,
                "cypher": resultado.cypher
            }
        }
        self.historial_eventos.append(evento_enriquecido)
        return evento_enriquecido

    def simular_flujo_mrp(self, demanda_pt: float = 100, material_id: str = "MP-CPU",
                          stock_actual: float = 40, moq: float = 50, mpq: float = 25) -> List[Dict]:
        eventos = []
        eventos.append(self.procesar_evento({
            "event_type": "FORECAST",
            "hierarchy": f"{self.empresa}/Planeacion/MRP",
            "document": "Forecast",
            "details": {"item_id": "PT-GAMING-PC", "qty": demanda_pt},
            "description": "Ingreso de pronóstico de demanda"
        }))
        necesidad = max(0, demanda_pt - stock_actual)
        cantidad_ajustada, _ = self.ajustar_lote_oc(necesidad, moq, mpq)
        eventos.append(self.procesar_evento({
            "event_type": "PO_CREATED",
            "hierarchy": f"{self.empresa}/Compras",
            "document": "Orden de Compra",
            "details": {
                "proveedor": {"nombre": "Proveedor Componentes S.A.", "estatus": "ACTIVO", "homologado": True},
                "material_id": material_id,
                "cantidad_propuesta": cantidad_ajustada
            },
            "description": "Generación de Orden de Compra desde MRP"
        }))
        return eventos

    def generar_reporte(self) -> str:
        total = len(self.historial_eventos)
        exitosos = sum(1 for e in self.historial_eventos if e["resultado_validacion"]["exito"])
        return (
            f"=== Reporte Agente Reglas OC/OP ===\n"
            f"Empresa: {self.empresa}\n"
            f"Eventos procesados: {total}\n"
            f"Exitosos: {exitosos} | Con alertas/errores: {total - exitosos}\n"
            f"Reglas cargadas: {len(self.reglas)}\n"
            f"Neo4j conectado: {self.driver is not None}\n"
        )

    def close(self):
        if self.driver:
            self.driver.close()


def demo():
    print("=" * 70)
    print("DEMO - Agente de Reglas OC/OP (con Cypher / Neo4j)")
    print("=" * 70)

    agente = AgenteReglasOCyOP()

    print("\n1. Consultas Cypher de integridad disponibles:")
    for nombre in list(agente.obtener_cypher_integridad().keys())[:4]:
        print(f"   - {nombre}")

    print("\n2. Simulación de flujo MRP → OC:")
    eventos = agente.simular_flujo_mrp(demanda_pt=120, stock_actual=30)
    for ev in eventos:
        res = ev["resultado_validacion"]
        estado = "OK" if res["exito"] else "ALERTA/ERROR"
        print(f"   [{estado}] {ev['event_type']}: {res['mensaje']}")

    print("\n3. Validaciones de ejemplo:")
    res = agente.validar_proveedor({"nombre": "Proveedor X", "estatus": "BLOQUEADO", "homologado": False})
    print(f"   Proveedor bloqueado → {res.codigo_estado}")

    res = agente.validar_recepcion(100, 120, tolerancia_pct=5)
    print(f"   Recepción fuera de tolerancia → {res.codigo_estado}")

    res = agente.validar_liberacion_op(
        [{"material_id": "MP-CPU", "cantidad": 50}],
        {"MP-CPU": 20}
    )
    print(f"   OP sin stock → {res.codigo_estado}")

    print("\n" + agente.generar_reporte())
    print("Agente listo. Incluye motor de reglas + consultas Cypher para Neo4j.")


if __name__ == "__main__":
    demo()
