"""Проверки учебного баланса и поправки NPK вне расчёта сайта."""

import pytest

from scripts.npk_experiment import (
    DOSES, PRESET, REFERENCE, REMOVAL, SOIL, adjusted_yield, compare_wheat, estimate,
)
from scripts.soil_example import balance


WHEAT = "winter_wheat"
DOSE = (80, 60, 40)


def test_units_and_fertilizer_added_once():
    rows = balance(REMOVAL[WHEAT], SOIL, PRESET, DOSE, (0.25, 0.225, 0.125),
                   (0.65, 0.175, 0.55), 20, 1.25, 5)
    # 2,5 млн кг почвы на гектар, 1 мг/кг даёт 2,5 кг/га.
    assert rows["n"] == pytest.approx((113.75, 80.4375, 84.5625, 80.4375 / 33))
    assert rows["p2o5"] == pytest.approx((57.5, 23.4375, 28.5625, 23.4375 / 10.4))
    assert rows["k2o"] == pytest.approx((626.25, 100.28125, 8.21875, 100.28125 / 21.7))


@pytest.mark.parametrize("crop,control,base", [(WHEAT, 5.08, 6), ("sunflower", 2.47, 2.73)])
def test_control_and_reference(crop, control, base):
    assert adjusted_yield(base, estimate(crop, (0, 0, 0))) == pytest.approx(control)
    result = estimate(crop, DOSES[crop][REFERENCE[crop]])
    assert result["factor"] == pytest.approx(1)
    assert adjusted_yield(4, result) == pytest.approx(4)


def test_minimum_changes_the_factor_without_capping_tonnage():
    result = estimate(WHEAT, DOSE)
    assert result["minimum"] == result["indices"]["p2o5"]
    assert result["minimum"] == pytest.approx(2.253606, abs=1e-6)
    assert 6 * result["ratio"] == pytest.approx(8.197, abs=0.001)
    assert adjusted_yield(6, result) == pytest.approx(6.705, abs=0.001)
    assert estimate(WHEAT, (100, 60, 40))["factor"] == result["factor"]
    assert estimate(WHEAT, (80, 65, 40))["factor"] > result["factor"]
    richer = estimate(WHEAT, (80, 80, 40))
    assert richer["minimum"] == richer["indices"]["n"]


@pytest.mark.parametrize("crop,dose", [(WHEAT, DOSE), ("sunflower", (20, 30, 0))])
def test_fixed_reference_across_soils(crop, dose):
    low, middle, high = [estimate(crop, dose, soil) for soil in ((41, 16, 201), PRESET, (50, 30, 300))]
    assert low["factor"] < middle["factor"] <= high["factor"]
    assert high["boundary"] == "верхняя"


def test_bounds_are_visible_even_for_extreme_inputs():
    low = estimate(WHEAT, (0, 0, 0), (0, 0, 0))
    high = estimate(WHEAT, (500, 500, 500))
    assert low["boundary"] == "нижняя"
    assert low["factor"] == pytest.approx(5.08 / 6)
    assert high["boundary"] == "верхняя"
    assert high["factor"] == pytest.approx(6.85 / 6)
    for result in (low, high):
        with pytest.raises(ValueError, match="за пределами"):
            adjusted_yield(6, result)


@pytest.mark.parametrize("triple", [(1, 2), (-1, 2, 3), (None, 2, 3), (1, float("nan"), 3), (1, 2, float("inf"))])
def test_bad_inputs_do_not_turn_into_zero(triple):
    with pytest.raises(ValueError):
        estimate(WHEAT, triple)
    with pytest.raises(ValueError):
        estimate(WHEAT, DOSE, triple)


def test_other_trial_excludes_reference_from_mean_error():
    errors = compare_wheat()
    assert errors["без поправки"] == pytest.approx((0.37 + 0.52 + 0.15) / 3)
    assert errors["поправка"] == pytest.approx(0.532, abs=0.001)
    assert errors["отношение"] == pytest.approx(2.882, abs=0.001)
