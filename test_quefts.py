"""Проверки по результатам C++ и R из CRAN Rquefts 1.2-8."""

import csv
from dataclasses import replace
from statistics import mean

import pytest

from scripts.check_quefts import scenario, thrace
from scripts.fit_npk import observations, external_pairs
from scripts.geometric_npk import sadievo
from scripts.quefts import elements, run, soil_supply
from scripts.quefts.verify import FIXTURE, INPUTS, OUTPUTS, python_result


def fixtures(path):
    with path.open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


@pytest.mark.parametrize("row", fixtures(FIXTURE), ids=lambda r: r["crop"] + "-" + r["days"])
def test_cpp_results(row):
    inputs = (row["crop"], *(float(row[key]) for key in INPUTS[1:]))
    expected = tuple(float(row[key]) for key in OUTPUTS)
    assert python_result(inputs) == pytest.approx(expected, abs=1e-8, rel=0)


@pytest.mark.parametrize("r", fixtures(FIXTURE.with_name("reference_soil.csv")))
def test_original_r_soil_functions(r):
    result = soil_supply(ph_water=float(r["ph"]), carbon_g_kg=float(r["carbon"]),
                         k_mmol_kg=float(r["k"]), olsen_p_mg_kg=float(r["p"]),
                         total_p_mg_kg=float(r["total"]) if r["total"] else None,
                         temperature_c=float(r["temp"]) if r["temp"] else None)
    expected = tuple(float(r[key + "_base_supply"]) for key in "NPK")
    assert result == pytest.approx(expected, abs=1e-9, rel=0)


def test_units_and_season_adjustment():
    assert elements(80, 60, 40) == pytest.approx((80, 26.184, 33.204))
    for days, factor in [(120, 1), (180, 1.3), (360, 2), (361, 2)]:
        result = run("wheat", soil=(60, 10, 60), fertilizer=(60, 10, 60),
                     attainable=(2500, 2500, 5000), days=days)
        assert result.supply == pytest.approx((60*factor + 30, 10*factor + 1, 60*factor + 30))
        assert 0 < result.grain_kg_ha <= 5000


@pytest.mark.parametrize("soil", [(1, 2), (-1, 1, 1), (1, float("nan"), 1), (1, None, 1)])
def test_invalid_supply(soil):
    with pytest.raises(ValueError):
        run("wheat", soil=soil, fertilizer=(0, 0, 0), attainable=(2000, 3000, 5000))


def test_missing_lab_analysis_and_zero_control():
    with pytest.raises(ValueError):
        soil_supply(ph_water=6, carbon_g_kg=10, k_mmol_kg=1, olsen_p_mg_kg=1, temperature_c=20)
    model = replace(scenario("sunflower"), soil=(0, 0, 0))
    with pytest.raises(ValueError):
        model.ratio((0, 0, 0), (20, 30, 0))


@pytest.mark.parametrize("crop,n", [("winter_wheat", 26), ("sunflower", 23)])
def test_controls_and_no_treatment_leakage(crop, n):
    model = scenario(crop)
    rows = list(observations(crop)) + list(external_pairs(crop))
    assert len(rows) == n
    for r in rows:
        assert r.control_dose == ((0, 20, 0) if r.source == "volgograd" else (0, 0, 0))
        assert model.calibrated(replace(r, dose=r.control_dose)) == pytest.approx(r.control)
        assert model.calibrated(r) == model.calibrated(replace(r, actual=99))
        assert model.predict(replace(r, dose=r.control_dose)) == pytest.approx(r.control)
    assert len(list(sadievo(crop))) == 7


def test_thrace_units():
    errors = list(thrace(scenario("sunflower")))
    assert len(errors) == 76
    assert mean(x[0] for x in errors) == pytest.approx(0.173, abs=0.0005)
