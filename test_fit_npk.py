"""Подбор коэффициентов, проверка разделения опытов и пределов модели."""

from statistics import mean

import pytest

from scripts.fit_npk import (
    errors, external_pairs, fit, held_out, linear_yield, observations, response_ratio, thrace,
)


@pytest.mark.parametrize("crop,count,c,slope,mae", [
    ("winter_wheat", 22, 2.0710, 0.7392, 0.283),
    ("sunflower", 18, 3.2396, 1.2181, 0.090),
])
def test_coefficients_and_group_validation(crop, count, c, slope, mae):
    rows = list(observations(crop))
    assert len(rows) == count
    fitted = fit(rows)
    assert fitted[:2] == pytest.approx((c, slope), abs=0.00005)
    reports = list(held_out(rows))
    assert mean(e["линейная"] for _, _, e in reports) == pytest.approx(mae, abs=0.0005)
    assert not {r.source for r in external_pairs(crop)} & {r.source for r in rows}


def test_publication_weights_and_kuban_split():
    rows = list(observations("winter_wheat"))
    volgograd = [r for r in rows if r.source == "volgograd"]
    assert fit(rows + volgograd) == pytest.approx(fit(rows))
    results = {group: fitted for group, fitted, _ in held_out(rows)}
    assert set(results) == {"kuban", "volgograd"}
    assert results["kuban"] == pytest.approx(fit(volgograd))


def test_sunflower_preset_confounds_doses():
    rows = list(observations("sunflower"))
    assert len({(r.before, r.after) for r in rows}) == 1
    report = errors(rows, fit(rows))
    assert report["линейная"] == pytest.approx(report["средняя прибавка"])
    p_only = next(r for r in external_pairs("sunflower") if r.after == r.before)
    assert p_only.actual - p_only.control == pytest.approx(0.26)
    assert linear_yield(p_only.control, p_only.before, p_only.after, 1.2181) == p_only.control
    with pytest.raises(ValueError):
        fit([p_only])


def test_external_wheat():
    fitted = fit(list(observations("winter_wheat")))
    report = errors(list(external_pairs("winter_wheat")), fitted)
    assert report["линейная"] == pytest.approx(0.105, abs=0.0005)


def test_mitscherlich_scale_and_units():
    assert response_ratio(3, 0.8, 0.8) == 1
    with pytest.raises(ValueError):
        response_ratio(3, 0, 0.8)
    original, anchored, unchanged = zip(*thrace())
    assert len(original) == 76
    assert original[0] == pytest.approx(abs(2.799 * (1 - 10**(-0.09*6.96 - 0.117*3)) - 2.28))
    assert (mean(original), mean(anchored), mean(unchanged)) == pytest.approx(
        (0.495, 0.240, 0.422), abs=0.0005)
