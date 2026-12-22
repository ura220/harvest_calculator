"""База и поправки прошлой модели (коммит ceba565). Нужны только опытам с NPK, калькулятор их не использует."""

import csv
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parents[1] / "data"


def read_csv(name):
    with open(DATA / name, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_base(crop):
    """Средняя урожайность фермеров края за 2020–2024 годы, т/га."""
    values = [float(row["yield_c_ha"]) for row in read_csv("krasnodar_yields.csv")
              if row["crop"] == crop and row["farm_type"] == "farmers" and 2020 <= int(row["year"]) <= 2024]
    return round(mean(values) / 10, 2)


def load_coefficients(crop):
    """Поправки: {параметр: {вариант: число}}."""
    coefficients = {}
    for row in read_csv("coefficients.csv"):
        if row["crop"] == crop and row["coefficient"]:
            coefficients.setdefault(row["factor"], {})[row["option"]] = float(row["coefficient"])
    return coefficients


CROPS = ("winter_wheat", "sunflower")
BASE = {crop: load_base(crop) for crop in CROPS}
COEFFICIENTS = {crop: load_coefficients(crop) for crop in CROPS}
