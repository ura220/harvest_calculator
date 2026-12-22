"""Проверка расчёта по трём элементам и разделения групп опытов."""

from dataclasses import replace
from math import exp

import pytest

from scripts.fit_npk import observations
from scripts.geometric_npk import (
    EQUAL, Geometric, calibrate, cross_validation, sadievo, summary, weights,
)


def test_control_and_single_nutrient():
    row = dict(sadievo("sunflower"))["P"]
    model = Geometric(EQUAL, (1., 1., 1.))
    assert model.predict(replace(row, treated=row.initial)) == row.control
    expected = (1 - exp(-row.treated[1])) / (1 - exp(-row.initial[1]))
    assert model.predict(row) == pytest.approx(row.control * expected**(1/3))
    assert Geometric((1, 0, 0), (1., 1., 1.)).predict(row) == row.control


def test_no_information_about_potassium_response():
    rows = list(observations("sunflower"))
    assert all(r.initial[2] == r.treated[2] for r in rows)
    models, _ = calibrate(rows)
    chosen = models["взвешенные"]
    low, high = (replace(chosen, rates=(*chosen.rates[:2], c)) for c in (0.05, 20.))
    assert all(low.predict(r) == high.predict(r) for r in rows)
    k_only = dict(sadievo("sunflower"))["K"]
    assert low.predict(k_only) - high.predict(k_only) > 38


@pytest.mark.parametrize("crop,mae", [("winter_wheat", 0.446), ("sunflower", 0.155)])
def test_leave_group_out(crop, mae):
    rows = list(observations(crop))
    reports = list(cross_validation(rows))
    result = summary(reports)
    assert result["взвешенные"] == pytest.approx(mae, abs=0.0005)
    assert result["линейная"] < result["взвешенные"]
    # Урожай проверяемой группы не влияет на её параметры.
    group, model, _ = reports[0]
    changed = [replace(r, actual=99.) if r.group == group else r for r in rows]
    assert next(cross_validation(changed))[1] == model


def test_multiplicative_identity_and_observed_difference():
    trial = dict(sadievo("sunflower"))
    model = Geometric((.25, .25, .5), (1., 2., 3.))
    assert model.predict(trial["NK"]) == pytest.approx(
        model.predict(trial["N"]) * model.predict(trial["K"]) / 100)
    assert trial["NK"].actual < trial["N"].actual
    assert trial["NPK"].actual > trial["NP"].actual


def test_grid_and_constraints():
    assert len(set(weights(12))) == 91
    with pytest.raises(ValueError):
        Geometric((1., 1., -1.), (1., 1., 1.))
    with pytest.raises(ValueError):
        Geometric(EQUAL, (1., 0., 1.))
    with pytest.raises(ValueError):
        calibrate([])
