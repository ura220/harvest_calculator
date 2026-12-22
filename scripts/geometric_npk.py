"""Сравнение взвешенного геометрического среднего и минимума NPK.

Запуск из корня проекта: python -m scripts.geometric_npk
"""

from collections import Counter
from dataclasses import dataclass
from itertools import product
from math import exp, isclose, isfinite, log, prod, sqrt
from statistics import mean

from scripts.fit_npk import Pair, average, errors, external_pairs, fit, indices, observations, response_ratio
from scripts.npk_experiment import DOSES
from scripts.soil_example import read


RATES = (0.05, 0.1, 0.25, 0.5, 0.75, 1., 1.5, 2., 2.5, 3., 4., 6., 10., 20.)
EQUAL = (1/3, 1/3, 1/3)


@dataclass(frozen=True)
class Geometric:
    weights: tuple[float, float, float]
    rates: tuple[float, float, float]  # га/т для индексов, делённых на вынос

    def __post_init__(self):
        if (len(self.weights) != 3 or not isclose(sum(self.weights), 1)
                or any(not isfinite(w) or w < 0 for w in self.weights)):
            raise ValueError("Нужны три неотрицательных веса с суммой 1")
        if len(self.rates) != 3 or any(not isfinite(c) or c <= 0 for c in self.rates):
            raise ValueError("Нужны три положительных параметра насыщения")

    def predict(self, row):
        # Отношение двух геометрических средних. Контроль уже включает свою дозу.
        ratio = 1.
        for i, weight in enumerate(self.weights):
            if weight:
                ratio *= response_ratio(self.rates[i], row.initial[i], row.treated[i]) ** weight
        return row.control * ratio


def weights(steps):
    if steps < 1:
        raise ValueError("Число шагов должно быть положительным")
    for i in range(steps + 1):
        for j in range(steps - i + 1):
            yield i / steps, j / steps, (steps - i - j) / steps


def search(rows, steps=12):
    """По одному весу на публикацию. Возвращает лучшую сеточную оценку при каждом наборе весов."""
    counts = Counter(r.source for r in rows)
    if not counts:
        raise ValueError("Нет наблюдений")
    # Объединяем строки с одинаковыми индексами только для ускорения поиска.
    # Сумма квадратов ошибок для коэффициента q равна a*q² - 2*b*q + d.
    terms = {}
    for r in rows:
        key = r.initial, r.treated
        a, b, d = terms.get(key, (0., 0., 0.))
        w = 1 / (counts[r.source] * len(counts))
        terms[key] = a + w*r.control**2, b + w*r.control*r.actual, d + w*r.actual**2

    varies = [any(x[i] != y[i] for x, y in terms) for i in range(3)]
    logs = [{c: tuple(log(response_ratio(c, x[i], y[i])) for x, y in terms)
             for c in RATES} for i in range(3)]
    for ws in weights(steps):
        # Если элемент не меняется либо вес нулевой, его скорость не определяется.
        # Единица здесь условна. Для равных весов отдельно проверяем общий параметр.
        choices = [RATES if varies[i] and ws[i] else (1.,) for i in range(3)]
        best = float("inf")
        for cs in product(*choices):
            n, p, k = (logs[i][c] for i, c in enumerate(cs))
            loss = 0.
            for j, (a, b, d) in enumerate(terms.values()):
                ratio = exp(ws[0]*n[j] + ws[1]*p[j] + ws[2]*k[j])
                loss += a*ratio**2 - 2*b*ratio + d
            if loss < best:
                best, rates = loss, cs
        yield sqrt(max(0., best)), Geometric(ws, rates)


def calibrate(rows, steps=12):
    if steps < 3:
        raise ValueError("Для трёх положительных весов нужно минимум три шага")
    # Вариант с равными весами использует один общий параметр насыщения.
    equal = min((Geometric(EQUAL, (c,)*3) for c in RATES),
                key=lambda model: average(rows, lambda r: (model.predict(r) - r.actual)**2))
    candidates = list(search(rows, steps))

    def rank(item):
        return item[0], sum(w*w for w in item[1].weights)

    rmse, weighted = min(candidates, key=rank)
    _, positive = min((item for item in candidates if min(item[1].weights) > 0), key=rank)
    near = [model for loss, model in candidates if loss <= rmse + 0.01]
    return {"равные": equal, "положительные": positive, "взвешенные": weighted}, near


