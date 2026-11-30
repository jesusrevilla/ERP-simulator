"""
Agente de Planeacion de Demanda para el MRP
Matricula: 182698

Lee las previsiones de demanda (tabla demand_forecasts), las convierte en
necesidades de componentes usando la BOM del Gaming PC y las compara contra
el inventario y el lead time del proveedor. Aplica reglas de un sistema
experto para recomendar COMPRAR, COMPRA URGENTE, NO COMPRAR o MANTENER.
"""

# BOM del Gaming PC de TechAssembly S.A. (cantidad por unidad de producto)
BOM_GAMING_PC = {
    "CPU Ryzen 7": 1,
    "Motherboard B650": 1,
    "RAM 16GB DDR5": 1,
    "SSD 1TB NVMe": 1,
    "Power Supply 750W": 1,
    "Graphics Card RTX": 1,
}

# Regla: si lo disponible supera la necesidad por este factor, hay sobrestock
FACTOR_SOBRESTOCK = 2.0


def calcular_necesidades(pronosticos, bom):
    """Convierte previsiones de demanda en necesidades brutas por componente.

    pronosticos: lista de dicts con 'cantidad' y 'dias_hasta_necesidad'.
    Devuelve {componente: {"cantidad": total, "dias": dias_al_primer_requerimiento}}.
    """
    necesidades = {}
    for p in pronosticos:
        if p["cantidad"] < 0:
            raise ValueError("La demanda prevista no puede ser negativa")
        for componente, por_unidad in bom.items():
            actual = necesidades.setdefault(
                componente, {"cantidad": 0, "dias": p["dias_hasta_necesidad"]}
            )
            actual["cantidad"] += p["cantidad"] * por_unidad
            actual["dias"] = min(actual["dias"], p["dias_hasta_necesidad"])
    return necesidades


def evaluar_componente(componente, necesidad, dias, stock, en_transito,
                       lead_time, stock_seguridad=0, capacidad_abasto=None):
    """Reglas del sistema experto para un componente."""
    disponible = stock + en_transito
    neto = necesidad + stock_seguridad - disponible
    dias_para_ordenar = dias - lead_time

    recomendacion = {
        "componente": componente,
        "necesidad": necesidad,
        "disponible": disponible,
        "lead_time": lead_time,
        "dias_para_ordenar": dias_para_ordenar,
        "estado": "OK",
        "accion": "MANTENER",
        "cantidad_recomendada": 0,
        "escalar": False,
        "motivo": "Inventario suficiente para la demanda prevista",
    }

    if neto > 0:
        recomendacion.update(
            estado="FALTANTE",
            accion="COMPRAR",
            cantidad_recomendada=neto,
            motivo=f"Faltan {neto} unidades para cubrir la demanda",
        )
        if dias_para_ordenar < 0:
            recomendacion.update(
                accion="COMPRA URGENTE",
                escalar=True,
                motivo=(f"Faltan {neto} unidades y el lead time ({lead_time} d) "
                        f"supera los {dias} d disponibles"),
            )
        if capacidad_abasto is not None and neto > capacidad_abasto:
            recomendacion.update(
                escalar=True,
                motivo=(f"La cantidad requerida ({neto}) supera la capacidad "
                        f"de abasto ({capacidad_abasto})"),
            )
    elif necesidad > 0 and disponible > necesidad * FACTOR_SOBRESTOCK:
        recomendacion.update(
            estado="SOBRESTOCK",
            accion="NO COMPRAR",
            motivo="Inventario muy por encima de la demanda prevista",
        )
    return recomendacion


def planificar(pronosticos, bom, inventario, lead_times,
               stock_seguridad=None, capacidad_abasto=None):
    """Genera las recomendaciones para todos los componentes de la BOM."""
    stock_seguridad = stock_seguridad or {}
    capacidad_abasto = capacidad_abasto or {}
    necesidades = calcular_necesidades(pronosticos, bom)

    resultados = []
    for componente, datos in necesidades.items():
        inv = inventario.get(componente, {})
        resultados.append(
            evaluar_componente(
                componente,
                datos["cantidad"],
                datos["dias"],
                inv.get("stock", 0),
                inv.get("en_transito", 0),
                lead_times.get(componente, 0),
                stock_seguridad.get(componente, 0),
                capacidad_abasto.get(componente),
            )
        )
    orden = {"FALTANTE": 0, "SOBRESTOCK": 1, "OK": 2}
    return sorted(resultados, key=lambda r: (orden[r["estado"]], not r["escalar"]))


def main():
    pronosticos = [{"producto": "Gaming PC", "periodo": "2026-12",
                    "cantidad": 100, "dias_hasta_necesidad": 30}]
    inventario = {
        "CPU Ryzen 7": {"stock": 40, "en_transito": 10},
        "Motherboard B650": {"stock": 90, "en_transito": 20},
        "RAM 16GB DDR5": {"stock": 300, "en_transito": 0},
        "SSD 1TB NVMe": {"stock": 100, "en_transito": 0},
        "Power Supply 750W": {"stock": 60, "en_transito": 0},
        "Graphics Card RTX": {"stock": 20, "en_transito": 0},
    }
    lead_times = {
        "CPU Ryzen 7": 10, "Motherboard B650": 12, "RAM 16GB DDR5": 7,
        "SSD 1TB NVMe": 7, "Power Supply 750W": 14, "Graphics Card RTX": 45,
    }
    for r in planificar(pronosticos, BOM_GAMING_PC, inventario, lead_times):
        marca = " [ESCALAR]" if r["escalar"] else ""
        print(f'{r["componente"]:<20} {r["estado"]:<11} {r["accion"]:<15}'
              f' cant={r["cantidad_recomendada"]:<4}{marca}  {r["motivo"]}')


if __name__ == "__main__":
    main()
