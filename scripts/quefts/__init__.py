"""Python adaptation of Rquefts 1.2-8, GPL-3.0-or-later, see COPYING.

Original by Robert J. Hijmans, Pieter Pypers and Joost Wolff.
Массы сухого вещества и элементарных N, P, K выражены в кг/га.
"""

import csv
from dataclasses import dataclass
from math import isfinite
from pathlib import Path


Triple = tuple[float, float, float]
with Path(__file__).with_name("crops.csv").open(encoding="utf-8", newline="") as src:
    CROPS = {r["crop"].lower(): {k: float(v) for k, v in r.items() if k != "crop"}
             for r in csv.DictReader(src)}


def _validate(values):
    if any(not isinstance(x, (int, float)) or not isfinite(x) or x < 0 for x in values):
        raise ValueError("Ожидаются конечные неотрицательные значения")


def elements(n, p2o5, k2o):
    """Массы N, P₂O₅, K₂O → N, P, K. Килограммы действующего вещества на гектар."""
    _validate((n, p2o5, k2o))
    return n, p2o5 * 0.4364, k2o * 0.8301


def _interp(x, knots, values):
    if x <= knots[0]:
        return values[0]
    for i, right in enumerate(knots[1:]):
        if x < right:
            rate = (values[i+1] - values[i]) / (right - knots[i])
            return values[i] + (x - knots[i]) * rate
    return values[-1]


def soil_supply(*, ph_water, carbon_g_kg, k_mmol_kg, olsen_p_mg_kg,
                total_p_mg_kg=None, temperature_c=None):
    """nutSupply1, при передаче средней температуры сезона — nutSupply2.

    Требуются органический углерод, обменный K и элементарный P по Олсену.
    """
    ph, carbon = ph_water, carbon_g_kg
    _validate((ph, carbon, k_mmol_kg, olsen_p_mg_kg))
    if ph > 14:
        raise ValueError("pH должен быть от 0 до 14")
    if total_p_mg_kg is not None:
        _validate((total_p_mg_kg,))
    if temperature_c is None:
        n = 0.25 * (ph - 3) * 6.8 * carbon
        fp = 1 - 0.5 * (ph - 6)**2
        fk = 0.625 * (3.4 - 0.4 * ph)
    else:
        if total_p_mg_kg is None or not isfinite(temperature_c):
            raise ValueError("Для nutSupply2 нужны общий P и средняя температура сезона")
        n = _interp(ph, (4.7, 7), (0.4, 1)) * 2 * 2**((temperature_c - 9) / 9) * carbon
        fp = _interp(ph, (4.7, 5, 5.5, 6, 6.7, 7, 7.5, 8),
                     (0.02, 0.5, 0.875, 1, 1, 0.9775, 0.84, 0.02))
        fk = _interp(ph, (4.5, 5, 6, 6.8), (1, 0.8842312, 0.71, 0.6))
    p = fp * (0.35 * carbon if total_p_mg_kg is None else 0.014 * total_p_mg_kg) + 0.5 * olsen_p_mg_kg
    k = fk * 400 * k_mmol_kg / (2 + 0.9 * carbon)
    return max(0., n), max(0., p), max(0., k)


@dataclass(frozen=True)
class Result:
    supply: Triple
    uptake: Triple
    fertilizer_gap: Triple
    biomass: Triple  # листья, стебли, продуктивные органы

    @property
    def grain_kg_ha(self):
        return self.biomass[2]


@dataclass(frozen=True)
class _Nutrient:
    supply: float
    zero: float
    accumulation: float
    dilution: float
    gap: float
    min_veg: float


def _uptake(i, j):
    """Поглощение i с учётом доступности j."""
    available = j.supply - j.zero
    lower = j.accumulation / i.dilution
    upper = j.dilution / i.accumulation
    threshold = i.zero + j.accumulation * available / i.dilution
    if i.supply <= threshold:
        return i.supply
    if i.supply < i.zero + available * (2 * upper - lower):
        return i.supply - 0.25 * (i.supply - threshold)**2 / ((upper - lower) * available)
    return i.zero + j.dilution * available / i.accumulation


