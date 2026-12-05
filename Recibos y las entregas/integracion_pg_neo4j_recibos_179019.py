from decimal import Decimal


class IntegradorRecibosEntregas179019:
    """Sincroniza y compara movimientos de Recibos y Entregas entre PostgreSQL y Neo4j."""

    def __init__(self, pg_conn=None, neo4j_service=None):
        self.pg_conn = pg_conn
        self.neo4j_service = neo4j_service

    def obtener_trazabilidad_pg(self, sku: str) -> dict:
        if self.pg_conn is None:
            raise RuntimeError("No se ha configurado una conexión de PostgreSQL.")

        query = """
        SELECT
            p.sku,
            p.nombre_producto,
            p.stock_actual,
            COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'RECIBO' THEN m.cantidad ELSE 0 END), 0) AS total_recibido,
            COALESCE(SUM(CASE WHEN m.tipo_movimiento = 'ENTREGA' THEN m.cantidad ELSE 0 END), 0) AS total_entregado
        FROM productos_inventario p
        LEFT JOIN movimientos_inventario m ON p.id_producto = m.id_producto
        WHERE p.sku = %s
        GROUP BY p.sku, p.nombre_producto, p.stock_actual;
        """
        with self.pg_conn.cursor() as cur:
            cur.execute(query, (sku,))
            row = cur.fetchone()
            if not row:
                return {"sku": sku, "encontrado": False}
            return {
                "sku": row[0],
                "producto": row[1],
                "stock_actual": float(Decimal(str(row[2]))),
                "total_recibido": float(Decimal(str(row[3]))),
                "total_entregado": float(Decimal(str(row[4]))),
                "encontrado": True,
            }

    def sincronizar_recibo_a_grafo(
        self,
        folio: str,
        codigo_proveedor: str,
        nombre_proveedor: str,
        sku: str,
        nombre_producto: str,
        cantidad: float,
        costo_unitario: float,
        almacen: str = "ALM-PRINCIPAL",
    ) -> dict:
        if self.neo4j_service is None:
            raise RuntimeError("No se ha configurado el servicio de Neo4j.")

        return self.neo4j_service.registrar_recibo_grafo(
            folio=folio,
            codigo_proveedor=codigo_proveedor,
            nombre_proveedor=nombre_proveedor,
            sku=sku,
            nombre_producto=nombre_producto,
            cantidad=cantidad,
            costo_unitario=costo_unitario,
            almacen=almacen,
        )

    def sincronizar_entrega_a_grafo(
        self,
        folio: str,
        codigo_cliente: str,
        nombre_cliente: str,
        sku: str,
        nombre_producto: str,
        cantidad: float,
        precio_unitario: float = 0.0,
        almacen: str = "ALM-PRINCIPAL",
    ) -> dict:
        if self.neo4j_service is None:
            raise RuntimeError("No se ha configurado el servicio de Neo4j.")

        return self.neo4j_service.registrar_entrega_grafo(
            folio=folio,
            codigo_cliente=codigo_cliente,
            nombre_cliente=nombre_cliente,
            sku=sku,
            nombre_producto=nombre_producto,
            cantidad=cantidad,
            precio_unitario=precio_unitario,
            almacen=almacen,
        )

    @staticmethod
    def verificar_consistencia(datos_pg: dict, datos_neo4j: dict) -> bool:
        if not datos_pg or not datos_neo4j:
            return False
        return (
            float(datos_pg.get("total_recibido", 0)) == float(datos_neo4j.get("total_recibido", 0))
            and float(datos_pg.get("total_entregado", 0)) == float(datos_neo4j.get("total_entregado", 0))
        )
