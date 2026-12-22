"""Учебный баланс N, P₂O₅, K₂O. Не используется в прогнозе NiceGUI."""

import csv
from math import isfinite
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "research"


def read(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def balance(removal, soil, concentration, fertilizer, soil_fractions,
            fertilizer_fractions, depth_cm, density_g_cm3, target_t_ha):
    """Запас, доступно и дефицит (кг/га), индекс обеспеченности (т/га).

    Порядок троек — N, P₂O₅, K₂O. Цель нужна только для расчёта дефицита.
    """
    for values in (concentration, fertilizer, soil_fractions, fertilizer_fractions):
        if len(values) != 3 or any(v is None or not isfinite(v) or v < 0 for v in values):
            raise ValueError("Нужны три неотрицательных значения N, P₂O₅, K₂O")
    if max(*soil_fractions, *fertilizer_fractions) > 1:
        raise ValueError("Доли использования должны быть в пределах 0–1")
    if any(not isfinite(v) or v <= 0 for v in (depth_cm, density_g_cm3)):
        raise ValueError("Глубина и плотность должны быть положительными")
    if not isfinite(target_t_ha) or target_t_ha < 0:
        raise ValueError("Недопустимая целевая урожайность")
    result = {}
    for i, element in enumerate(("n", "p2o5", "k2o")):
        key = "n_hydrolysable" if element == "n" else element
        low = float(soil[key + "_min_pct"]) / 100
        high = float(soil[key + "_max_pct"]) / 100
        if not low <= soil_fractions[i] <= high:
            raise ValueError(f"{element}: доля использования из почвы вне справочного интервала")
        stock = 0.1 * depth_cm * density_g_cm3 * concentration[i]
        available = stock * soil_fractions[i] + fertilizer[i] * fertilizer_fractions[i]
        per_tonne = float(removal[element + "_kg_t"])
        if not isfinite(per_tonne) or per_tonne <= 0:
            raise ValueError(f"{element}: нужен положительный вынос на тонну")
        gap = max(0, target_t_ha * per_tonne - available)
        result[element] = stock, available, gap, available / per_tonne
    return result


if __name__ == "__main__":
    crops = {row["crop"]: row for row in read("crop_removal.csv")}
    soils = {row["soil"]: row for row in read("soil_recovery.csv")}
    soil = soils["Чернозёмы карбонатные"]
    # Одинаковые учебные условия для сравнения расчётов, не норма внесения.
    for crop, target in [("winter_wheat", 5), ("sunflower", 2)]:
        result = balance(
            crops[crop], soil, concentration=(100, 30, 300), fertilizer=(80, 60, 40),
            soil_fractions=(0.25, 0.20, 0.10), fertilizer_fractions=(0.60, 0.20, 0.55),
            depth_cm=20, density_g_cm3=1.25, target_t_ha=target,
        )
        print(f"{crop}, цель {target} т/га")
        for element, (stock, available, gap, limit) in result.items():
            print(f"  {element}: запас {stock:g}, доступно {available:g}, "
                  f"дефицит {gap:g} кг/га, по балансу {limit:.2f} т/га")
        print("  Минимум в этом примере:", min(result, key=lambda x: result[x][-1]))
