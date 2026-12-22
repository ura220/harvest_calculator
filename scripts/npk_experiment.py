"""Учебный опыт с относительной поправкой. Запуск: python -m scripts.npk_experiment"""

import argparse
from math import isfinite
from statistics import mean

from scripts.old_model import BASE, COEFFICIENTS, read_csv
from scripts.soil_example import balance, read


# Условный профиль из docs/soil-presets.md. Это не анализ почвы опытных полей.
PRESET = (45.5, 23, 250.5)
SOIL = next(row for row in read("soil_recovery.csv") if row["soil"] == "Чернозёмы карбонатные")
REMOVAL = {row["crop"]: row for row in read("crop_removal.csv")}
DOSES = {
    "winter_wheat": {
        "Без удобрений": (0, 0, 0), "N40P30K20": (40, 30, 20),
        "N80P60K40": (80, 60, 40), "N120P90K60": (120, 90, 60),
    },
    "sunflower": {
        "Без удобрений": (0, 0, 0), "N20P30": (20, 30, 0), "N40P60": (40, 60, 0),
    },
}
REFERENCE = {"winter_wheat": "N40P30K20", "sunflower": "N20P30"}
UPPER = {"winter_wheat": "N120P90K60", "sunflower": "N40P60"}
# Вторая публикация КубГАУ, таблица 3. Источник в docs/npk-experiment.md.
WHEAT_COMPARISON = {"Без удобрений": 6.02, "N40P30K20": 6.39, "N80P60K40": 6.91, "N120P90K60": 6.54}
# Берём исходные т/га опыта после перевода из ц/га, до округления коэффициентов.
TRIAL = {
    (row["crop"], row["option"]): float(row["source_yield_c_ha"]) / 10
    for row in read_csv("coefficients.csv") if row["factor"] == "fertilizer"
}


def supply(crop, dose, concentration=PRESET, *, density_g_cm3=1.25):
    """Частные индексы по N, P₂O₅ и K₂O для одного и того же слоя почвы."""
    data = balance(
        REMOVAL[crop], SOIL, concentration, dose,
        soil_fractions=(0.25, 0.225, 0.125), fertilizer_fractions=(0.65, 0.175, 0.55),
        depth_cm=20, density_g_cm3=density_g_cm3, target_t_ha=BASE[crop],
    )
    return {element: row[3] for element, row in data.items()}


def estimate(crop, dose, concentration=PRESET, *, density_g_cm3=1.25):
    """Сравнить простой и откалиброванный коэффициенты на фиксированном эталоне."""
    indices = supply(crop, dose, concentration, density_g_cm3=density_g_cm3)
    m = min(indices.values())
    ref = REFERENCE[crop]
    m0 = min(supply(crop, (0, 0, 0)).values())
    m1 = min(supply(crop, DOSES[crop][ref]).values())
    m_high = min(supply(crop, DOSES[crop][UPPER[crop]]).values())
    y0 = TRIAL[crop, "Без удобрений"]
    y1 = TRIAL[crop, ref]
    # Промежуточная N80P60K40 не участвует в подборе параметров для пшеницы.
    ymax = TRIAL[crop, UPPER[crop]]
    if not (m1 > m0 and 0 < y0 <= y1 <= ymax):
        raise ValueError("Нет положительного диапазона для калибровки")
    k0 = y0 / y1
    kmax = ymax / y1
    k = k0 + (1 - k0) * (m - m0) / (m1 - m0)
    return {
        "indices": indices, "minimum": m, "ratio": m / m1,
        "factor": min(kmax, max(k0, k)),
        "boundary": "нижняя" if k <= k0 else "верхняя" if k >= kmax else None,
        "outside_range": not m0 <= m <= m_high,
    }


def adjusted_yield(yield_at_reference, estimate_result):
    """На входе т/га при эталонной дозе, без отдельной поправки на удобрения."""
    if not isfinite(yield_at_reference) or yield_at_reference < 0:
        raise ValueError("Требуется неотрицательная урожайность при эталонной дозе")
    if estimate_result["outside_range"]:
        raise ValueError("Индекс за пределами калибровки, оценка урожайности недоступна")
    return yield_at_reference * estimate_result["factor"]


def compare_wheat():
    """Другая публикация КубГАУ, таблица 3. Источник и оговорки в docs/npk-experiment.md."""
    observed = WHEAT_COMPARISON
    crop = "winter_wheat"
    base = observed[REFERENCE[crop]]
    errors = {method: [] for method in ("прямой минимум", "отношение", "поправка", "сайт", "без поправки")}
    for name, actual in observed.items():
        if name == REFERENCE[crop]:
            continue  # базовая точка уже использована как масштаб
        estimate_result = estimate(crop, DOSES[crop][name])
        predicted = {
            "прямой минимум": estimate_result["minimum"],
            "отношение": base * estimate_result["ratio"],
            "поправка": adjusted_yield(base, estimate_result),
            "сайт": base * COEFFICIENTS[crop]["fertilizer"][name],
            "без поправки": base,
        }
        for method, prediction in predicted.items():
            errors[method].append(abs(prediction - actual))
    return {method: mean(values) for method, values in errors.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crop", choices=DOSES)
    parser.add_argument("--soil", nargs=3, type=float, metavar=("N", "P2O5", "K2O"),
                        help="мг/кг, профиль карбонатного чернозёма")
    parser.add_argument("--dose", nargs=3, type=float, metavar=("N", "P2O5", "K2O"),
                        help="кг действующего вещества на гектар")
    args = parser.parse_args()
    if (args.dose is not None or args.soil is not None) and not args.crop:
        parser.error("Укажите --crop для расчёта со своими значениями")
    for values in (args.dose, args.soil):
        if values and any(not isfinite(v) or v < 0 for v in values):
            parser.error("В дозе и анализе допустимы только конечные числа от нуля")
    print("Учебный расчёт. Множитель удобрений повторно не применяется.")
    for crop in [args.crop] if args.crop else DOSES:
        custom = args.dose is not None or args.soil is not None
        base = BASE[crop] if custom else TRIAL[crop, REFERENCE[crop]]
        print(f"\n{crop}, база {base:.2f} т/га ({'край' if custom else 'опыт'})")
        doses = {"Своя доза": args.dose} if args.dose is not None else DOSES[crop]
        for name, dose in doses.items():
            result = estimate(crop, dose, args.soil or PRESET)
            indices = result["indices"]
            labels = {"n": "N", "p2o5": "P₂O₅", "k2o": "K₂O"}
            limiting = ", ".join(labels[e] for e, v in indices.items() if v == result["minimum"])
            print(f"{name}: индексы N {indices['n']:.3f}, P₂O₅ {indices['p2o5']:.3f}, "
                  f"K₂O {indices['k2o']:.3f}, минимум по {limiting}, ", end="")
            if result["outside_range"]:
                print("индекс за пределами калибровки, оценка урожайности недоступна")
                continue
            print(f"отношение {result['ratio']:.4f}, K {result['factor']:.4f}, "
                  f"оценка {adjusted_yield(base, result):.3f} т/га", end="")
            if not custom:
                print(f", опыт {TRIAL[crop, name]:.2f}", end="")
            if result["boundary"]:
                print(f", {result['boundary']} граница поправки", end="")
            print()
    if not args.crop:
        print("\nПшеница, другая публикация. Средняя абсолютная ошибка по трём дозам, т/га")
        for method, error in compare_wheat().items():
            print(f"{method}: {error:.3f}")


if __name__ == "__main__":
    main()
