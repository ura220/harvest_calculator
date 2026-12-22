"""Три обязательные проверки из условия кейса.

Запуск: python checks.py
Те же проверки показывает вкладка «Проверки» в приложении.
"""

from calc import calc_farm, missing_data, ru

# Контрольный пример из docs/parameters.md
EXAMPLE = [
    {"name": "Поле 1", "crop": "winter_wheat", "area": 100, "zone": "Центральная",
     "soil": "Обыкновенный чернозём", "variety": "Безостая 100", "fertilizer": "N80P60K40"},
    {"name": "Поле 2", "crop": "sunflower", "area": 50, "zone": "Северная",
     "soil": "Обыкновенный чернозём", "variety": "Раннеспелый гибрид или среднеспелый сорт", "fertilizer": "N20P30"},
]


def describe(farm):
    parts = [
        f"{r['name']}: {ru(r['yield'], 2)} т/га, {ru(r['harvest'])} т" for r in farm["fields"]
    ]
    return "; ".join(parts) + f"; всего {ru(farm['total'])} т"


def check_two_fields():
    return {
        "title": "Два участка с разными культурами",
        "input": "Поле 1: пшеница, 100 га, центральная зона, обыкновенный чернозём, Безостая 100, N80P60K40. "
                 "Поле 2: подсолнечник, 50 га, северная зона, обыкновенный чернозём, "
                 "раннеспелый гибрид, N20P30",
        "expected": "Поле 1: 7,19 т/га, 719,2 т; Поле 2: 2,17 т/га, 108,7 т; всего 827,9 т",
        "actual": describe(calc_farm(EXAMPLE)),
    }


def check_double_area():
    field_1, field_2 = EXAMPLE
    doubled = [{**field_1, "area": field_1["area"] * 2}, field_2]
    return {
        "title": "Площадь участка увеличена вдвое",
        "input": "Те же участки, площадь поля 1 изменена со 100 на 200 га",
        "expected": "Поле 1: 7,19 т/га, 1 438,4 т; Поле 2: 2,17 т/га, 108,7 т; всего 1 547,1 т",
        "actual": describe(calc_farm(doubled)),
    }


def check_missing_data():
    field_1, field_2 = EXAMPLE
    unknown = {**field_1, "variety": None}
    farm = calc_farm([unknown, field_2])
    notes = missing_data(unknown)
    warning = " ".join(f"не указано: {n['title'].lower()}. {n['hint']}" for n in notes)
    return {
        "title": "Часть данных отсутствует",
        "input": "Те же участки, сорт пшеницы не указан",
        "expected": "Поле 1: 6,85 т/га, 684,9 т; Поле 2: 2,17 т/га, 108,7 т; всего 793,7 т. "
                    "Предупреждение: не указано: сорт. "
                    "Уточните сорт или гибрид по документам на семена.",
        "actual": f"{describe(farm)}. Предупреждение: {warning}",
    }


def run_checks():
    checks = [check_two_fields(), check_double_area(), check_missing_data()]
    for check in checks:
        check["passed"] = check["expected"] == check["actual"]
    return checks


if __name__ == "__main__":
    for number, check in enumerate(run_checks(), start=1):
        print(f"{number}. {check['title']}: {'ПРОЙДЕНА' if check['passed'] else 'НЕ ПРОЙДЕНА'}")
        print(f"   Вход:      {check['input']}")
        print(f"   Ожидалось: {check['expected']}")
        print(f"   Получено:  {check['actual']}\n")
