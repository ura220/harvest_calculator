"""Контрольные числа из полевых опытов, см. docs/npk-trials.md."""

import pytest

from scripts.check_npk_trials import TRIALS, evaluate, predict_pair, regional_check, scenarios
from scripts.soil_example import read


def pairs(trial):
    return [r for r in read("npk_pairs.csv") if r["trial"] == trial]


@pytest.mark.parametrize("trial,count,gain,mae", [
    ("volgograd", 16, 0.564, 0.143),
    ("saratov", 4, 0.084, 0.261),
    ("vniimk", 12, 0.293, 0.078),
])
def test_paired_results(trial, count, gain, mae):
    report = evaluate(pairs(trial), next(scenarios(None))[1])
    assert report["covered"] == count
    assert report["gain"] == pytest.approx(gain, abs=0.0005)
    assert report["mae"] == pytest.approx(mae, abs=0.0005)


def test_wheat_control_includes_phosphorus():
    rows = pairs("volgograd")
    profile = (59, 23, 342.5, 1.16)
    control = dict(rows[0], n="0")
    assert predict_pair(control, profile) == float(control["control_t_ha"])
    assert predict_pair(rows[0], profile) == predict_pair(rows[2], profile)
    assert evaluate(rows, profile)["gain"] == pytest.approx(0.343, abs=0.0005)


def test_outside_range_is_not_a_zero_gain():
    assert evaluate(pairs("saratov"), (67, 25, 345, 1.25)) == {
        "covered": 0, "gain": None, "mae": None,
    }


def test_krasnodar_uses_only_preset_and_no_control_for_absolute_estimate():
    rows = pairs("vniimk")
    assert len(list(scenarios(TRIALS["vniimk"][2]))) == 1
    control, treatment = regional_check(rows)
    assert control[1] == pytest.approx(2.39 * 2.47 / 2.73)
    assert treatment[1] == pytest.approx(2.39)
    assert treatment[2] == pytest.approx(3.04917, abs=0.00001)
