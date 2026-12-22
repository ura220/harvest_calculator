"""Проверка отклика на удобрения. Запуск из корня: python -m scripts.check_npk_trials"""

from itertools import product
from statistics import mean

from scripts.npk_experiment import PRESET, TRIAL, UPPER, adjusted_yield, estimate
from scripts.old_model import BASE
from scripts.soil_example import read


# Контроль в Волгоградской области уже получил P20. Слой во всех расчётах 20 см.
# Для каждого опыта указаны культура, доза контроля, диапазоны N, P₂O₅, K₂O и плотности.
# Ограничения совместимости лабораторных методов описаны в docs/npk-trials.md.
TRIALS = {
    "volgograd": ("winter_wheat", (0, 20, 0), ((48, 70), (16, 30), (315, 370), (1.12, 1.20))),
    "saratov": ("sunflower", (0, 0, 0), ((67, 67), (20, 30), (345, 345), (1.25, 1.25))),
    "vniimk": ("sunflower", (0, 0, 0), None),
}


def scenarios(ranges):
    yield "пресет", (*PRESET, 1.25)
    if ranges is not None:
        yield "середины диапазонов", tuple(map(mean, ranges))


def predict_pair(row, profile):
    """Масштаб задаёт измеренный контроль того же сорта и периода."""
    crop, control, _ = TRIALS[row["trial"]]
    dose = tuple(float(row[key]) for key in ("n", "p2o5", "k2o"))
    soil, density = profile[:3], profile[3]
    before = estimate(crop, control, soil, density_g_cm3=density)
    after = estimate(crop, dose, soil, density_g_cm3=density)
    if before["outside_range"] or after["outside_range"]:
        return None
    return float(row["control_t_ha"]) * (after["factor"] / before["factor"])


def evaluate(rows, profile):
    predictions = [predict_pair(row, profile) for row in rows]
    covered = sum(value is not None for value in predictions)
    # Не сравниваем ошибки на разных подвыборках при отказе модели.
    if covered != len(rows):
        return {"covered": covered, "gain": None, "mae": None}
    return {
        "covered": covered,
        "gain": mean(p - float(row["control_t_ha"]) for row, p in zip(rows, predictions)),
        "mae": mean(abs(p - float(row["treated_t_ha"])) for row, p in zip(rows, predictions)),
    }


def regional_check(rows):
    """Проверка уровня урожая в Краснодаре без привязки к замеренному контролю."""
    crop = "sunflower"
    for key, dose in (("control_t_ha", (0, 0, 0)), ("treated_t_ha", (30, 30, 0))):
        prediction = adjusted_yield(BASE[crop], estimate(crop, dose))
        observed = [float(row[key]) for row in rows]
        yield dose, prediction, mean(observed), mean(abs(prediction - y) for y in observed)


def main():
    pairs = read("npk_pairs.csv")
    for trial, (crop, _, ranges) in TRIALS.items():
        rows = [row for row in pairs if row["trial"] == trial]
        gains = [float(r["treated_t_ha"]) - float(r["control_t_ha"]) for r in rows]
        ceiling = TRIAL[crop, UPPER[crop]] / TRIAL[crop, "Без удобрений"] - 1
        above = sum(g > ceiling * float(r["control_t_ha"]) for g, r in zip(gains, rows))
        print(f"\n{trial}, {len(rows)} пар, прибавка {mean(gains):.3f} т/га, "
              f"ошибка без поправки {mean(map(abs, gains)):.3f} т/га")
        print(f"Выше общего предела модели (+{ceiling:.1%}): {above} из {len(rows)}")
        for label, profile in scenarios(ranges):
            report = evaluate(rows, profile)
            print(f"{label}, рассчитано {report['covered']}/{len(rows)}", end="")
            if report["mae"] is not None:
                print(f", прибавка {report['gain']:.3f}, ошибка {report['mae']:.3f} т/га", end="")
            print()
        if ranges:
            corners = set(product(*ranges))
            results = [evaluate(rows, p) for p in corners]
            valid = [r["gain"] for r in results if r["gain"] is not None]
            print(f"Комбинации границ с полным расчётом {len(valid)}/{len(corners)}", end="")
            if valid:
                print(f", прибавка от {min(valid):.3f} до {max(valid):.3f} т/га", end="")
            print()
        if trial == "vniimk":
            print("От средней по краю без известного контроля, т/га")
            for dose, prediction, actual, error in regional_check(rows):
                print(f"{dose}: прогноз {prediction:.3f}, факт {actual:.3f}, ошибка {error:.3f}")


if __name__ == "__main__":
    main()
