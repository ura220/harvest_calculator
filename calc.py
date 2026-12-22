"""Математическая модель урожая. Интерфейса здесь нет, он в nicegui_app/app.py.

урожайность, т/га = 3,32 × агротехника × климат × почва × культура × сорт
сбор, т           = урожайность × площадь

Формула и таблицы взяты из ГОСТ Р 70229-2022 «Почвы. Показатели качества почв».
Статистики урожаев внутри нет. Модель знает только характеристики почв (soils.py),
данные по культурам (crops.py) и полевые опыты по сортам (trials.py).
"""

from math import isfinite, prod

from crops import CROPS
from soils import DEFECTS, OWN_SOIL, REFERENCE_SOIL, SOILS, ZONES
from trials import local_varieties

BASE = 3.32  # т/га зерновых на эталонной почве при обычной агротехнике, ГОСТ

CARE = {"Обычная": 1.0, "Интенсивная": 1.4}  # агротехника, ГОСТ

# Доля от обычных осадков. ±20 % это примерно одно стандартное отклонение от года к году.
WEATHER = {"Сухой год": 0.8, "Обычный год": 1.0, "Влажный год": 1.2}
USUAL = "Обычный год"
SCENARIOS = dict(zip(WEATHER, ("неблагоприятный", "базовый", "благоприятный")))  # названия сценариев

# Таблицы ГОСТа: (значение показателя, коэффициент). Между точками проводим прямую.
HUMUS = [(1, .75), (1.5, .81), (2, .87), (2.5, .91), (3, .94), (3.5, .97), (4, 1.0), (4.5, 1.03), (5, 1.05),
         (5.5, 1.08), (6, 1.10), (6.5, 1.12), (7, 1.14), (7.8, 1.16)]                       # гумус, %
DEPTH = [(6, .44), (8, .52), (10, .58), (12, .64), (15, .72), (18, .78), (20, .82), (25, .87), (30, .92),
         (40, .96), (50, 1.0), (60, 1.03), (70, 1.06), (80, 1.09), (90, 1.11), (100, 1.12), (124, 1.13)]  # см
CLAY = [(1, .60), (2, .70), (3, .78), (5, .81), (7, .84), (10, .86), (20, .90), (30, .94), (40, .98), (50, 1.0),
        (55, 1.01), (60, 1.0), (65, .98), (70, .96), (75, .93), (80, .90), (85, .86), (90, .82)]  # физ. глина, %

COMPOSITION = {"humus": "Гумус, %", "depth": "Гумусовый слой, см", "clay": "Физическая глина, %"}
SOIL_TABLES = {"humus": HUMUS, "depth": DEPTH, "clay": CLAY}


def soil_errors(field):
    """Ошибки физического диапазона. Пропуски заполняются из справочника."""
    errors = []
    for key in COMPOSITION:
        value = field.get(key)
        if value is None:
            continue
        if key == "depth":
            if not isfinite(value) or value < 0:
                errors.append("Укажите толщину слоя в сантиметрах от нуля.")
        elif not isfinite(value) or not 0 <= value <= 100:
            errors.append("Гумус должен быть от 0 до 100 %." if key == "humus"
                          else "Физическая глина должна быть от 0 до 100 %.")
    return errors


def area_error(field):
    area = field.get("area")
    if area is not None and (not isfinite(area) or area < 0):
        return "Укажите площадь больше нуля."
    return ""


def input_errors(field):
    """Проверка введённых значений перед расчётом, без подстановки пропусков."""
    errors = soil_errors(field)
    if error := area_error(field):
        errors.append(error)
    return errors


def field_problem(field):
    """Почему участок нельзя включить в общий сбор."""
    if errors := input_errors(field):
        return " ".join(errors)
    if not field.get("crop"):
        return "Выберите культуру."
    if not field.get("area"):
        return "Укажите площадь больше нуля."
    return ""


def soil_warnings(field):
    """Допустимые значения, для которых таблица ограничивает коэффициент."""
    notes = []
    for key, table in SOIL_TABLES.items():
        value = field.get(key)
        low, high = table[0][0], table[-1][0]
        if value is not None and not low <= value <= high:
            name, unit = COMPOSITION[key].split(", ")
            limit = low if value < low else high
            side = "от" if value < low else "до"
            notes.append(f"В таблице ГОСТа {name.lower()} только {side} {str(limit).replace('.', ',')} {unit}. "
                         "Считаем по этому значению.")
    return notes


# ---------- Множители ----------

def interpolate(points, x):
    """Значение по таблице. За краями таблицы берём крайнее значение."""
    if x <= points[0][0]:
        return points[0][1]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if x <= x2:
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)
    return points[-1][1]


def climate_factor(climate, rain_share=1.0):
    """Климат зоны, где лежит почва: тепло × влага / континентальность. Эталон ГОСТа равен 1,00.

    heat это сумма температур выше 10 °C, rain и evaporation это осадки и испаряемость за год, мм.
    """
    moisture = min(climate["rain"] * rain_share / climate["evaporation"], 1.1)
    if moisture > 0.76:
        correction = 0.20 - 0.6 * (1.1 - moisture)
    elif moisture >= 0.35:
        correction = 0
    elif moisture >= 0.30:
        correction = 0.35 - moisture
    else:
        correction = 0.05
    potential = climate["heat"] * (moisture - correction) / (climate["continentality"] + 100)
    return potential / 10


