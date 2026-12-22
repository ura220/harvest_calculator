"""Три обязательные проверки из условия кейса.

Запуск: python checks.py
Те же проверки показывает вкладка «Проверки» в приложении.
"""

from calc import calc_farm, missing_data, ru

# Контрольный пример из docs/parameters.md
EXAMPLE = [
    {"name": "Поле 1", "area": 100, "soil": "Чернозём обыкновенный (Кубань)",
     "humus": 3.8, "depth": 80, "clay": 62, "defect": "Нет",
     "crop": "winter_wheat", "variety": "Безостая 100", "care": "Интенсивная"},
    {"name": "Поле 2", "area": 50, "soil": "Чернозём выщелоченный (Кубань)",
     "humus": 3.2, "depth": 100, "clay": 62, "defect": "Нет",
     "crop": "sunflower", "variety": "Фортими", "care": "Интенсивная"},
]


def describe(farm):
    parts = [f"{r['name']}: {ru(r['yield'], 2)} т/га, {ru(r['harvest'])} т" for r in farm["fields"]]
    return "; ".join(parts) + f"; всего {ru(farm['total'])} т"


def check_two_fields():
    return {
        "title": "Два участка с разными культурами",
        "input": "Поле 1: 100 га, обыкновенный чернозём Кубани (гумус 3,8 %, слой 80 см, глина 62 %), пшеница "
                 "Безостая 100. Поле 2: 50 га, выщелоченный чернозём Кубани (3,2 %, 100 см, 62 %), подсолнечник "
                 "Фортими. Агротехника интенсивная, год обычный",
        "expected": "Поле 1: 5,40 т/га, 540,1 т; Поле 2: 2,50 т/га, 124,8 т; всего 664,8 т",
        "actual": describe(calc_farm(EXAMPLE)),
    }


def check_double_area():
    field_1, field_2 = EXAMPLE
    doubled = [{**field_1, "area": field_1["area"] * 2}, field_2]
    return {
        "title": "Площадь участка увеличена вдвое",
        "input": "Те же участки, площадь поля 1 изменена со 100 на 200 га",
        "expected": "Поле 1: 5,40 т/га, 1 080,1 т; Поле 2: 2,50 т/га, 124,8 т; всего 1 204,9 т",
        "actual": describe(calc_farm(doubled)),
    }


def check_missing_data():
    field_1, field_2 = EXAMPLE
    unknown = {**field_1, "soil": None, "humus": None, "depth": None, "clay": None, "defect": None}
    warning = " ".join(
        f"не указано: {n['title']}, {n['assumed']}, возможно от {ru(n['min'], 2)} до {ru(n['max'], 2)} т/га. {n['hint']}"
        for n in missing_data(unknown)
    )
    return {
        "title": "Часть данных отсутствует",
        "input": "Те же участки, тип почвы поля 1 не указан",
        "expected": "Поле 1: 5,06 т/га, 505,5 т; Поле 2: 2,50 т/га, 124,8 т; всего 630,3 т. "
                    "Предупреждение: не указано: тип почвы, взяли эталонную почву ГОСТа и климат Кубани, "
                    "возможно от 1,64 до 5,49 т/га. "
                    "Уточните тип по материалам почвенного обследования или паспорту поля.",
        "actual": f"{describe(calc_farm([unknown, field_2]))}. Предупреждение: {warning}",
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
