"""
Agente 2: ItemMaster Guardian & Inventory Optimizer
Matrícula: 185003
"""

from dataclasses import dataclass
import os
from typing import Dict, List, Tuple, Set


@dataclass
class ItemSKU:
    sku: str
    nombre: str
    estado: str  # "Activo", "Obsoleto", "Bloqueado"
    stock_actual: int
    safety_stock: int
    umbral_alerta_temprana: int  # Propuesta de mejora al esquema JSON (EarlyWarningThreshold)
    lead_time_dias: int
    consumo_diario: int


class ItemMasterGuardian:
    def __init__(self):
        # Catálogo maestro inicial (Item Master) con la propiedad UmbralAlertaTemprana
        self.catalogo: Dict[str, ItemSKU] = {
            "GAMING-PC-01": ItemSKU("GAMING-PC-01", "Gaming PC High-End", "Activo", 12, 5, 10, 3, 2),
            "MB-B650": ItemSKU("MB-B650", "Motherboard B650", "Activo", 18, 10, 15, 5, 3),
            "CPU-RYZEN-7": ItemSKU("CPU-RYZEN-7", "CPU Ryzen 7", "Activo", 11, 8, 14, 7, 2),
            "RAM-16GB-DDR5": ItemSKU("RAM-16GB-DDR5", "RAM 16GB DDR5", "Activo", 25, 10, 18, 4, 4),
            "SSD-1TB-NVME": ItemSKU("SSD-1TB-NVME", "SSD 1TB NVMe", "Activo", 9, 8, 12, 6, 2),
            "PSU-750W": ItemSKU("PSU-750W", "Power Supply 750W", "Obsoleto", 4, 5, 10, 8, 1),
            "GPU-RTX": ItemSKU("GPU-RTX", "Graphics Card RTX", "Bloqueado", 2, 5, 10, 10, 1),
        }

        # Estructura de dependencias (BOM): Padre -> Lista de componentes hijos
        self.grafo_bom: Dict[str, List[str]] = {
            "GAMING-PC-01": ["MB-B650", "PSU-750W", "GPU-RTX"],
            "MB-B650": ["CPU-RYZEN-7", "RAM-16GB-DDR5", "SSD-1TB-NVME"],
            "CPU-RYZEN-7": [],
            "RAM-16GB-DDR5": [],
            "SSD-1TB-NVME": [],
            "PSU-750W": [],
            "GPU-RTX": [],
        }

    def mostrar_resumen_catalogo(self):
        print("=" * 70)
        print(" ITEMMASTER GUARDIAN & INVENTORY OPTIMIZER (Matrícula: 185003)")
        print("=" * 70)
        print(f"{'SKU':<15} | {'Estado':<10} | {'Stock':<6} | {'Safety':<6} | {'UmbralAlerta':<12}")
        print("-" * 70)
        for item in self.catalogo.values():
            print(
                f"{item.sku:<15} | {item.estado:<10} | {item.stock_actual:<6} | "
                f"{item.safety_stock:<6} | {item.umbral_alerta_temprana:<12}"
            )
        print("=" * 70)

    # ALGORITMO 1: MODEL CHECKING (Lógica Proposicional)
    # Regla KB: TransaccionValida <=> Existe(sku) ∧ Activo(sku) ∧ ¬InventarioNegativo(sku, qty)
    
    def validar_transaccion_model_checking(self, sku: str, cantidad_salida: int) -> Tuple[bool, str]:
        existe = sku in self.catalogo
        if not existe:
            return False, f"[BLOQUEO LÓGICO] SKU '{sku}' no existe en el catálogo maestro."
        if cantidad_salida <= 0:
            return False, (
                f"[BLOQUEO LÓGICO] Cantidad inválida para {sku}: "
                f"la salida debe ser > 0 (recibido: {cantidad_salida})."
            )
        item = self.catalogo[sku]
        es_activo = item.estado == "Activo"
        sin_inventario_negativo = (item.stock_actual - cantidad_salida) >= 0

        # Evaluación proposicional: P ∧ Q ∧ R
        if es_activo and sin_inventario_negativo:
            stock_restante = item.stock_actual - cantidad_salida
            if stock_restante <= item.umbral_alerta_temprana:
                return True, (
                    f"[OK + ALERTA TEMPRANA] Movimiento permitido para {sku}. "
                    f"Stock restante ({stock_restante}) <= UmbralAlertaTemprana ({item.umbral_alerta_temprana})."
                )
            return True, f"[OK] Movimiento válido para {sku}. Stock restante: {stock_restante}."

        motivos = []
        if not es_activo:
            motivos.append(f"estado='{item.estado}' (debe ser 'Activo')")
        if not sin_inventario_negativo:
            motivos.append(
                f"inventario negativo (stock={item.stock_actual}, salida={cantidad_salida})"
            )

        return False, f"[BLOQUEO LÓGICO] Movimiento rechazado para {sku}: {', '.join(motivos)}."

    # ALGORITMO 2: BÚSQUEDA EN PROFUNDIDAD (DFS)
    # 1) Rastrea dependencias directas/indirectas antes de dar de baja un SKU.
    # 2) Detecta ciclos infinitos en la estructura BOM (integridad DAG).

    def rastrear_dependencias_dfs(self, sku_objetivo: str) -> List[str]:
        """Devuelve todos los SKUs padres (directos e indirectos) que dependen del SKU objetivo."""
        # Construimos el grafo inverso: Hijo -> Padres
        grafo_inverso: Dict[str, List[str]] = {k: [] for k in self.grafo_bom}
        for padre, hijos in self.grafo_bom.items():
            for hijo in hijos:
                grafo_inverso.setdefault(hijo, []).append(padre)

        visitados: Set[str] = set()
        dependientes: List[str] = []

        def dfs(nodo: str):
            for padre in grafo_inverso.get(nodo, []):
                if padre not in visitados:
                    visitados.add(padre)
                    dependientes.append(padre)
                    dfs(padre)

        dfs(sku_objetivo)
        return dependientes

    def detectar_ciclos_dfs(self) -> Tuple[bool, List[str]]:
        """Verifica mediante DFS con estados (0=no visitado, 1=en ruta, 2=completado) si hay ciclos."""
        estado: Dict[str, int] = {nodo: 0 for nodo in self.grafo_bom}
        ciclo_detectado: List[str] = []

        def dfs(nodo: str, ruta: List[str]) -> bool:
            estado[nodo] = 1
            for vecino in self.grafo_bom.get(nodo, []):
                if estado.get(vecino, 0) == 1:
                    ciclo_detectado.extend(ruta[ruta.index(vecino):] + [vecino])
                    return True
                if estado.get(vecino, 0) == 0:
                    if dfs(vecino, ruta + [vecino]):
                        return True
            estado[nodo] = 2
            return False

        for nodo in self.grafo_bom:
            if estado[nodo] == 0:
                if dfs(nodo, [nodo]):
                    return True, ciclo_detectado
        return False, []

    def validar_en_neo4j(self):
        """Modo híbrido: si Neo4j está disponible (GitHub Actions), ejecuta el grafo y consultas Cypher."""
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")

        try:
            from neo4j import GraphDatabase

            with GraphDatabase.driver(uri, auth=(user, password)) as driver:
                with driver.session() as session:
                    # Verifica si existen ciclos en Neo4j
                    res_ciclos = session.run("MATCH p=(n:ItemSKU)-[:REQUIRES*]->(n) RETURN p LIMIT 1")
                    if res_ciclos.single():
                        print("[NEO4J - ALERTA] Ciclo detectado en el grafo de Neo4j.")
                    else:
                        print("[NEO4J - OK] Grafo validado como DAG sin ciclos en Neo4j.")
        except Exception:
            print("[MODO LOCAL] Neo4j no activo en esta terminal; validación ejecutada en grafo en memoria.")

    # ALGORITMO 3: BÚSQUEDA LOCAL (HILL CLIMBING CON RESTRICCIONES DE LEAD TIME)
    # Ajusta incrementalmente el UmbralAlertaTemprana para minimizar el riesgo
    # de desabasto durante el tiempo de entrega del proveedor.

    def optimizar_umbral_hill_climbing(self, sku: str) -> Tuple[int, int, str]:
        item = self.catalogo[sku]
        umbral_inicial = item.umbral_alerta_temprana

        # Meta ideal: cubrir el consumo durante el Lead Time + Safety Stock
        objetivo_ideal = item.safety_stock + (item.consumo_diario * item.lead_time_dias)
        limite_inferior = item.safety_stock + 1

        def costo(umbral: int) -> int:
            # Penalizamos fuerte si baja del límite seguro
            if umbral < limite_inferior:
                return 10_000 + abs(umbral - objetivo_ideal)
            return abs(umbral - objetivo_ideal)

        actual = umbral_inicial
        while True:
            vecinos = [actual - 1, actual + 1]
            mejor_vecino = min(vecinos, key=costo)
            if costo(mejor_vecino) < costo(actual):
                actual = mejor_vecino
            else:
                break

        item.umbral_alerta_temprana = actual
        if actual != umbral_inicial:
            msg = (
                f"[OPTIMIZADO] {sku}: Umbral ajustado de {umbral_inicial} -> {actual} "
                f"(LeadTime={item.lead_time_dias}d, Consumo={item.consumo_diario}/d, Safety={item.safety_stock})."
            )
        else:
            msg = f"[ÓPTIMO] {sku}: Umbral ({actual}) ya se encuentra calibrado."
        return umbral_inicial, actual, msg


