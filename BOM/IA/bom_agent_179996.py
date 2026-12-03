
"""
Agente Inteligente de Verificación de BOM
y Disponibilidad de Materiales.

Matrícula: 179996
Proyecto: ERP-simulator
Módulo: BOM / IA
"""

import json
from decimal import Decimal, InvalidOperation, ROUND_FLOOR


class BOMAvailabilityAgent:
    """Agente de evaluación de disponibilidad basado en reglas."""

    @staticmethod
    def validar_numero(valor, nombre):
        """Valida cantidades numéricas no negativas."""

        try:
            numero = Decimal(str(valor))
        except (InvalidOperation, ValueError, TypeError):
            raise ValueError(f"{nombre}: valor numérico inválido.")

        if not numero.is_finite() or numero < 0:
            raise ValueError(f"{nombre}: cantidad inválida.")

        return numero

    @staticmethod
    def calcular_atp(stock, compras, comprometido):
        """RN01: cálculo de disponibilidad ATP."""

        return stock + compras - comprometido

    def evaluar(self, producto, cantidad, bom, inventario):
        """Evalúa la viabilidad de una orden de producción."""

        if not isinstance(producto, str) or not producto.strip():
            raise ValueError("El producto debe tener un SKU válido.")

        demanda = self.validar_numero(cantidad, "Demanda")

        if demanda <= 0 or demanda != demanda.to_integral_value():
            raise ValueError(
                "La cantidad debe ser un entero mayor que cero."
            )

        if not bom:
            raise ValueError("El producto no tiene una BOM válida.")

        materiales = []
        recomendaciones = []
        reglas = []
        datos_incompletos = []

        capacidades_fisicas = {}
        capacidades_atp = {}

        # Evaluación individual de los materiales.
        for sku, cantidad_unitaria in bom.items():

            consumo = self.validar_numero(
                cantidad_unitaria, f"Consumo de {sku}"
            )

            if consumo <= 0:
                raise ValueError(
                    f"El consumo de {sku} debe ser mayor que cero."
                )

            requerido = consumo * demanda

            # R01: detectar información faltante.
            datos = inventario.get(sku)

            if datos is None or not all(
                campo in datos
                for campo in ("stock", "compras", "comprometido")
            ):
                datos_incompletos.append(sku)

                materiales.append({
                    "sku": sku,
                    "requerido": requerido,
                    "estado": "DATOS_INCOMPLETOS"
                })

                recomendaciones.append(
                    f"Consultar los datos de inventario de {sku}."
                )

                continue

            stock = self.validar_numero(
                datos["stock"], f"Stock de {sku}"
            )

            compras = self.validar_numero(
                datos["compras"], f"Compras de {sku}"
            )

            comprometido = self.validar_numero(
                datos["comprometido"], f"Compromisos de {sku}"
            )

            stock_libre = max(
                Decimal("0"), stock - comprometido
            )

            atp = self.calcular_atp(
                stock, compras, comprometido
            )

            faltante_fisico = max(
                Decimal("0"), requerido - stock_libre
            )

            faltante_atp = max(
                Decimal("0"), requerido - atp
            )

            capacidad_fisica = int(
                (stock_libre / consumo).to_integral_value(
                    rounding=ROUND_FLOOR
                )
            )

            capacidad_atp = int(
                (max(Decimal("0"), atp) / consumo)
                .to_integral_value(rounding=ROUND_FLOOR)
            )

            capacidades_fisicas[sku] = capacidad_fisica
            capacidades_atp[sku] = capacidad_atp

            # R02, R03 y R04: inferencia de disponibilidad.
            if stock_libre >= requerido:
                estado = "DISPONIBLE"

            elif atp >= requerido:
                estado = "PENDIENTE_RECEPCION"

                recomendaciones.append(
                    f"Confirmar la recepción de {faltante_fisico} "
                    f"unidades libres de {sku}."
                )

            else:
                estado = "INSUFICIENTE"

                recomendaciones.append(
                    f"Abastecer {faltante_atp} unidades "
                    f"adicionales de {sku}."
                )

            materiales.append({
                "sku": sku,
                "cantidad_unitaria": consumo,
                "requerido": requerido,
                "stock_fisico": stock,
                "stock_libre": stock_libre,
                "compras_pendientes": compras,
                "comprometido": comprometido,
                "atp": atp,
                "faltante_fisico": faltante_fisico,
                "faltante_atp": faltante_atp,
                "capacidad_fisica": capacidad_fisica,
                "capacidad_atp": capacidad_atp,
                "estado": estado
            })

        # Capacidad máxima y cuellos de botella.
        capacidad_maxima = None
        capacidad_maxima_atp = None
        cuellos_botella = []
        cuellos_botella_atp = []

        if not datos_incompletos:

            capacidad_maxima = min(
                capacidades_fisicas.values()
            )

            capacidad_maxima_atp = min(
                capacidades_atp.values()
            )

            cuellos_botella = [
                sku for sku, capacidad
                in capacidades_fisicas.items()
                if capacidad == capacidad_maxima
            ]

            cuellos_botella_atp = [
                sku for sku, capacidad
                in capacidades_atp.items()
                if capacidad == capacidad_maxima_atp
            ]

            reglas.append("R05: capacidad máxima calculada.")
            reglas.append("R06: cuellos de botella identificados.")

        # Motor de inferencia global.
        if datos_incompletos:

            decision = "INDETERMINADA"
            reglas.append("R01: información insuficiente.")

            recomendaciones.append(
                "Completar los datos antes de autorizar la producción."
            )

        elif capacidad_maxima >= demanda:

            decision = "VIABLE"
            reglas.append("R02: stock físico libre suficiente.")

            recomendaciones.append(
                "Continuar con la planificación de producción."
            )

        elif capacidad_maxima_atp >= demanda:

            decision = "CONDICIONADA"
            reglas.append("R03: ATP suficiente, stock insuficiente.")

            recomendaciones.append(
                "Verificar fechas de recepción antes de producir."
            )

        else:

            decision = "NO_VIABLE"
            reglas.append("R04: disponibilidad ATP insuficiente.")

            recomendaciones.append(
                "Reabastecer materiales o reducir la demanda."
            )

        # R07: recomendación de producción parcial.
        if (
            capacidad_maxima is not None
            and 0 < capacidad_maxima < demanda
        ):
            reglas.append("R07: producción parcial posible.")

            recomendaciones.append(
                f"Considerar una producción parcial de "
                f"{capacidad_maxima} unidades."
            )

        # R08: imposibilidad de producción inmediata.
        if capacidad_maxima == 0:

            reglas.append("R08: capacidad inmediata igual a cero.")

            recomendaciones.append(
                "No iniciar la producción hasta disponer de materiales."
            )

        return {
            "evento": "BOM.AvailabilityEvaluated",
            "agente": "BOMAvailabilityAgent",
            "matricula": "179996",
            "producto": producto,
            "cantidad_solicitada": int(demanda),
            "decision": decision,
            "capacidad_maxima_inmediata": capacidad_maxima,
            "capacidad_maxima_atp": capacidad_maxima_atp,
            "cuellos_de_botella": cuellos_botella,
            "cuellos_de_botella_atp": cuellos_botella_atp,
            "datos_incompletos": datos_incompletos,
            "materiales": materiales,
            "reglas_aplicadas": reglas,
            "recomendaciones": recomendaciones
        }


