"""
PRICECASCADE & VALUATION OPTIMIZER
Autor: Bryhan Eduardo Guzman Martinez
Matricula: 178508

Agente de optimizacion de precios, margenes y descuentos.
"""

from dataclasses import dataclass, asdict
from typing import Iterable
import random
import math


@dataclass
class Item:
    sku: str
    description: str
    standard_cost: float
    list_price: float
    min_margin_pct: float = 20.0
    valuation_method: str = "STANDARD"
    average_cost: float = None
    market_price_cap: float = None
    demand_weight: float = 1.0
    discount_pct: float = 0.0
    max_discount_pct: float = 15.0


@dataclass
class Evaluation:
    sku: str
    valuation_cost: float
    current_margin_pct: float
    suggested_list_price: float
    suggested_discount_pct: float
    suggested_margin_pct: float
    status: str
    messages: list


def valuation_cost(item):
    method = item.valuation_method.upper()

    if method == "FIFO":
        return float(item.standard_cost)

    if method in ("MOVING_AVERAGE", "PROMEDIO_MOVIL"):
        return float(
            item.average_cost
            if item.average_cost is not None
            else item.standard_cost
        )

    if method in ("STANDARD", "ESTANDAR"):
        return float(item.standard_cost)

    raise ValueError("Metodo de valoracion no soportado")


def margin_pct(price, cost):
    if price <= 0:
        return -100.0

    return ((price - cost) / price) * 100


def minimum_price(cost, margin):
    if not 0 <= margin < 100:
        raise ValueError("Margen minimo invalido")

    return cost / (1 - margin / 100)


def optimize_prices_lp(items):
    """
    Programacion Lineal:
    Maximiza la contribucion ponderada respetando
    margen minimo y precio maximo competitivo.
    """

    items = list(items)

    try:
        import pulp

        model = pulp.LpProblem(
            "PRICECASCADE",
            pulp.LpMaximize
        )

        variables = {}

        for index, item in enumerate(items):
            cost = valuation_cost(item)
            floor = minimum_price(
                cost,
                item.min_margin_pct
            )

            cap = (
                item.market_price_cap
                if item.market_price_cap is not None
                else max(item.list_price * 1.5, floor)
            )

            if cap < floor:
                raise ValueError(
                    f"{item.sku}: precio maximo insuficiente"
                )

            variables[item.sku] = pulp.LpVariable(
                f"price_{index}",
                lowBound=floor,
                upBound=cap
            )

        model += pulp.lpSum(
            max(0.0001, item.demand_weight)
            * (
                variables[item.sku]
                - valuation_cost(item)
            )
            for item in items
        )

        model.solve(pulp.PULP_CBC_CMD(msg=False))

        if pulp.LpStatus[model.status] != "Optimal":
            raise RuntimeError("No se encontro solucion optima")

        return {
            sku: float(pulp.value(variable))
            for sku, variable in variables.items()
        }

    except ImportError:
        # Solucion analitica para el modelo lineal separable.
        result = {}

        for item in items:
            cost = valuation_cost(item)
            floor = minimum_price(
                cost,
                item.min_margin_pct
            )

            cap = (
                item.market_price_cap
                if item.market_price_cap is not None
                else max(item.list_price * 1.5, floor)
            )

            if cap < floor:
                raise ValueError(
                    f"{item.sku}: precio maximo insuficiente"
                )

            result[item.sku] = cap

        return result



