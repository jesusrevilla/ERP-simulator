
"""
Integracion del agente BOM con PostgreSQL.

Matricula: 179996
Proyecto: ERP-simulator
Modulo: BOM / IA
"""

import os
import json
import argparse
import psycopg2

from bom_agent_179996 import BOMAvailabilityAgent


class BOMDatabase:
    """Adaptador de datos del ERP para el agente BOM."""

    @staticmethod
    def conectar():
        """Establece una conexion con PostgreSQL."""

        return psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=os.getenv("POSTGRES_PORT", "5432"),
            dbname=os.getenv("POSTGRES_DB", "erpdb"),
            user=os.getenv("POSTGRES_USER", "erp"),
            password=os.environ["POSTGRES_PASSWORD"],
            connect_timeout=10
        )

    def obtener_datos(self, producto):
        """Consulta la BOM y el inventario del producto."""

        conexion = self.conectar()

        try:
            # El agente solo necesita consultar informacion.
            conexion.set_session(readonly=True)

            with conexion.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT id, name
                    FROM products
                    WHERE code = %s
                    """,
                    (producto,)
                )

                registro = cursor.fetchone()

                if registro is None:
                    raise ValueError(
                        f"El producto {producto} no existe."
                    )

                producto_id, nombre = registro

                cursor.execute(
                    """
                    SELECT
                        m.code,
                        m.name,
                        b.quantity_required,
                        i.stock
                    FROM bill_of_materials b
                    JOIN materials m
                        ON b.material_id = m.id
                    LEFT JOIN inventory i
                        ON m.id = i.material_id
                    WHERE b.product_id = %s
                    ORDER BY m.code
                    """,
                    (producto_id,)
                )

                registros = cursor.fetchall()

                if not registros:
                    raise ValueError(
                        f"El producto {producto} no tiene BOM."
                    )

                bom = {}
                inventario = {}
                nombres_materiales = {}

                for sku, descripcion, consumo, stock in registros:

                    bom[sku] = consumo
                    nombres_materiales[sku] = descripcion

                    if stock is not None:
                        inventario[sku] = {
                            "stock": stock,
                            "compras": 0,
                            "comprometido": 0
                        }

                return {
                    "producto": producto,
                    "nombre": nombre,
                    "bom": bom,
                    "inventario": inventario,
                    "nombres_materiales": nombres_materiales
                }

        finally:
            conexion.close()


def ejecutar_agente(producto, cantidad):
    """Consulta el ERP y ejecuta el motor de razonamiento."""

    base_datos = BOMDatabase()

    datos = base_datos.obtener_datos(producto)

    agente = BOMAvailabilityAgent()

    resultado = agente.evaluar(
        producto,
        cantidad,
        datos["bom"],
        datos["inventario"]
    )

    resultado["nombre_producto"] = datos["nombre"]
    resultado["fuente_datos"] = "PostgreSQL"
    resultado["modo_evaluacion"] = "STOCK_FISICO"

    # El esquema original no proporciona compras
    # pendientes ni compromisos de inventario.
    resultado["atp_verificado"] = False

    resultado["advertencias"] = [
        "Las compras pendientes y los compromisos "
        "se consideran cero para esta evaluacion.",
        "El resultado es preliminar y no representa "
        "un ATP real verificado.",
        "No se reservan materiales ni se modifica "
        "el inventario."
    ]

    for material in resultado["materiales"]:

        sku = material["sku"]

        material["descripcion"] = (
            datos["nombres_materiales"].get(sku)
        )

    return resultado


def main():
    """Punto de entrada del agente conectado al ERP."""

    parser = argparse.ArgumentParser(
        description="Agente de disponibilidad BOM"
    )

    parser.add_argument(
        "--producto",
        default="PC001",
        help="Codigo SKU del producto"
    )

    parser.add_argument(
        "--cantidad",
        type=int,
        default=30,
        help="Cantidad solicitada de productos"
    )

    argumentos = parser.parse_args()

    try:
        resultado = ejecutar_agente(
            argumentos.producto,
            argumentos.cantidad
        )

        print(json.dumps(
            resultado,
            indent=4,
            ensure_ascii=False,
            default=str
        ))

    except (psycopg2.Error, ValueError, KeyError) as error:

        parser.exit(
            status=1,
            message=f"Error del agente: {error}\n"
        )


if __name__ == "__main__":
    main()