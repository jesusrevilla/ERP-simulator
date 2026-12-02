import pytest

from PRICECASCADE_178508.agent import (
    Item,
    margin_pct,
    minimum_price,
    valuation_cost,
    evaluate_item,
    optimize_prices_lp,
    optimize_discount_cascade,
    run_agent,
    sample_items
)


def test_margin_calculation():
    assert margin_pct(125, 100) == pytest.approx(20.0)


def test_minimum_price_calculation():
    assert minimum_price(100, 20) == pytest.approx(125.0)


def test_moving_average_valuation():
    item = Item(
        "RAM01",
        "Memoria RAM",
        100,
        150,
        valuation_method="MOVING_AVERAGE",
        average_cost=120
    )

    assert valuation_cost(item) == 120


def test_price_below_cost():
    item = Item(
        "SSD01",
        "SSD 1TB",
        120,
        100,
        min_margin_pct=10
    )

    result = evaluate_item(item)

    assert result.status == "RECHAZADO"


def test_linear_programming():
    item = Item(
        "CPU01",
        "Procesador",
        100,
        110,
        min_margin_pct=20,
        market_price_cap=160
    )

    prices = optimize_prices_lp([item])

    assert prices["CPU01"] >= 125
    assert prices["CPU01"] <= 160


def test_infeasible_market_price():
    item = Item(
        "CPU02",
        "Procesador",
        100,
        120,
        min_margin_pct=30,
        market_price_cap=120
    )

    with pytest.raises(ValueError):
        optimize_prices_lp([item])


def test_simulated_annealing():
    item = Item(
        "RAM02",
        "Memoria RAM",
        100,
        200,
        min_margin_pct=20,
        discount_pct=5,
        max_discount_pct=15
    )

    discounts = optimize_discount_cascade(
        [item],
        iterations=200,
        seed=1
    )

    assert 0 <= discounts["RAM02"] <= 15

    net_price = 200 * (1 - discounts["RAM02"] / 100)

    assert net_price >= 125 - 0.01


def test_complete_agent():
    results = run_agent(sample_items())

    assert len(results) == 3

    for result in results:
        assert result.status in [
            "APROBADO",
            "REQUIERE_AUTORIZACION",
            "RECHAZADO"
        ]
