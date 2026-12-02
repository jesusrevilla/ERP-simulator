"""
Agente de Enrutamiento de Almacenes, Ubicaciones (Bin Locations) y Drop Ship
Matrícula: 182928
Issue: #410
Módulo: Inventario ERP

Este agente opera sobre un Knowledge Graph (Neo4j o respaldo local en memoria
con la misma estructura de nodos y relaciones) para decidir:
  1. En qué Bin Location o área temporal guardar una entrada de mercancía.
  2. Desde qué almacén físico surtir un pedido de venta.
  3. Cuándo enrutar un pedido sin stock físico al almacén virtual Drop Ship.
  4. Cuándo emitir alertas por capacidad llena, stock en tránsito o desabasto.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Modelos del Knowledge Graph (compatibles con grafo_almacenes.cypher)
# ---------------------------------------------------------------------------

@dataclass
class Articulo:
    item_code: str
    nombre: str
    tipo: str  # VENTA, COMPRA, INVENTARIO
    permite_dropship: bool


@dataclass
class Proveedor:
    id: str
    nombre: str
    soporta_dropship: bool
    articulos_surtidos: List[str] = field(default_factory=list)


@dataclass
class Ubicacion:
    bin_code: str
    almacen_codigo: str
    almacen_tipo: str  # FISICO, RECEPCION_TEMPORAL, TRANSITO, DROPSHIP
    zona: str
    capacidad_max: int
    stock: Dict[str, int] = field(default_factory=dict)

    @property
    def ocupado(self) -> int:
        return sum(self.stock.values())

    @property
    def disponible(self) -> int:
        return self.capacidad_max - self.ocupado


# ---------------------------------------------------------------------------
# Capa de acceso al grafo (Neo4j opcional + modo local por defecto)
# ---------------------------------------------------------------------------

class GrafoInventarioLocal:
    """Representación en memoria del mismo grafo definido en grafo_almacenes.cypher."""

    def __init__(self) -> None:
        self.articulos: Dict[str, Articulo] = {
            "ART-100": Articulo("ART-100", 'Monitor 24 pulgadas', "VENTA", True),
            "ART-200": Articulo("ART-200", 'Laptop Pro 15 pulgadas', "VENTA", True),
            "ART-300": Articulo("ART-300", "Teclado Mecánico", "INVENTARIO", False),
            "ART-400": Articulo("ART-400", "Tornillo Industrial M8", "INVENTARIO", False),
        }

        self.proveedores: List[Proveedor] = [
            Proveedor("PROV-01", "TechGlobal S.A.", True, ["ART-100", "ART-200"]),
            Proveedor("PROV-02", "Suministros Industriales MX", False, ["ART-300", "ART-400"]),
        ]

        self.ubicaciones: Dict[str, Ubicacion] = {
            "BIN-A1": Ubicacion("BIN-A1", "ALM-01", "FISICO", "General", 50, {}),
            "BIN-A2": Ubicacion("BIN-A2", "ALM-01", "FISICO", "Electrónica", 30, {"ART-100": 20}),
            "BIN-REC-01": Ubicacion("BIN-REC-01", "ALM-REC", "RECEPCION_TEMPORAL", "Recepción", 100, {}),
            "BIN-TRN-01": Ubicacion("BIN-TRN-01", "ALM-TRN", "TRANSITO", "Tránsito", 60, {"ART-300": 15}),
            "BIN-DS-01": Ubicacion("BIN-DS-01", "ALM-DS", "DROPSHIP", "Virtual", 9999, {}),
        }

    def obtener_articulo(self, item_code: str) -> Optional[Articulo]:
        return self.articulos.get(item_code)

    def buscar_ubicaciones_por_tipo(self, tipo_almacen: str) -> List[Ubicacion]:
        return sorted(
            [u for u in self.ubicaciones.values() if u.almacen_tipo == tipo_almacen],
            key=lambda u: u.disponible,
            reverse=True,
        )

    def buscar_stock_en_tipo(self, item_code: str, tipo_almacen: str) -> List[Ubicacion]:
        return sorted(
            [
                u
                for u in self.ubicaciones.values()
                if u.almacen_tipo == tipo_almacen and u.stock.get(item_code, 0) > 0
            ],
            key=lambda u: u.stock.get(item_code, 0),
            reverse=True,
        )

    def buscar_proveedor_dropship(self, item_code: str) -> Optional[Proveedor]:
        for prov in self.proveedores:
            if prov.soporta_dropship and item_code in prov.articulos_surtidos:
                return prov
        return None

    def agregar_stock(self, bin_code: str, item_code: str, cantidad: int) -> None:
        ubicacion = self.ubicaciones[bin_code]
        ubicacion.stock[item_code] = ubicacion.stock.get(item_code, 0) + cantidad

    def descontar_stock(self, bin_code: str, item_code: str, cantidad: int) -> None:
        ubicacion = self.ubicaciones[bin_code]
        ubicacion.stock[item_code] = ubicacion.stock.get(item_code, 0) - cantidad
        if ubicacion.stock[item_code] <= 0:
            ubicacion.stock.pop(item_code, None)


class ConectorNeo4j:
    """
    Conector opcional para ejecutar las consultas Cypher directamente en Neo4j.
    Se activa únicamente si existen las variables de entorno NEO4J_URI, NEO4J_USER
    y NEO4J_PASSWORD y está instalado el paquete `neo4j`.
    """

    def __init__(self, uri: str, user: str, password: str) -> None:
        from neo4j import GraphDatabase  # type: ignore

        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def consultar_stock_fisico(self, item_code: str) -> List[dict]:
        query = """
        MATCH (art:Articulo {item_code: $item_code})-[r:ALMACENADO_EN]->(u:Ubicacion)<-[:CONTIENE]-(a:Almacen {tipo: 'FISICO'})
        WHERE r.cantidad > 0
        RETURN a.codigo AS almacen, u.bin_code AS bin_code, r.cantidad AS stock
        ORDER BY r.cantidad DESC
        """
        with self.driver.session() as session:
            return [record.data() for record in session.run(query, item_code=item_code)]

    def consultar_proveedor_dropship(self, item_code: str) -> List[dict]:
        query = """
        MATCH (p:Proveedor {soporta_dropship: true})-[:SURTE]->(art:Articulo {item_code: $item_code, permite_dropship: true})
        MATCH (a:Almacen {tipo: 'DROPSHIP'})-[:CONTIENE]->(u:Ubicacion)
        RETURN p.id AS proveedor_id, p.nombre AS proveedor, a.codigo AS almacen_virtual, u.bin_code AS bin_virtual
        """
        with self.driver.session() as session:
            return [record.data() for record in session.run(query, item_code=item_code)]

    def cerrar(self) -> None:
        self.driver.close()


# ---------------------------------------------------------------------------
# Agente Inteligente basado en Reglas de Decisión
# ---------------------------------------------------------------------------

class AgenteAlmacenesDropShip:
    """Agente de Enrutamiento de Almacenes, Bin Locations y Drop Ship."""

    def __init__(self, grafo: Optional[GrafoInventarioLocal] = None) -> None:
        self.grafo = grafo or GrafoInventarioLocal()

    def evaluar_entrada(
        self,
        item_code: str,
        cantidad: int,
        usar_recepcion_temporal: bool = False,
    ) -> dict:
        """
        Decide en qué Bin Location ubicar una entrada de mercancía.
        Reglas:
          - ID01: El artículo debe existir en el Maestro de Artículos.
          - Si se solicita recepción temporal, asigna a ALM-REC si hay capacidad.
          - En otro caso, busca una Bin Location física con espacio disponible.
          - Si no hay espacio físico, emite alerta de capacidad y desvía a recepción temporal.
        """
        articulo = self.grafo.obtener_articulo(item_code)
        if not articulo:
            return {
                "accion": "RECHAZADO_ITEM_INEXISTENTE",
                "alerta": f"Integridad referencial (ID01): el artículo '{item_code}' no existe.",
            }

        if cantidad <= 0:
            return {
                "accion": "RECHAZADO_CANTIDAD_INVALIDA",
                "alerta": "La cantidad de entrada debe ser mayor a cero.",
            }

        tipo_objetivo = "RECEPCION_TEMPORAL" if usar_recepcion_temporal else "FISICO"
        for ubicacion in self.grafo.buscar_ubicaciones_por_tipo(tipo_objetivo):
            if ubicacion.disponible >= cantidad:
                self.grafo.agregar_stock(ubicacion.bin_code, item_code, cantidad)
                return {
                    "accion": "UBICADO_EN_BIN",
                    "item_code": item_code,
                    "cantidad": cantidad,
                    "almacen": ubicacion.almacen_codigo,
                    "tipo_almacen": ubicacion.almacen_tipo,
                    "bin_code": ubicacion.bin_code,
                    "capacidad_restante": ubicacion.disponible,
                    "mensaje": (
                        f"Entrada aprobada: {cantidad} u. de {articulo.nombre} "
                        f"asignadas a {ubicacion.almacen_codigo} ({ubicacion.bin_code})."
                    ),
                }

        # Respaldo: si el almacén físico está lleno, enviar a recepción temporal con alerta
        if not usar_recepcion_temporal:
            for temp in self.grafo.buscar_ubicaciones_por_tipo("RECEPCION_TEMPORAL"):
                if temp.disponible >= cantidad:
                    self.grafo.agregar_stock(temp.bin_code, item_code, cantidad)
                    return {
                        "accion": "ALERTA_CAPACIDAD_DESVIO_RECEPCION",
                        "item_code": item_code,
                        "cantidad": cantidad,
                        "almacen": temp.almacen_codigo,
                        "bin_code": temp.bin_code,
                        "alerta": (
                            "Sin capacidad suficiente en Bin Locations físicas. "
                            f"Mercancía desviada temporalmente a {temp.bin_code}."
                        ),
                    }

        return {
            "accion": "ESCALAMIENTO_SIN_CAPACIDAD",
            "item_code": item_code,
            "cantidad": cantidad,
            "alerta": "Todas las ubicaciones físicas y temporales superan su capacidad máxima.",
        }

    def evaluar_salida(self, item_code: str, cantidad: int) -> dict:
        """
        Decide cómo surtir un pedido de salida:
          Regla 1: Surtido desde Bin Location física con stock suficiente.
          Regla 2: Enrutamiento automático al almacén virtual Drop Ship si el artículo
                   y proveedor lo soportan.
          Regla 3: Alerta si el stock existe únicamente en zona de tránsito.
          Regla 4: Escalamiento por desabasto si no hay stock ni opción Drop Ship.
        """
        articulo = self.grafo.obtener_articulo(item_code)
        if not articulo:
            return {
                "accion": "RECHAZADO_ITEM_INEXISTENTE",
                "alerta": f"Integridad referencial (ID01): el artículo '{item_code}' no existe.",
            }

        if cantidad <= 0:
            return {
                "accion": "RECHAZADO_CANTIDAD_INVALIDA",
                "alerta": "La cantidad solicitada debe ser mayor a cero.",
            }

        # Regla 1: Buscar stock disponible en almacén físico
        ubicaciones_fisicas = self.grafo.buscar_stock_en_tipo(item_code, "FISICO")
        for ubicacion in ubicaciones_fisicas:
            if ubicacion.stock.get(item_code, 0) >= cantidad:
                self.grafo.descontar_stock(ubicacion.bin_code, item_code, cantidad)
                return {
                    "accion": "APROBADO_SURTIDO_FISICO",
                    "item_code": item_code,
                    "cantidad": cantidad,
                    "almacen": ubicacion.almacen_codigo,
                    "bin_code": ubicacion.bin_code,
                    "stock_restante": ubicacion.stock.get(item_code, 0),
                    "mensaje": (
                        f"Pedido aprobado desde almacén físico {ubicacion.almacen_codigo} "
                        f"({ubicacion.bin_code})."
                    ),
                }

        # Regla 2: Evaluar enrutamiento por almacén virtual Drop Ship
        if articulo.permite_dropship:
            proveedor = self.grafo.buscar_proveedor_dropship(item_code)
            ubicaciones_ds = self.grafo.buscar_ubicaciones_por_tipo("DROPSHIP")
            if proveedor and ubicaciones_ds:
                bin_ds = ubicaciones_ds[0]
                return {
                    "accion": "ENRUTADO_DROPSHIP",
                    "item_code": item_code,
                    "cantidad": cantidad,
                    "almacen": bin_ds.almacen_codigo,
                    "bin_code": bin_ds.bin_code,
                    "proveedor_id": proveedor.id,
                    "proveedor_nombre": proveedor.nombre,
                    "recomendacion": (
                        f"Sin stock físico para {articulo.nombre}. Enrutar por almacén virtual "
                        f"{bin_ds.almacen_codigo} ({bin_ds.bin_code}) para envío directo con {proveedor.nombre}"
                    ),
                }

        # Regla 3: Revisar si existe mercancía en área de tránsito
        en_transito = self.grafo.buscar_stock_en_tipo(item_code, "TRANSITO")
        if en_transito:
            ubicacion_trn = en_transito[0]
            qty_trn = ubicacion_trn.stock.get(item_code, 0)
            return {
                "accion": "ALERTA_EN_TRANSITO",
                "item_code": item_code,
                "cantidad_solicitada": cantidad,
                "cantidad_en_transito": qty_trn,
                "almacen": ubicacion_trn.almacen_codigo,
                "bin_code": ubicacion_trn.bin_code,
                "alerta": (
                    f"Sin stock físico ni Drop Ship para {articulo.nombre}, pero hay {qty_trn} u. "
                    f"en zona de tránsito ({ubicacion_trn.bin_code}). Esperar recepción."
                ),
            }

        # Regla 4: Escalamiento por desabasto total
        return {
            "accion": "ESCALAMIENTO_DESABASTO",
            "item_code": item_code,
            "cantidad": cantidad,
            "alerta": (
                f"Desabasto crítico para {articulo.nombre}: sin stock físico, sin stock en "
                "tránsito y sin proveedor Drop Ship disponible. Escalar a Compras."
            ),
        }


def ejecutar_demo() -> None:
    """Ejecuta una demostración de todos los escenarios del agente."""
    agente = AgenteAlmacenesDropShip()

    neo4j_uri = os.getenv("NEO4J_URI")
    modo = "Neo4j configurado" if neo4j_uri else "Knowledge Graph local (compatible con grafo_almacenes.cypher)"
    print("=" * 72)
    print("AGENTE DE ENRUTAMIENTO DE ALMACENES, BIN LOCATIONS Y DROP SHIP (182928)")
    print(f"Modo de ejecución: {modo}")
    print("=" * 72)

    escenarios = [
        ("1. Entrada normal a Bin Location física (ART-100, 10 u.)",
         lambda: agente.evaluar_entrada("ART-100", 10)),
        ("2. Entrada grande que supera Bin física -> desvío a Recepción Temporal (ART-100, 60 u.)",
         lambda: agente.evaluar_entrada("ART-100", 60)),
        ("3. Surtido de pedido desde almacén físico (ART-100, 5 u.)",
         lambda: agente.evaluar_salida("ART-100", 5)),
        ("4. Pedido sin stock físico con soporte Drop Ship (ART-200, 3 u.)",
         lambda: agente.evaluar_salida("ART-200", 3)),
        ("5. Pedido sin stock físico con mercancía en Tránsito (ART-300, 4 u.)",
         lambda: agente.evaluar_salida("ART-300", 4)),
        ("6. Pedido sin stock ni Drop Ship -> Escalamiento (ART-400, 20 u.)",
         lambda: agente.evaluar_salida("ART-400", 20)),
        ("7. Integridad referencial (ID01) con artículo inexistente (ART-999, 1 u.)",
         lambda: agente.evaluar_salida("ART-999", 1)),
    ]

    for titulo, accion in escenarios:
        print(f"\n>>> {titulo}")
        resultado = accion()
        for clave, valor in resultado.items():
            print(f"    {clave}: {valor}")

    print("\n" + "=" * 72)


if __name__ == "__main__":
    ejecutar_demo()