def rain_limit_reached(climate):
    """ГОСТ считает увлажнение не больше 1,1. Если его хватает в обычный год, влажный год прибавки не даёт."""
    return climate["rain"] / climate["evaporation"] >= 1.1


def defect_factor(defect, crop):
    """Недостаток почвы. Засоление и солонцеватость культуры переносят по-разному."""
    value = DEFECTS[defect]
    return value[crop] if isinstance(value, dict) else value


def field_soil(field):
    """Почва поля из справочника. Для своей почвы это эталон ГОСТа с климатом выбранной зоны."""
    if field["soil"] == OWN_SOIL and field.get("zone"):
        return {**REFERENCE_SOIL, "zone": field["zone"], "climate": ZONES[field["zone"]]}
    return SOILS.get(field["soil"], REFERENCE_SOIL)


def soil_parts(field):
    """Из чего складывается оценка почвы: [(показатель, значение, коэффициент)]."""
    soil = field_soil(field)
    if errors := soil_errors(field):
        raise ValueError(" ".join(errors))
    parts = []
    for key, table in SOIL_TABLES.items():
        value = soil[key] if field.get(key) is None else field[key]
        parts.append((COMPOSITION[key], value, interpolate(table, value)))
    defect = field.get("defect") or soil["defect"]
    parts.append(("Подтип", "", soil["subtype"]))
    parts.append(("Недостаток", defect.lower(), defect_factor(defect, field["crop"])))
    return parts


def soil_factor(field):
    """Почва = гумус × глубина слоя × глина × подтип × недостаток."""
    return prod(factor for _, _, factor in soil_parts(field))


# ---------- Урожай ----------

def calc_field(field, weather=USUAL):
    """Прогноз по одному полю.

    field это словарь: name, area, soil, zone, humus, depth, clay, defect, crop, variety, care.
    Зона нужна только своей почве, у остальных она известна.
    None означает «не знаю»: берём обычное значение и записываем параметр в missing.
    """
    soil = field_soil(field)
    crop = CROPS[field["crop"]]
    variety, care = field.get("variety"), field.get("care")
    steps = [
        ("Норматив", "зерновые, эталонная почва", BASE),
        ("Агротехника", care or "не указана, взята интенсивная", CARE[care or "Интенсивная"]),
        ("Климат", f"{soil['zone']}, {weather.lower()}", climate_factor(soil["climate"], WEATHER[weather])),
        ("Почва", field["soil"] or "не указана, взят эталон", soil_factor(field)),
        ("Культура", crop["name"], crop["factor"]),
        ("Сорт", variety or "не указан, взят типичный", crop["varieties"].get(variety, 1.0)),
    ]
    yield_t_ha = prod(value for _, _, value in steps)
    if error := area_error(field):
        raise ValueError(error)
    area = field.get("area")
    missing = [key for key in ("soil", *COMPOSITION, "variety", "care") if field.get(key) is None]
    if field["soil"] == OWN_SOIL and not field.get("zone"):
        missing.append("zone")
    return {
        "name": field["name"],
        "crop": field["crop"],
        "area": area,
        "yield": yield_t_ha,
        "harvest": yield_t_ha * area if area else None,
        "steps": steps,
        "missing": missing,
    }


def calc_farm(fields, weather=USUAL):
    """Прогноз по всем полям и общий сбор хозяйства."""
    results = [calc_field(field, weather) for field in fields]
    return {"fields": results, "total": sum(r["harvest"] or 0 for r in results)}


def compare_crops(field, weather=USUAL):
    """Что даст это же поле под каждой культурой с типичным сортом."""
    return {crop: calc_field({**field, "crop": crop, "variety": None}, weather) for crop in CROPS}


def near_varieties(field):
    """Сорта, испытанные рядом с почвой поля."""
    return local_varieties(field["crop"], field_soil(field)["zone"])


def compare_varieties(field, weather=USUAL):
    """Урожайность каждого сорта, т/га. Сначала испытанные рядом, внутри группы от лучшего к худшему."""
    near = near_varieties(field)
    yields = {name: calc_field({**field, "variety": name}, weather)["yield"]
              for name in CROPS[field["crop"]]["varieties"]}
    return dict(sorted(yields.items(), key=lambda item: (item[0] not in near, -item[1])))


def missing_text(note):
    """Один пропуск словами: что приняли, какой возможен разброс и что уточнить."""
    spread = "" if note["min"] is None else f", урожай может быть от {ru(note['min'], 2)} до {ru(note['max'], 2)} т/га"
    assumed = note["assumed"][0].upper() + note["assumed"][1:]
    return f"Не указано: {note['title']}. {assumed}{spread}. {note['hint']}"


