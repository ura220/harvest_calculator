"""Формулы калькулятора урожая. Интерфейса здесь нет, он в nicegui_app/app.py.

урожайность, т/га = база × зона × почва × сорт × удобрения × сезон
сбор, т           = урожайность × площадь

Все числа берутся из папки data/, источники описаны в docs/parameters.md.
"""

import csv
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parent / "data"

CROPS = {"winter_wheat": "Озимая пшеница", "sunflower": "Подсолнечник"}
SCENARIOS = ["Неблагоприятный", "Базовый", "Благоприятный"]
SEASONS = ["Засуха", *SCENARIOS]  # засуха: худший год за 2015–2024, вне основного диапазона
BASE_YEARS = range(2020, 2025)

# Поправки, которые зависят от участка. Сезон общий для всего хозяйства.
# Зона говорит, где поле, а почва сравнивает его с обычным чернозёмом того же района.
FACTORS = {"zone": "Зона", "soil": "Почва", "variety": "Сорт", "fertilizer": "Удобрения"}

# Что посоветовать фермеру, если параметр не указан.
HINTS = {
    "zone": "Уточните природно-климатическую зону по району хозяйства.",
    "soil": "Уточните тип почвы по материалам почвенного обследования или паспорту поля.",
    "variety": "Уточните сорт или гибрид по документам на семена.",
    "fertilizer": "Уточните дозы N, P и K по журналу работ или агрохимическому плану.",
}


# ---------- Загрузка данных ----------

def read_csv(name):
    with open(DATA / name, encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def load_base():
    """База: средняя урожайность фермеров края за 2020–2024 годы, т/га."""
    rows = read_csv("krasnodar_yields.csv")
    base = {}
    for crop in CROPS:
        values = [
            float(row["yield_c_ha"]) for row in rows
            if row["crop"] == crop
            and row["farm_type"] == "farmers"
            and int(row["year"]) in BASE_YEARS
        ]
        base[crop] = round(mean(values) / 10, 2)  # 1 т/га = 10 ц/га
    return base


def load_coefficients():
    """Поправки в виде coefficients[культура][параметр][вариант] = число."""
    coefficients = {crop: {} for crop in CROPS}
    for row in read_csv("coefficients.csv"):
        if row["coefficient"]:  # у Тани поправки нет: источники противоречат друг другу
            options = coefficients[row["crop"]].setdefault(row["factor"], {})
            options[row["option"]] = float(row["coefficient"])
    return coefficients


def load_finance():
    """Учебные цены и затраты: finance[культура][параметр] = (минимум, максимум)."""
    finance = {}
    for row in read_csv("prices_costs.csv"):
        values = finance.setdefault(row["crop"], {})
        values[row["parameter"]] = (float(row["min"]), float(row["max"]))
    return finance


def load_districts():
    """В какой зоне находится район: districts[район] = зона."""
    return {row["district"]: row["zone"] for row in read_csv("districts.csv")}


BASE = load_base()
COEFFICIENTS = load_coefficients()
FINANCE = load_finance()
DISTRICTS = load_districts()


# ---------- Урожай ----------

def calc_field(field, scenario="Базовый"):
    """Прогноз по одному участку.

    field это словарь: name, crop, area, zone, soil, variety, fertilizer.
    Если параметр равен None, берём 1,00 («типично для края») и предупреждаем.
    """
    options = COEFFICIENTS[field["crop"]]
    steps = [("База", "среднее по фермерам края, 2020–2024", BASE[field["crop"]])]
    missing = []

    for factor, title in FACTORS.items():
        choice = field.get(factor)
        if choice is None:
            steps.append((title, "не указано, принято 1,00", 1.0))
            missing.append(factor)
        else:
            steps.append((title, choice, options[factor][choice]))
    steps.append(("Сезон", scenario, options["weather"][scenario]))

    yield_t_ha = 1.0
    for _, _, value in steps:
        yield_t_ha *= value

    area = field.get("area")
    return {
        "name": field["name"],
        "crop": field["crop"],
        "area": area,
        "yield": yield_t_ha,
        "harvest": yield_t_ha * area if area else None,
        "steps": steps,
        "missing": missing,
    }


def calc_farm(fields, scenario="Базовый"):
    """Прогноз по всем участкам и общий сбор хозяйства."""
    results = [calc_field(field, scenario) for field in fields]
    total = sum(r["harvest"] for r in results if r["harvest"] is not None)
    return {"fields": results, "total": total}


def sum_by_crop(farm, key):
    """Сумма по культурам, key это "harvest" или "area". Поля без площади пропускаем."""
    totals = {}
    for result in farm["fields"]:
        if result["harvest"] is not None:
            totals[result["crop"]] = totals.get(result["crop"], 0) + result[key]
    return totals


def harvest_by_crop(farm):
    """Сбор по культурам, т: их продают и хранят раздельно."""
    return sum_by_crop(farm, "harvest")


def missing_data(field, scenario="Базовый"):
    """Чего не хватает по участку и как это может изменить урожайность.

    Для каждого неизвестного параметра перебираем все варианты из справочника.
    """
    notes = []
    for factor in calc_field(field, scenario)["missing"]:
        variants = [
            calc_field({**field, factor: option}, scenario)["yield"]
            for option in COEFFICIENTS[field["crop"]][factor]
        ]
        notes.append({
            "title": FACTORS[factor],
            "hint": HINTS[factor],
            "min": min(variants),
            "max": max(variants),
        })
    return notes


# ---------- Деньги (на урожай не влияют) ----------

def calc_money(result, price, cost_per_ha, fixed_cost=0):
    """Фиксированные затраты добавляются один раз к расходам на всю площадь."""
    area = result["area"]
    costs = cost_per_ha * area + fixed_cost
    revenue = result["harvest"] * price
    profit = revenue - costs
    return {
        "costs": costs,
        "revenue": revenue,
        "profit": profit,
        "margin": profit / costs * 100 if costs else None,     # рентабельность, %
        "break_even": costs / (area * price) if area and price else None,  # т/га
        "break_even_tons": costs / price if price else None,
    }


def money_by_crop(farm, prices, costs_per_ha, fixed_costs):
    """Сначала объединяем поля одной культуры, затем учитываем общие расходы."""
    areas = sum_by_crop(farm, "area")
    return {
        crop: calc_money(
            {"area": areas[crop], "harvest": tons},
            prices[crop] or 0, costs_per_ha[crop] or 0, fixed_costs.get(crop) or 0,
        )
        for crop, tons in harvest_by_crop(farm).items()
    }


# ---------- Хранение ----------

def calc_storage(harvest, capacity):
    """Сколько тонн поместится в своё хранилище и сколько разместить отдельно."""
    extra = max(harvest - capacity, 0)
    return {"stored": harvest - extra, "extra": extra, "free": max(capacity - harvest, 0)}


# ---------- Вывод чисел ----------

def ru(number, digits=1):
    """1438.36 превращает в «1 438,4»."""
    text = f"{number:,.{digits}f}".replace(",", " ").replace(".", ",")
    return text.replace("-", "−")
