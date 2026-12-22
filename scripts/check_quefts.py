"""Проверка QUEFTS на опытах. Запуск из корня: python -m scripts.check_quefts"""

from collections import defaultdict
from dataclasses import dataclass, replace
from functools import lru_cache
from statistics import mean

from scripts.check_npk_trials import TRIALS
from scripts.fit_npk import average, external_pairs, fit, linear_yield, observations
from scripts.geometric_npk import sadievo
from scripts.npk_experiment import PRESET
from scripts.quefts import elements, run
from scripts.soil_example import read


PROFILES = {"winter_wheat": "wheat", "sunflower": "sunflower"}
# Сценарии для проверки переноса без подбора по урожаям опытов, сухое вещество в кг/га.
TARGETS = {"winter_wheat": 8000, "sunflower": 4000}
# Единое допущение для сопоставления сухой массы с урожаем в таблицах.
MOISTURE = {"winter_wheat": .14, "sunflower": .10}


def proxy_supply(profile=(*PRESET, 1.25)):
    """Учебная оценка для сравнения с прежними моделями. Не метод Олсена."""
    n, p, k, density = profile
    mass = 0.1 * 20 * density
    return elements(n * mass * .25, p * mass * .225, k * mass * .125)


@dataclass(frozen=True)
class Scenario:
    crop: str
    soil: tuple[float, float, float]
    target: float
    days: int = 120
    recovery: tuple[float, float, float] = (.65, .175, .55)
    veg_ratio: float = 1.

    def calculate(self, dose):
        half = self.target * self.veg_ratio / 2
        return run(PROFILES[self.crop], soil=self.soil, fertilizer=elements(*dose),
                   attainable=(half, half, self.target), days=self.days, recovery=self.recovery)

    def ratio(self, control_dose, dose):
        control = self.calculate(control_dose).grain_kg_ha
        if control <= 0:
            raise ValueError("Нулевой расчётный урожай контроля, относительная оценка недоступна")
        return self.calculate(dose).grain_kg_ha / control

    def predict(self, row):
        return row.control * self.ratio(row.control_dose, row.dose)

    def tonnes(self, dose):
        return self.calculate(dose).grain_kg_ha / (1000 * (1 - MOISTURE[self.crop]))

    @lru_cache(maxsize=256)
    def match_control(self, control_dose, control_t_ha):
        """Диагностика, не часть Rquefts. Один масштаб для всей тройки почвы."""
        def scaled(factor):
            return replace(self, soil=tuple(s * factor for s in self.soil))

        lo, hi = 0., 1.
        if not 0 < control_t_ha < self.target / (1000 * (1 - MOISTURE[self.crop])):
            raise ValueError("Урожайность контроля вне диапазона")
        if scaled(lo).tonnes(control_dose) > control_t_ha:
            raise ValueError("Невозможно воспроизвести контроль с заданными удобрениями")
        while scaled(hi).tonnes(control_dose) < control_t_ha:
            hi *= 2
            if hi > 1024:
                raise ValueError("Не найден масштаб поступления из почвы")
        for _ in range(45):
            mid = (lo + hi) / 2
            if scaled(mid).tonnes(control_dose) < control_t_ha:
                lo = mid
            else:
                hi = mid
        result = scaled(hi)
        if abs(result.tonnes(control_dose) - control_t_ha) > 1e-6:
            raise ValueError("Не удалось воспроизвести контроль")
        return result

    def calibrated(self, row):
        return self.match_control(row.control_dose, row.control).tonnes(row.dose)


def scenario(crop):
    return Scenario(crop, proxy_supply(), TARGETS[crop])