if __name__ == "__main__":
    agente = ItemMasterGuardian()
    agente.mostrar_resumen_catalogo()

    print("\n--- FASE 1: MODEL CHECKING (Lógica Proposicional) ---")
    pruebas = [
        ("MB-B650", 2),       # Válido normal
        ("CPU-RYZEN-7", 2),   # Válido pero dispara Alerta Temprana
        ("PSU-750W", 1),      # Bloqueado por Obsoleto
        ("GPU-RTX", 5),       # Bloqueado por Bloqueado + Inventario Negativo
    ]
    for sku, qty in pruebas:
        _, mensaje = agente.validar_transaccion_model_checking(sku, qty)
        print(mensaje)

    print("\n--- FASE 2: BÚSQUEDA EN PROFUNDIDAD (DFS) E INTEGRIDAD BOM ---")
    for sku_baja in ["CPU-RYZEN-7", "GAMING-PC-01"]:
        deps = agente.rastrear_dependencias_dfs(sku_baja)
        if deps:
            print(f"[BLOQUEO BAJA] No se puede eliminar {sku_baja}. Dependencias activas (DFS): {deps}")
        else:
            print(f"[OK BAJA] {sku_baja} no tiene padres dependientes. Baja segura.")

    hay_ciclo, ruta_ciclo = agente.detectar_ciclos_dfs()
    if hay_ciclo:
        print(f"[ALERTA CICLO] Referencia circular detectada: {' -> '.join(ruta_ciclo)}")
    else:
        print("[OK DAG] Estructura BOM libre de ciclos infinitos.")

    agente.validar_en_neo4j()

    print("\n--- FASE 3: OPTIMIZACIÓN DE UMBRALES (HILL CLIMBING + LEAD TIME) ---")
    for sku in ["MB-B650", "CPU-RYZEN-7", "SSD-1TB-NVME"]:
        _, _, msg = agente.optimizar_umbral_hill_climbing(sku)
        print(msg)