def optimize_discount_cascade(
    items,
    base_prices=None,
    iterations=3000,
    seed=178508
):
    """
    Enfriamiento Simulado para optimizar descuentos
    tomando como base los precios previamente optimizados.
    """

    items = list(items)
    rng = random.Random(seed)

    if base_prices is None:
        base_prices = {
            item.sku: item.list_price
            for item in items
        }

    current = {item.sku: 0.0 for item in items}

    def score(candidate):
        total = 0.0

        for item in items:
            cost = valuation_cost(item)
            base_price = base_prices[item.sku]

            discount = candidate[item.sku]
            net_price = base_price * (1 - discount / 100)

            floor = minimum_price(
                cost,
                item.min_margin_pct
            )

            total += max(0.0001, item.demand_weight) * discount

            if net_price < floor:
                total -= 1000 * (floor - net_price)

        return total

    best = current.copy()
    current_score = score(current)
    best_score = current_score

    for step in range(iterations):
        temperature = max(
            0.05,
            10 * (1 - step / max(1, iterations))
        )

        sku = rng.choice(list(current.keys()))
        item = next(x for x in items if x.sku == sku)

        proposal = current.copy()

        proposal[sku] = min(
            item.max_discount_pct,
            max(0, proposal[sku] + rng.uniform(-2, 2))
        )

        proposed_score = score(proposal)
        delta = proposed_score - current_score

        if (
            delta >= 0
            or rng.random() < math.exp(delta / temperature)
        ):
            current = proposal
            current_score = proposed_score

        if current_score > best_score:
            best = current.copy()
            best_score = current_score

    return best


def evaluate_item(
    item,
    suggested_price=None,
    suggested_discount=None
):
    cost = valuation_cost(item)

    current_net = (
        item.list_price
        * (1 - item.discount_pct / 100)
    )

    current_margin = margin_pct(current_net, cost)

    price = (
        suggested_price
        if suggested_price is not None
        else item.list_price
    )

    discount = (
        suggested_discount
        if suggested_discount is not None
        else item.discount_pct
    )

    net_price = price * (1 - discount / 100)
    new_margin = margin_pct(net_price, cost)

    messages = []

    if item.list_price < cost:
        messages.append("Precio inferior al costo de valoracion")

    if current_margin < item.min_margin_pct:
        messages.append("Margen actual insuficiente")

    if discount > item.max_discount_pct:
        messages.append("Descuento requiere autorizacion")

    if new_margin < item.min_margin_pct:
        messages.append("Propuesta inferior al margen minimo")

    if (
        item.market_price_cap is not None
        and price > item.market_price_cap
    ):
        messages.append("Precio superior al limite competitivo")

    if discount > item.max_discount_pct:
        status = "REQUIERE_AUTORIZACION"

    elif (
        new_margin < item.min_margin_pct
        or (
            item.market_price_cap is not None
            and price > item.market_price_cap
        )
    ):
        status = "RECHAZADO"

    else:
        status = "APROBADO"

    return Evaluation(
        sku=item.sku,
        valuation_cost=cost,
        current_margin_pct=current_margin,
        suggested_list_price=price,
        suggested_discount_pct=discount,
        suggested_margin_pct=new_margin,
        status=status,
        messages=messages
    )


def run_agent(items):
    items = list(items)

    prices = optimize_prices_lp(items)

    discounts = optimize_discount_cascade(
        items,
        base_prices=prices
    )

    return [
        evaluate_item(
            item,
            prices[item.sku],
            discounts[item.sku]
        )
        for item in items
    ]

def sample_items():
    return [
        Item(
            "CPU-R7",
            "Procesador Ryzen 7",
            2500,
            2900,
            20,
            "STANDARD",
            market_price_cap=3400,
            demand_weight=10
        ),
        Item(
            "RAM-DDR5",
            "Memoria RAM DDR5",
            900,
            1050,
            18,
            "MOVING_AVERAGE",
            average_cost=940,
            market_price_cap=1250,
            demand_weight=20
        ),
        Item(
            "SSD-1TB",
            "SSD NVMe 1TB",
            1100,
            1080,
            22,
            "FIFO",
            market_price_cap=1500,
            demand_weight=8
        )
    ]


if __name__ == "__main__":
    results = run_agent(sample_items())

    print("\nPRICECASCADE & VALUATION OPTIMIZER")
    print("=" * 55)

    for result in results:
        print(asdict(result))
        print("-" * 55)
