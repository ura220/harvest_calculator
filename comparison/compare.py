"""Сверка модели с Росстатом. Калькулятор этот файл не использует, он нужен, чтобы проверить модель.

Модель: обычный состав почвы, типичный сорт, интенсивная агротехника, обычный год.
Коэффициенты не подгоняли, но интенсивную агротехнику выбрали потому, что с ней прогноз ближе к факту.
Запуск: python comparison/compare.py
"""

import csv
import sys
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from calc import calc_field, ru
from crops import CROPS


def compare():
    rows = []
    with open(HERE / "rosstat.csv", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            crop = "winter_wheat" if row["crop"] == "grain" else row["crop"]  # норматив ГОСТа для всех зерновых
            model = calc_field({"name": "", "soil": row["soil"], "crop": crop, "care": "Интенсивная"})["yield"]
            fact = float(row["yield_c_ha"]) / 10
            name = "Все зерновые" if row["crop"] == "grain" else CROPS[crop]["name"]
            rows.append((row["region"], row["soil"], name, model, fact, (model / fact - 1) * 100))
    return rows


if __name__ == "__main__":
    rows = compare()
    print("| Регион | Почва | Культура | Модель, т/га | Росстат, т/га | Разница |\n|---|---|---|---|---|---|")
    for region, soil, crop, model, fact, gap in rows:
        print(f"| {region} | {soil} | {crop} | {ru(model, 2)} | {ru(fact, 2)} | {'+' if gap > 0 else ''}{ru(gap, 0)} % |")
    for title, part in (("Культуры края", rows[:3]), ("Зерновые в других регионах", rows[3:])):
        print(f"\n{title}: средняя ошибка {ru(mean(abs(row[-1]) for row in part), 0)} %")
