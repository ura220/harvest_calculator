"""Подбор и проверка коэффициента. Запуск из корня: python -m scripts.fit_npk"""

from dataclasses import dataclass
from math import expm1, isfinite
from statistics import mean

from scripts.check_npk_trials import TRIALS
from scripts.npk_experiment import DOSES, PRESET, TRIAL, WHEAT_COMPARISON, supply
from scripts.soil_example import read


@dataclass(frozen=True)
class Pair:
    source: str
    initial: tuple[float, float, float]  # индексы N, P₂O₅, K₂O в контроле
    treated: tuple[float, float, float]  # те же индексы после внесения
    control: float  # т/га
    actual: float   # т/га
    control_dose: tuple[float, float, float] = (0, 0, 0)  # N, P₂O₅, K₂O до усвоения
    dose: tuple[float, float, float] = (0, 0, 0)

    @property
    def before(self):
        return min(self.initial)

    @property
    def after(self):
        return min(self.treated)

    @property
    def group(self):
        # Независимость публикаций КубГАУ не установлена. Исключаем обе сразу.
        return "kuban" if self.source in ("kuban1", "kuban2") else self.source


def indices(crop, dose, profile=(*PRESET, 1.25)):
    amounts = supply(crop, dose, profile[:3], density_g_cm3=profile[3])
    return amounts["n"], amounts["p2o5"], amounts["k2o"]


def observations(crop, use_ranges=False):
    """По одному весу на публикацию при подборе, по одной паре на вариант."""
    for row in read("npk_pairs.csv"):
        source = row["trial"]
        culture, control, ranges = TRIALS[source]
        if culture != crop:
            continue
        profile = tuple(map(mean, ranges)) if use_ranges and ranges else (*PRESET, 1.25)
        dose = tuple(float(row[k]) for k in ("n", "p2o5", "k2o"))
        before, after = (indices(crop, d, profile) for d in (control, dose))
        yield Pair(source, before, after, float(row["control_t_ha"]), float(row["treated_t_ha"]),
                   control_dose=control, dose=dose)

    series = {name: TRIAL[crop, name] for name in DOSES[crop]}
    sources = {"kuban1": series, "kuban2": WHEAT_COMPARISON} if crop == "winter_wheat" else {"veter": series}
    for source, yields in sources.items():
        before = indices(crop, (0, 0, 0))
        for name, dose in DOSES[crop].items():
            if name != "Без удобрений":
                after = indices(crop, dose)
                yield Pair(source, before, after, yields["Без удобрений"], yields[name], dose=dose)


def external_pairs(crop):
    """Дополнительные опыты без подбора. Везде дан контроль без удобрений."""
    before = indices(crop, (0, 0, 0))
    for row in read("npk_holdout.csv"):
        if row["crop"] == crop:
            dose = tuple(float(row[k]) for k in ("n", "p2o5", "k2o"))
            after = indices(crop, dose)
            yield Pair(row["source"], before, after, float(row["control_t_ha"]), float(row["treated_t_ha"]),
                       dose=dose)


def response_ratio(c, before, after):
    """Отношение насыщений при двух индексах обеспеченности, c в га/т."""
    if not all(map(isfinite, (c, before, after))) or c <= 0 or before <= 0 or after < 0:
        raise ValueError("Нужны c > 0, положительный индекс контроля и неотрицательный индекс варианта")
    return expm1(-c * after) / expm1(-c * before)


def average(rows, value):
    """Публикации равновесны независимо от числа сортов, лет и доз."""
    sources = sorted({r.source for r in rows})
    return mean(mean(value(r) for r in rows if r.source == s) for s in sources)


def fit(rows):
    """Минимизируем средний квадрат ошибки в т/га с равными весами публикаций."""
    # Сгруппируем одинаковые пары индексов для быстрого поиска по сетке.
    counts = {s: sum(r.source == s for r in rows) for s in {r.source for r in rows}}
    terms = {}
    for r in rows:
        a, b = terms.get((r.before, r.after), (0., 0.))
        terms[r.before, r.after] = (a + r.control**2 / counts[r.source],
                                    b + r.control * r.actual / counts[r.source])

    def loss(c):
        # Постоянное слагаемое y² не влияет на минимум.
        total = 0.
        for (m0, m1), (a, b) in terms.items():
            ratio = response_ratio(c, m0, m1)
            total += a * ratio**2 - 2 * b * ratio
        return total

    if not any(r.after != r.before for r in rows):
        raise ValueError("Нет изменения индекса для оценки коэффициента")
    coarse = min(range(1, 5001), key=lambda i: loss(i / 100))
    fine = range(max(1, coarse * 100 - 100), min(500000, coarse * 100 + 100) + 1)
    c = min(fine, key=lambda i: loss(i / 10000)) / 10000
    slope = (average(rows, lambda r: (r.after - r.before) * (r.actual - r.control))
             / average(rows, lambda r: (r.after - r.before)**2))
    gain = average(rows, lambda r: r.actual - r.control)
    return c, slope, gain


