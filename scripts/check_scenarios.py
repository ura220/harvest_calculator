"""Reproduce the seasonal factors and the two-field example in docs/parameters.md."""

import csv
from decimal import Decimal
from pathlib import Path
from statistics import mean, quantiles

DATA = Path(__file__).resolve().parents[1] / "data"
SOURCE = "https://www.fedstat.ru/indicator/31533"
YEARS = range(2015, 2025)
SCENARIOS = ("Неблагоприятный", "Базовый", "Благоприятный")
FIELDS = {
    "winter_wheat": (100, "Центральная", "Обыкновенный чернозём", "Безостая 100", "N80P60K40"),
    "sunflower": (50, "Северная", "Обыкновенный чернозём", "Раннеспелый гибрид или среднеспелый сорт", "N20P30"),
}


def read(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def series(rows, crop):
    values = {}
    for row in rows:
        if (row["crop"], row["farm_type"], row["status"], row["source"]) != (
            crop, "farmers", "official", SOURCE
        ):
            continue
        year = int(row["year"])
        if year not in YEARS:
            continue
        value = Decimal(row["yield_c_ha"])
        if year in values or not value.is_finite() or value <= 0:
            raise ValueError(f"{crop}: invalid or duplicate observation for {year}")
        values[year] = value
    missing = set(YEARS) - values.keys()
    if missing:
        raise ValueError(f"{crop}: missing years {sorted(missing)}")
    return [values[y] for y in YEARS]


def factors(values):
    quartiles = quantiles(values, n=4, method="inclusive")
    return [(q, round(q / quartiles[1], 4)) for q in quartiles]


def main():
    rows = read("krasnodar_yields.csv")
    coeff = {}
    for row in read("coefficients.csv"):
        key = row["crop"], row["factor"], row["option"]
        if key in coeff:
            raise ValueError(f"Duplicate coefficient {key}")
        coeff[key] = row

    totals = {name: Decimal(0) for name in SCENARIOS}
    for crop, (area, *options) in FIELDS.items():
        values = series(rows, crop)
        base = round(mean(values[-5:]) / 10, 2)
        for factor, option in zip(("zone", "soil", "variety", "fertilizer"), options):
            base *= Decimal(coeff[crop, factor, option]["coefficient"])
        for name, (q, k) in zip(SCENARIOS, factors(values)):
            row = coeff[crop, "weather", name]
            actual = Decimal(row["source_yield_c_ha"]), Decimal(row["coefficient"]), row["source"]
            if actual != (q, k, SOURCE):
                raise ValueError(f"{crop} {name}: expected {q} c/ha, k={k}, {SOURCE}")
            tonnes = base * area * k
            totals[name] += tonnes
            print(f"{crop} {name}: {q} c/ha, k={k}, {tonnes:.1f} t")
    for name, total in totals.items():
        print(f"{name}: {total:.1f} t")


if __name__ == "__main__":
    main()