def demostracion():
    """Demostración con datos de ejemplo del ERP."""

    bom = {
        "CPU001": 1,
        "MB001": 1,
        "RAM001": 2,
        "SSD001": 1,
        "PSU001": 1,
        "GPU001": 1
    }

    inventario = {
        "CPU001": {
            "stock": 50, "compras": 0, "comprometido": 0
        },
        "MB001": {
            "stock": 45, "compras": 0, "comprometido": 0
        },
        "RAM001": {
            "stock": 200, "compras": 0, "comprometido": 0
        },
        "SSD001": {
            "stock": 75, "compras": 0, "comprometido": 0
        },
        "PSU001": {
            "stock": 40, "compras": 0, "comprometido": 0
        },
        "GPU001": {
            "stock": 20, "compras": 0, "comprometido": 0
        }
    }

    agente = BOMAvailabilityAgent()

    print("=" * 55)
    print("AGENTE INTELIGENTE DE DISPONIBILIDAD BOM")
    print("Matricula: 179996")
    print("Producto: PC001 - Gaming PC")
    print("Modo demostracion: datos de ejemplo")
    print("=" * 55)

    try:
        cantidad = int(
            input("Cantidad de Gaming PCs a fabricar: ")
        )

        resultado = agente.evaluar(
            "PC001", cantidad, bom, inventario
        )

        print(json.dumps(
            resultado,
            indent=4,
            ensure_ascii=False,
            default=str
        ))

    except ValueError as error:
        print(f"Error: {error}")


if __name__ == "__main__":
    demostracion()