def compare(test, baseline, models):
    report = errors(test, baseline)
    for label, model in models.items():
        report[label] = average(test, lambda r: abs(model.predict(r) - r.actual))
    return report


def cross_validation(rows, inputs=None, steps=12):
    """Откладываем все годы и сорта одной группы вместе, как в fit_npk."""
    if inputs is None:
        inputs = rows
    for group in sorted({r.group for r in rows}):
        train = [r for r in rows if r.group != group]
        test = [r for r in inputs if r.group == group]
        models, _ = calibrate(train, steps)
        yield group, models["взвешенные"], compare(test, fit(train), models)


def sadievo(crop):
    """Относительные урожаи из таблицы 2 Manolov et al. (2019), контроль = 100."""
    column, full = {"winter_wheat": ("wheat_pct", (100, 120, 80)),
                    "sunflower": ("sunflower_pct", (80, 120, 80))}[crop]
    before = indices(crop, (0, 0, 0))
    for row in read("npk_sadievo.csv"):
        variant = row["treatment"]
        if variant != "control":
            dose = tuple(value if e in variant else 0 for e, value in zip("NPK", full))
            yield variant, Pair("sadievo", before, indices(crop, dose), 100., float(row[column]), dose=dose)


def combination_check(crop, models):
    rows = dict(sadievo(crop))
    for variant, row in rows.items():
        # Все входы и выходы выражены в % к контролю. Сравнение без оценки т/га.
        predicted = {name: m.predict(row) for name, m in models.items()}
        predicted["контроль"] = 100.
        if len(variant) > 1:
            predicted["из одиночных"] = 100 * prod(rows[e].actual / 100 for e in variant)
        yield variant, row.actual, predicted


def show(name, metrics):
    print(name, ", ".join(f"{key} {value:.3f}" for key, value in metrics.items()))


def summary(reports):
    return {k: mean(e[k] for _, _, e in reports) for k in reports[0][2]}


def main():
    print("Средняя абсолютная ошибка, т/га. Урожайность контроля известна.")
    for crop in DOSES:
        rows = list(observations(crop))
        baseline = fit(rows)
        models, near = calibrate(rows)
        equal, weighted = models["равные"], models["взвешенные"]
        print(f"\n{crop}, пар {len(rows)}, разных сочетаний индексов "
              f"{len({(r.initial, r.treated) for r in rows})}")
        for name, model in models.items():
            print(name, model)
        print("Диапазоны весов при отклонении RMSE до 0,01 т/га:",
              [(round(min(v), 3), round(max(v), 3)) for v in zip(*(m.weights for m in near))])
        show("Подбор:", compare(rows, baseline, models))
        for label, inputs in (("пресет", rows), ("середины где известны", list(observations(crop, True)))):
            reports = list(cross_validation(rows, inputs))
            for group, model, metrics in reports:
                show(f"{label}, {group}, веса {tuple(round(w, 3) for w in model.weights)}:", metrics)
            show("Среднее по группам:", summary(reports))
        external = list(external_pairs(crop))
        for source in sorted({r.source for r in external}):
            test = [r for r in external if r.source == source]
            show(source, compare(test, baseline, models))
            for r in test:
                print(f"  Прибавка при равных весах {equal.predict(r)-r.control:.3f}, "
                      f"при подобранных {weighted.predict(r)-r.control:.3f}, факт {r.actual-r.control:.3f}")
        fine, _ = calibrate(rows, steps=24)
        print("Шаг весов 1/24:", fine["взвешенные"])
        show("Среднее по группам, шаг 1/24:", summary(list(cross_validation(rows, steps=24))))
        show("Дополнительные опыты, шаг 1/24:", compare(external, baseline, fine))
        check = list(combination_check(crop, models))
        for variant, actual, predictions in check:
            show(f"Садиево, {variant}, факт {actual:.1f}%:", predictions)
        show("Садиево, ошибка в п. п.:",
             {key: mean(abs(p[key] - actual) for _, actual, p in check) for key in check[0][2]})
        if all(r.initial[2] == r.treated[2] for r in rows):
            k_only = dict(sadievo(crop))["K"]
            for rate in (min(RATES), 1., max(RATES)):
                model = Geometric(weighted.weights, (*weighted.rates[:2], rate))
                mae = average(rows, lambda r: abs(model.predict(r) - r.actual))
                print(f"c_K={rate:g}, ошибка подбора {mae:.5f} т/га, "
                      f"Садиево K {model.predict(k_only):.2f}% от контроля")


if __name__ == "__main__":
    main()
