"""Автотесты формул. Запуск: pytest"""

from statistics import median

import pytest

from calc import (
    COEFFICIENTS, CROPS, DISTRICTS, SCENARIOS, SEASONS, calc_farm, calc_field,
    calc_money, calc_storage, missing_data, money_by_crop, read_csv,
)
from checks import EXAMPLE, run_checks


@pytest.mark.parametrize("check", run_checks(), ids=lambda check: check["title"])
def test_required_checks(check):
    assert check["actual"] == check["expected"]


def test_scenarios_match_docs():
    totals = [round(calc_farm(EXAMPLE, scenario)["total"], 1) for scenario in SCENARIOS]
    assert totals == [795.6, 827.9, 857.8]


def test_drought_is_the_worst_of_ten_years():
    for crop in CROPS:
        yields = [
            float(row["yield_c_ha"]) for row in read_csv("krasnodar_yields.csv")
            if row["crop"] == crop and row["farm_type"] == "farmers" and 2015 <= int(row["year"]) <= 2024
        ]
        assert COEFFICIENTS[crop]["weather"]["Засуха"] == round(min(yields) / median(yields), 4)
    assert round(calc_farm(EXAMPLE, "Засуха")["total"], 1) == 659.6


def test_unknown_area_gives_yield_without_harvest():
    result = calc_field({**EXAMPLE[0], "area": None})
    assert result["harvest"] is None
    assert result["yield"] > 0


def test_missing_factor_shows_range():
    notes = missing_data({**EXAMPLE[0], "zone": None})
    assert [note["title"] for note in notes] == ["Зона"]
    assert notes[0]["min"] < notes[0]["max"]


def test_money():
    result = {"area": 100, "harvest": 700}
    money = calc_money(result, price=9_000, cost_per_ha=45_000)
    assert money["costs"] == 4_500_000
    assert money["revenue"] == 6_300_000
    assert money["profit"] == 1_800_000
    assert money["margin"] == pytest.approx(40)
    assert money["break_even"] == pytest.approx(5)


def test_fixed_cost_changes_profit_and_break_even():
    result = {"area": 100, "harvest": 700}
    money = calc_money(result, 9_000, 45_000, fixed_cost=90_000)
    assert money["costs"] == 4_590_000
    assert money["profit"] == 1_710_000
    assert money["break_even_tons"] == 510
    assert money["break_even"] == pytest.approx(5.1)
    assert money["margin"] == pytest.approx(1_710_000 / 4_590_000 * 100)


@pytest.mark.parametrize("season", SEASONS)
def test_fixed_cost_once_per_crop(season):
    farm = calc_farm([*EXAMPLE, EXAMPLE[0], {**EXAMPLE[0], "area": None}], season)
    prices = {"winter_wheat": 9_000, "sunflower": 21_750}
    costs = {"winter_wheat": 45_000, "sunflower": 48_797}
    before = money_by_crop(farm, prices, costs, {})
    after = money_by_crop(farm, prices, costs, {"winter_wheat": 90_000})
    assert after["winter_wheat"]["costs"] == 9_090_000
    assert after["winter_wheat"]["break_even"] == pytest.approx(5.05)
    assert after["winter_wheat"]["profit"] == pytest.approx(before["winter_wheat"]["profit"] - 90_000)
    assert after["sunflower"] == before["sunflower"]


def test_zero_price_and_missing_area():
    farm = calc_farm([EXAMPLE[0], {**EXAMPLE[1], "area": None}])
    money = money_by_crop(farm, {"winter_wheat": 0}, {"winter_wheat": 0},
                          {"winter_wheat": 100, "sunflower": 500})
    assert set(money) == {"winter_wheat"}
    assert money["winter_wheat"]["profit"] == -100
    assert money["winter_wheat"]["break_even"] is None
    assert money["winter_wheat"]["break_even_tons"] is None


def test_storage():
    assert calc_storage(700, 600) == {"stored": 600, "extra": 100, "free": 0}
    assert calc_storage(500, 600) == {"stored": 500, "extra": 0, "free": 100}


def test_every_district_has_known_zone():
    for crop in CROPS:
        assert set(DISTRICTS.values()) == set(COEFFICIENTS[crop]["zone"])
