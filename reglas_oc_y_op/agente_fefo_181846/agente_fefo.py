import json
import os
from dotenv import load_dotenv

try:
    from neo4j import GraphDatabase
    NEO4J_DISPONIBLE = True
except ImportError:
    NEO4J_DISPONIBLE = False

load_dotenv()

URI = os.getenv("NEO4J_URI", "neo4j+s://37dfcb57.databases.neo4j.io")
USER = os.getenv("NEO4J_USER", "37dfcb57")
PASSWORD = os.getenv("NEO4J_PASSWORD", "")


class AgenteFEFO:
    def __init__(self, uri, user, password):
        self.umbral_merma_max = 5.0
        self.driver = None
        self.modo_simulacion = True

        if NEO4J_DISPONIBLE and uri and password:
            try:
                self.driver = GraphDatabase.driver(uri, auth=(user, password))
                self.driver.verify_connectivity()
                self.modo_simulacion = False
                print("[INFO] Conectado exitosamente a Neo4j AuraDB.")
            except Exception as e:
                print(f"[INFO] Sin conexion a Neo4j ({e}). Ejecutando en modo simulacion local.")
        else:
            print("[INFO] Ejecutando en modo simulacion local.")

        self.inventario_simulado = [
            {"id": "MAT-001", "lote": "LOTE-A1", "caducidad": "2026-12-10", "disponible": 150, "estado_calidad": "APROBADO"},
            {"id": "MAT-001", "lote": "LOTE-A2", "caducidad": "2026-12-03", "disponible": 40, "estado_calidad": "CUARENTENA"},
            {"id": "MAT-001", "lote": "LOTE-A3", "caducidad": "2026-12-05", "disponible": 80, "estado_calidad": "APROBADO"},
            {"id": "MAT-002", "lote": "LOTE-B1", "caducidad": "2026-12-15", "disponible": 20, "estado_calidad": "APROBADO"}
        ]

    def cerrar(self):
        if self.driver:
            self.driver.close()

    def evaluar_lote_fefo(self, material_id, cantidad_requerida):
        if not self.modo_simulacion and self.driver:
            query = """
            MATCH (m:Material {id: $material_id})
            WHERE m.estado_calidad <> 'CUARENTENA' AND m.stock_actual > 0
            RETURN m.id AS id, m.lote AS lote, m.fecha_caducidad AS caducidad, m.stock_actual AS disponible
            ORDER BY m.fecha_caducidad ASC
            """
            with self.driver.session() as session:
                resultados = session.run(query, material_id=material_id).data()
        else:
            resultados = [
                m for m in self.inventario_simulado
                if m["id"] == material_id and m["estado_calidad"] != "CUARENTENA" and m["disponible"] > 0
            ]
            resultados.sort(key=lambda x: x["caducidad"])

        if not resultados:
            return {"estado": "BLOQUEADO", "motivo": "Sin stock disponible o todos los lotes estan en cuarentena"}

        lote_seleccionado = resultados[0]
        if lote_seleccionado["disponible"] < cantidad_requerida:
            return {
                "estado": "ALERTA",
                "motivo": f"Lote FEFO {lote_seleccionado['lote']} insuficiente ({lote_seleccionado['disponible']} disponibles de {cantidad_requerida} requeridos)"
            }

        return {
            "estado": "APROBADO",
            "lote_asignado": lote_seleccionado["lote"],
            "caducidad": str(lote_seleccionado["caducidad"]),
            "cantidad_asignada": cantidad_requerida
        }

    def auditar_merma(self, op_id, cantidad_planificada, cantidad_merma):
        porcentaje = (cantidad_merma / cantidad_planificada) * 100
        if porcentaje > self.umbral_merma_max:
            return {
                "op_id": op_id,
                "estado": "ESCALAMIENTO_INCIDENCIA",
                "merma_pct": round(porcentaje, 2),
                "mensaje": f"Merma ({porcentaje:.2f}%) excede el limite permitido ({self.umbral_merma_max}%)"
            }
        return {
            "op_id": op_id,
            "estado": "OK",
            "merma_pct": round(porcentaje, 2)
        }

    def procesar_eventos_json(self, ruta_json):
        with open(ruta_json, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)

        eventos = datos if isinstance(datos, list) else datos.get("eventos", [])
        for ev in eventos:
            tipo = ev.get("tipo") or ev.get("evento_id", "EVENTO")
            print(f"\nProcesando evento: {tipo}")

            if "material_id" in ev and "cantidad" in ev:
                decision = self.evaluar_lote_fefo(ev["material_id"], ev["cantidad"])
                print(" -> Decision FEFO:", decision)

            if "merma" in ev and "cantidad_producida" in ev:
                auditoria = self.auditar_merma(ev.get("op_id", "OP-DESC"), ev["cantidad_producida"], ev["merma"])
                print(" -> Auditoria Merma:", auditoria)


if __name__ == "__main__":
    agente = AgenteFEFO(URI, USER, PASSWORD)
    try:
        ruta_eventos = "../eventos_isa95/actividad2_181591.json"
        if os.path.exists(ruta_eventos):
            agente.procesar_eventos_json(ruta_eventos)

        print("\n--- Ejecutando casos de prueba de validacion ---")
        print("Caso 1 (FEFO ignora lote en cuarentena y elige caducidad mas proxima):", agente.evaluar_lote_fefo("MAT-001", 50))
        print("Caso 2 (Stock insuficiente en lote FEFO):", agente.evaluar_lote_fefo("MAT-002", 50))
        print("Caso 3 (Merma dentro de rango):", agente.auditar_merma("OP-101", 1000, 30))
        print("Caso 4 (Merma excedida - Escalamiento):", agente.auditar_merma("OP-102", 1000, 75))
    finally:
        agente.cerrar()