def missing_data(field, weather=USUAL):
    """Чего не хватает по полю, что мы приняли и как это может изменить урожайность."""
    missing = calc_field(field, weather)["missing"]
    empty = dict.fromkeys((*COMPOSITION, "defect"))
    notes = []

    def add(title, assumed, hint, variants):
        yields = [calc_field({**field, **variant}, weather)["yield"] for variant in variants]
        notes.append({"title": title, "assumed": assumed, "hint": hint,
                      "min": min(yields, default=None), "max": max(yields, default=None)})

    if "soil" in missing:
        add("тип почвы", "взяли эталонную почву ГОСТа и климат Кубани",
            "Уточните тип по материалам почвенного обследования или паспорту поля.",
            [{**empty, "soil": name} for name in SOILS])
    else:
        keys = [key for key in COMPOSITION if key in missing]
        if keys:
            lacking = [COMPOSITION[key].split(",")[0].lower() for key in keys]
            assumed = "взяли обычное значение для этого типа" if field["soil"] in SOILS \
                else "взяли значение эталонной почвы ГОСТа"
            add("состав почвы (" + ", ".join(lacking) + ")", assumed,
                "Уточните по агрохимическому анализу.",
                [{key: soil[key] for key in keys} for soil in SOILS.values()])  # такой состав бывает в справочнике
    if "zone" in missing:
        add("зона", "взяли климат Кубани", "Выберите зону, где лежит поле.", [{"zone": name} for name in ZONES])
    if "variety" in missing:
        add("сорт", "взяли типичный сорт", "Уточните сорт или гибрид по документам на семена.",
            [{"variety": name} for name in near_varieties(field)])
    if "care" in missing:
        add("агротехника", "взяли интенсивную", "Уточните, планируете ли полные дозы удобрений и защиту.",
            [{"care": name} for name in CARE])
    return notes


# ---------- Итоги по культурам ----------

def sum_by_crop(farm, key):
    """Сумма по культурам, key это "harvest" или "area". Поля без площади пропускаем."""
    totals = {}
    for result in farm["fields"]:
        if result["harvest"] is not None:
            totals[result["crop"]] = totals.get(result["crop"], 0) + result[key]
    return totals


# ---------- Хранение, вынос питания, деньги (на урожай не влияют) ----------

def known(value):
    """Число от нуля. Пустое или неверное значение становится None и в расчёт не идёт."""
    return value if value is not None and isfinite(value) and value >= 0 else None


def calc_storage(harvest, capacity):
    """Сколько тонн поместится в своё хранилище и сколько разместить отдельно. Без размера склада неизвестно."""
    if capacity is None:
        return {"stored": harvest, "extra": None, "free": None}
    extra = max(harvest - capacity, 0)
    return {"stored": harvest - extra, "extra": extra, "free": max(capacity - harvest, 0)}


def calc_removal(crop, harvest):
    """Питание, которое урожай вынесет из почвы, т.

    Это не доза удобрений: часть питания вернётся с соломой, часть уже есть в почве, а из внесённых
    удобрений растения усваивают только часть.
    """
    return {name: kg_per_t * harvest / 1000 for name, kg_per_t in CROPS[crop]["removal"].items()}


def calc_money(area, harvest, price, cost_per_ha, fixed_cost=0):
    """Общие затраты добавляются один раз к расходам на всю площадь культуры. Без цены или затрат прибыли нет."""
    costs = cost_per_ha * area + fixed_cost if None not in (cost_per_ha, fixed_cost) else None
    revenue = harvest * price if price is not None else None
    return {
        "costs": costs,
        "revenue": revenue,
        "profit": revenue - costs if None not in (revenue, costs) else None,
        "break_even": costs / (area * price) if costs is not None and area and price else None,  # т/га, чтобы выйти в ноль
        "break_even_price": costs / harvest if costs is not None and harvest else None,  # ₽/т, чтобы выйти в ноль
    }


def calc_crop(fields, crop, price, cost, fixed_cost, capacity):
    """Одна культура на всех её полях: сбор, деньги и хранение в каждый год."""
    years = {}
    for weather in WEATHER:
        farm = calc_farm(fields, weather)
        area, tons = sum_by_crop(farm, "area")[crop], sum_by_crop(farm, "harvest")[crop]
        years[weather] = {"area": area, "tons": tons, **calc_storage(tons, capacity),
                          **calc_money(area, tons, price, cost, fixed_cost)}
    return years


# ---------- Вывод чисел ----------

def ru(number, digits=1):
    """1438.36 превращает в «1 438,4»."""
    text = f"{number:,.{digits}f}".replace(",", " ").replace(".", ",")
    return text.replace("-", "−")


def short(value):
    """Введённое число без лишних нулей: 62, 3,8 и 12,55."""
    return ru(value, 4).rstrip("0").rstrip(",")


def mass(tons, digits=0):
    """Тонны. Чем меньше сбор, тем больше знаков: 540, 59,9 и 2,41."""
    size = abs(tons)
    return ru(tons, max(digits, 0 if size >= 100 or not size else 1 if size >= 10 else 2))