def _paired_yield(i, uptake, low_i, low_j, high_i, other_limit):
    """Одна из шести направленных пар элементов в Rquefts."""
    limit = min(high_i, other_limit)
    if high_i <= low_j or low_i >= limit:
        return limit
    if high_i == limit:
        limit = other_limit
    if low_j > limit:
        return limit
    offset = uptake - i.zero - low_j / i.dilution
    width = limit / i.accumulation - low_j / i.dilution
    return low_j + 2 * (limit - low_j) * offset / width - (limit - low_j) * offset**2 / width**2


def run(crop, *, soil, fertilizer, attainable, days=120, recovery=(0.5, 0.1, 0.5)):
    """QUEFTS. soil — поступление N/P/K за 120 дней без удобрений.

    fertilizer — доза N/P/K до усвоения. attainable — достижимые сухие массы
    листьев, стеблей, урожая при достаточном питании. Все тройки в кг/га.
    """
    if crop.lower() not in CROPS:
        raise ValueError(f"Нет профиля QUEFTS для {crop}")
    params = CROPS[crop.lower()]
    for triple in (soil, fertilizer, attainable, recovery):
        if len(triple) != 3:
            raise ValueError("Ожидаются три значения")
        _validate(triple)
    _validate((days,))
    leaves, stems, store = attainable
    if not leaves or not days or not all(0 < x <= 1 for x in recovery):
        raise ValueError("Нужны положительные масса листьев, длина сезона и усвоение до 1")
    target = store if store > 200 else stems if stems > 200 else max(5., leaves)
    # В точке 360 используем табличное 2, см. docs/quefts.md.
    season = _interp(days, (0, 40, 80, 120, 240, 360, 1000), (0, .4, .7, 1, 1.6, 2, 2))
    nutrients = []
    for key, base, dose, rec in zip("NPK", soil, fertilizer, recovery):
        fix = params["Nfix"] if key == "N" else 0.
        vmin, vmax = params[key+"minVeg"], params[key+"maxVeg"]
        gmin, gmax = params[key+"minStore"], params[key+"maxStore"]
        zero = params["Yzero"] * (1-fix) * (vmax + 2*vmin) / 3 if store > 200 else 0.
        supply = base * season + dose * rec
        high = (vmax * (leaves + stems) + gmax * store) * (1-fix)
        low = (vmin * (leaves + stems) + gmin * store) * (1-fix)
        balanced = 0 if fix else ((vmin + vmax) * (leaves + stems) + (gmin + gmax) * store) / 2
        nutrients.append(_Nutrient(supply, zero, target / max(.1, high - zero),
                                   target / max(.1, low - zero), max(0., (balanced - supply) / rec),
                                   vmin * (1-fix)))

    uptake = tuple(max(0., min(_uptake(i, j) for j in nutrients if j is not i)) for i in nutrients)
    usable = [max(0., u - i.zero) for i, u in zip(nutrients, uptake)]
    low = [i.accumulation * u for i, u in zip(nutrients, usable)]
    high = [i.dilution * u for i, u in zip(nutrients, usable)]
    pairs = ((0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1))
    estimates = [_paired_yield(nutrients[i], uptake[i], low[i], low[j], high[i],
                               min(high[j], high[3-i-j], target)) for i, j in pairs]
    production = min(target, *high, sum(estimates) / 6)
    if store > 200:
        veg = (leaves + stems - params["Yzero"]) * production / store + params["Yzero"]
        if production <= 0:
            veg = min(params["Yzero"], *(u / (0.333 * 3 * i.min_veg) for i, u in zip(nutrients, uptake)))
        leaf = leaves / (leaves + stems) * veg
        biomass = leaf, stems / leaves * leaf, production
    elif stems > 200:
        biomass = leaves / stems * production, production, store / stems * production
    else:
        biomass = production, stems / leaves * production, store / leaves * production
    return Result(tuple(i.supply for i in nutrients), uptake, tuple(i.gap for i in nutrients), biomass)
