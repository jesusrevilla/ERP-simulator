import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()
URI = os.getenv("NEO4J_URI")
USER = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")
DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

crear_datos_erp_cypher = """
MERGE (e1:Empleado {matricula: '184830', nombre: 'Axel Leos', departamento: 'Logística y Compras'})
MERGE (p1:Producto {sku: 'SERVER-01', nombre: 'Servidor Rack', precio: 5000, stock_minimo: 5})
MERGE (p2:Producto {sku: 'SWITCH-24P', nombre: 'Switch Administrable 24P', precio: 1800, stock_minimo: 10})
MERGE (o1:OrdenCompra {folio: 'ORD-2026-001', estado: 'Procesada', fecha: '2026-11-29'})
MERGE (e1)-[:GENERO_ORDEN]->(o1)
MERGE (o1)-[:CONTIENE_PRODUCTO {cantidad: 3}]->(p1)
MERGE (o1)-[:CONTIENE_PRODUCTO {cantidad: 12}]->(p2)
"""

consultar_trazabilidad_cypher = """
MATCH (e:Empleado)-[:GENERO_ORDEN]->(o:OrdenCompra)-[c:CONTIENE_PRODUCTO]->(p:Producto)
RETURN e.matricula AS Empleado, o.folio AS Orden, p.nombre AS Producto, c.cantidad AS Cantidad, (c.cantidad * p.precio) AS Subtotal
"""

consultar_alerta_ia_cypher = """
MATCH (o:OrdenCompra)-[c:CONTIENE_PRODUCTO]->(p:Producto)
WITH p, SUM(c.cantidad) AS TotalSolicitado
WHERE TotalSolicitado >= p.stock_minimo
RETURN p.sku AS SKU, p.nombre AS Producto, TotalSolicitado, p.stock_minimo AS StockMinimo
"""

def ejecutar_prueba_erp():
    driver = None
    try:
        driver = GraphDatabase.driver(URI, auth=(USER, PASSWORD))
        driver.verify_connectivity()
        print("[OK] Conexion exitosa a Neo4j AuraDB\n")

        with driver.session(database=DATABASE) as session:
            session.run(crear_datos_erp_cypher)
            print("[OK] Nodos y relaciones del Knowledge Graph ERP creados correctamente.\n")

            print("1. Trazabilidad de Ordenes (Cypher):")
            for r in session.run(consultar_trazabilidad_cypher):
                print(f"   - Empleado {r['Empleado']} | Orden {r['Orden']} | {r['Cantidad']}x {r['Producto']} (${r['Subtotal']})")

            print("\n2. Alerta para Agente Inteligente de Compras:")
            for r in session.run(consultar_alerta_ia_cypher):
                print(f"   - [REABASTECER] {r['Producto']} ({r['SKU']}): Solicitado={r['TotalSolicitado']} >= Minimo={r['StockMinimo']}")

    except Exception as e:
        print(f"[ERROR] Fallo durante la ejecucion: {e}")
    finally:
        if driver:
            driver.close()

if __name__ == "__main__":
    ejecutar_prueba_erp()