def linear_yield(control, before, after, slope):
    """Учебная оценка в т/га по известному контролю и изменению минимума."""
    if not all(isfinite(x) and x >= 0 for x in (control, before, after, slope)) or after < before:
        raise ValueError("Нужны неотрицательные данные и индекс не ниже контроля")
    return control + slope * (after - before)


def errors(rows, coefficients):
    c, slope, gain = coefficients
    models = {
        "насыщение": lambda r: r.control * response_ratio(c, r.before, r.after),
        "линейная": lambda r: linear_yield(r.control, r.before, r.after, slope),
        "средняя прибавка": lambda r: r.control + gain,
        "контроль": lambda r: r.control,
    }
    return {name: average(rows, lambda r: abs(predict(r) - r.actual))
            for name, predict in models.items()}


def held_out(rows, test_rows=None):
    """Из обучения исключается вся проверяемая группа, включая все годы и сорта."""
    if test_rows is None:
        test_rows = rows
    for group in sorted({r.group for r in rows}):
        coeffs = fit([r for r in rows if r.group != group])
        test = [r for r in test_rows if r.group == group]
        yield group, coeffs, errors(test, coeffs)


def thrace():
    """Таблица 4 и рисунок 4, Soil Studies 13(1). Единицы статьи — кг/декар."""
    for row in read("sunflower_thrace.csv"):
        soil = float(row["mineral_n_kg_da"])
        control = float(row["y0_kg_da"])
        baseline = 1 - 10 ** (-0.090 * soil)
        for n in (3, 6, 9, 12):
            fertilized = 1 - 10 ** (-0.090 * soil - 0.117 * n)
            # Привязка к контролю наша. 1 кг/декар = 0,01 т/га.
            actual = float(row[f"y{n}_kg_da"])
            yield (abs(279.9 * fertilized - actual) / 100,
                   abs(control * fertilized / baseline - actual) / 100,
                   abs(control - actual) / 100)


def show(label, metrics):
    print(label, ", ".join(f"{key} {value:.3f}" for key, value in metrics.items()))


def main():
    print("Средняя абсолютная ошибка, т/га. Урожайность контроля известна.")
    for crop in DOSES:
        rows = list(observations(crop))
        coeffs = fit(rows)
        print(f"\n{crop}, {len(rows)} пар, c={coeffs[0]:.4f}, β={coeffs[1]:.4f}, "
              f"средняя прибавка {coeffs[2]:.3f} т/га")
        show("Подбор:", errors(rows, coeffs))
        for label, inputs in (("пресет", rows), ("середины где известны", list(observations(crop, True)))):
            reports = list(held_out(rows, inputs))
            for group, (c, slope, _), metrics in reports:
                show(f"Проверка {label}, {group}, c={c:.4f}, β={slope:.4f}:", metrics)
            show("Среднее по группам:", {k: mean(e[k] for _, _, e in reports) for k in reports[0][2]})
        external = list(external_pairs(crop))
        for source in sorted({r.source for r in external}):
            test = [r for r in external if r.source == source]
            show(f"Дополнительная проверка {source}:", errors(test, coeffs))
            for row in test:
                delta = row.after - row.before
                print(f"  ΔM={delta:.4f}, прибавка при β {coeffs[1] * delta:.3f}, "
                      f"в опыте {row.actual - row.control:.3f} т/га")
    original, anchored, control = zip(*thrace())
    print(f"\nФракия, {len(original)} пар на данных самой статьи, формула статьи {mean(original):.3f}, "
          f"с привязкой к контролю {mean(anchored):.3f}, контроль {mean(control):.3f}")


if __name__ == "__main__":
    main()
