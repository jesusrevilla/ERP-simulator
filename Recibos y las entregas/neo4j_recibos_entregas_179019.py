import os
from datetime import datetime, timezone
from neo4j import GraphDatabase


class Neo4jRecibosEntregasService:
    """Gestiona nodos y relaciones de Recibos y Entregas en Neo4j (179019)."""

    def __init__(self, uri=None, user=None, password=None):
        self.uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = user or os.getenv("NEO4J_USER", "neo4j")
        self.password = password or os.getenv("NEO4J_PASSWORD", "password")
        self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))

    def close(self):
        if self.driver:
            self.driver.close()

    def inicializar_esquema(self):
        queries = [
            "CREATE CONSTRAINT socio_codigo_unique IF NOT EXISTS FOR (s:Socio) REQUIRE s.codigo IS UNIQUE",
            "CREATE CONSTRAINT producto_sku_unique IF NOT EXISTS FOR (p:Producto) REQUIRE p.sku IS UNIQUE",
            "CREATE CONSTRAINT recibo_folio_unique IF NOT EXISTS FOR (r:Recibo) REQUIRE r.folio IS UNIQUE",
            "CREATE CONSTRAINT entrega_folio_unique IF NOT EXISTS FOR (e:Entrega) REQUIRE e.folio IS UNIQUE",
        ]
        with self.driver.session() as session:
            for q in queries:
                session.run(q)

    def registrar_recibo_grafo(
        self,
        folio,
        codigo_proveedor,
        nombre_proveedor,
        sku,
        nombre_producto,
        cantidad,
        costo_unitario,
        almacen="ALM-PRINCIPAL",
    ):
        if cantidad <= 0 or costo_unitario < 0:
            raise ValueError("La cantidad debe ser mayor a 0 y el costo no puede ser negativo.")

        query = """
        MERGE (a:Almacen {codigo: $almacen})
        MERGE (s:Socio {codigo: $codigo_proveedor})
          SET s.nombre = $nombre_proveedor, s.tipo = 'PROVEEDOR', s.activo = true
        MERGE (p:Producto {sku: $sku})
          SET p.nombre = $nombre_producto
        MERGE (r:Recibo {folio: $folio})
          SET r.fecha = $fecha, r.estado = 'REGISTRADO'
        MERGE (s)-[:EMITE_RECIBO]->(r)
        MERGE (r)-[:INGRESA_A]->(a)
        MERGE (r)-[rel:CONTIENE_ITEM]->(p)
          SET rel.cantidad = $cantidad, rel.costo_unitario = $costo_unitario
        RETURN r.folio AS folio, p.sku AS sku, rel.cantidad AS cantidad
        """
        with self.driver.session() as session:
            record = session.run(
                query,
                folio=folio,
                codigo_proveedor=codigo_proveedor,
                nombre_proveedor=nombre_proveedor,
                sku=sku,
                nombre_producto=nombre_producto,
                cantidad=float(cantidad),
                costo_unitario=float(costo_unitario),
                almacen=almacen,
                fecha=datetime.now(timezone.utc).isoformat(),
            ).single()
            return dict(record) if record else None

    def registrar_entrega_grafo(
        self,
        folio,
        codigo_cliente,
        nombre_cliente,
        sku,
        nombre_producto,
        cantidad,
        precio_unitario=0.0,
        almacen="ALM-PRINCIPAL",
    ):
        if cantidad <= 0 or precio_unitario < 0:
            raise ValueError("La cantidad debe ser mayor a 0 y el precio no puede ser negativo.")

        query = """
        MERGE (a:Almacen {codigo: $almacen})
        MERGE (s:Socio {codigo: $codigo_cliente})
          SET s.nombre = $nombre_cliente, s.tipo = 'CLIENTE', s.activo = true
        MERGE (p:Producto {sku: $sku})
          SET p.nombre = $nombre_producto
        MERGE (e:Entrega {folio: $folio})
          SET e.fecha = $fecha, e.estado = 'REGISTRADA'
        MERGE (s)-[:RECIBE_ENTREGA]->(e)
        MERGE (e)-[:SALE_DE]->(a)
        MERGE (e)-[rel:INCLUYE_ITEM]->(p)
          SET rel.cantidad = $cantidad, rel.precio_unitario = $precio_unitario
        RETURN e.folio AS folio, p.sku AS sku, rel.cantidad AS cantidad
        """
        with self.driver.session() as session:
            record = session.run(
                query,
                folio=folio,
                codigo_cliente=codigo_cliente,
                nombre_cliente=nombre_cliente,
                sku=sku,
                nombre_producto=nombre_producto,
                cantidad=float(cantidad),
                precio_unitario=float(precio_unitario),
                almacen=almacen,
                fecha=datetime.now(timezone.utc).isoformat(),
            ).single()
            return dict(record) if record else None

    def consultar_trazabilidad_producto(self, sku):
        query = """
        MATCH (p:Producto {sku: $sku})
        OPTIONAL MATCH (prov:Socio)-[:EMITE_RECIBO]->(r:Recibo)-[dr:CONTIENE_ITEM]->(p)
        OPTIONAL MATCH (cli:Socio)-[:RECIBE_ENTREGA]->(e:Entrega)-[de:INCLUYE_ITEM]->(p)
        RETURN p.sku AS sku,
               p.nombre AS producto,
               sum(coalesce(dr.cantidad, 0)) AS total_recibido,
               sum(coalesce(de.cantidad, 0)) AS total_entregado
        """
        with self.driver.session() as session:
            record = session.run(query, sku=sku).single()
            return dict(record) if record else None


if __name__ == "__main__":
    servicio = Neo4jRecibosEntregasService()
    try:
        servicio.inicializar_esquema()
        print("Esquema Neo4j inicializado correctamente para matrícula 179019.")
    finally:
        servicio.close()