def report(rows, model, slope):
    def linear(r):
        return linear_yield(r.control, r.before, r.after, slope)

    return {
        "факт Δ": average(rows, lambda r: r.actual - r.control),
        "QUEFTS Δ": average(rows, lambda r: model.predict(r) - r.control),
        "MAE QUEFTS": average(rows, lambda r: abs(model.predict(r) - r.actual)),
        "MAE по контролю": average(rows, lambda r: abs(model.calibrated(r) - r.actual)),
        "MAE без контроля": average(rows, lambda r: abs(model.tonnes(r.dose) - r.actual)),
        "MAE линейная": average(rows, lambda r: abs(linear(r) - r.actual)),
        "MAE без прибавки": average(rows, lambda r: abs(r.control - r.actual)),
    }


def compare(crop, model):
    rows = list(observations(crop))
    for group in sorted({r.group for r in rows}):
        slope = fit([r for r in rows if r.group != group])[1]
        yield group, report([r for r in rows if r.group == group], model, slope)
    external = list(external_pairs(crop))
    slope = fit(rows)[1]
    for source in sorted({r.source for r in external}):
        yield source, report([r for r in external if r.source == source], model, slope)


def sensitivity(crop, model):
    rows = list(observations(crop)) + list(external_pairs(crop))
    variants = {
        "пресет": model,
        "потолок ×0,75": replace(model, target=model.target * .75),
        "потолок ×1,25": replace(model, target=model.target * 1.25),
        "сезон 180 дней": replace(model, days=180),
        "листья + стебли ×1,5": replace(model, veg_ratio=1.5),
        "поступление Rquefts": replace(model, soil=(60, 10, 60)),
        "усвоение Rquefts": replace(model, recovery=(.5, .1, .5)),
    }
    for name, variant in variants.items():
        yield name, average(rows, lambda r: abs(variant.predict(r) - r.actual))


def thrace(model):
    """Только отклик на N. Условный фон одинаков для всех 19 строк."""
    for row in read("sunflower_thrace.csv"):
        control = float(row["y0_kg_da"]) / 100
        for n in (3, 6, 9, 12):
            ratio = model.ratio((0, 0, 0), (n * 10, 0, 0))
            actual = float(row[f"y{n}_kg_da"]) / 100
            yield abs(control * ratio - actual), abs(control - actual)


def main():
    print("Учебный профиль. Ошибки в т/га. Δ QUEFTS — перенос относительной прибавки.")
    for crop in PROFILES:
        model = scenario(crop)
        print(f"\n{crop}, до удобрений {model.calculate((0,0,0)).grain_kg_ha:.1f} кг/га сухой массы")
        reports = list(compare(crop, model))
        for group, metrics in reports:
            print(group, ", ".join(f"{key} {value:.3f}" for key, value in metrics.items()))
        sources = defaultdict(set)
        for r in (*observations(crop), *external_pairs(crop)):
            sources[r.group].add(r.source)
        publication_metrics = [metrics for group, metrics in reports for _ in sources[group]]
        print("Среднее по публикациям:", ", ".join(
            f"{k} {mean(m[k] for m in publication_metrics):.3f}" for k in publication_metrics[0]))
        print("Чувствительность, MAE по публикациям:", ", ".join(
            f"{name} {value:.3f}" for name, value in sensitivity(crop, model)))
        for source, (culture, _, ranges) in TRIALS.items():
            if culture == crop and ranges:
                adjusted = replace(model, soil=proxy_supply(tuple(map(mean, ranges))))
                subset = [r for r in observations(crop) if r.source == source]
                print(source, "середины диапазонов, MAE", round(mean(
                    abs(adjusted.predict(r) - r.actual) for r in subset), 3))
        pct = [(name, model.predict(r), r.actual) for name, r in sadievo(crop)]
        print("Садиево, % контроля (прогноз/факт)", ", ".join(
            f"{name} {pred:.1f}/{actual:.1f}" for name, pred, actual in pct))
        print("Садиево, MAE в п. п.", round(mean(abs(p-a) for _, p, a in pct), 3))
    errors, unchanged = zip(*thrace(scenario("sunflower")))
    print(f"Фракия, {len(errors)} сравнений по N, MAE {mean(errors):.3f}, без прибавки {mean(unchanged):.3f}")


if __name__ == "__main__":
    main()
