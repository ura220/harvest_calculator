"""Климат зон из норм метеостанций. Калькулятор берёт готовые числа из soils.py, здесь видно, откуда они.

В climate.csv месячные нормы 12 станций: температура, осадки, влажность. Влажность для Волгограда и Ершова
взята из NASA POWER, на сайте со станциями её нет. Запуск: python comparison/climate.py
"""

import csv
import sys
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from calc import climate_factor, interpolate, ru
from soils import ZONES

DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MIDDLES = [sum(DAYS[:month]) + DAYS[month] / 2 for month in range(12)]  # середина каждого месяца, день года


def heat_sum(temperatures):
    """Сумма суточных температур выше 10 °C. Между серединами месяцев проводим прямую."""
    year = [(MIDDLES[-1] - 365, temperatures[-1]), *zip(MIDDLES, temperatures), (MIDDLES[0] + 365, temperatures[0])]
    daily = [interpolate(year, day + 0.5) for day in range(365)]
    return sum(value for value in daily if value > 10)


def station_climate(months, warmer=0):
    """Четыре числа климата по 12 месяцам одной станции. warmer сдвигает все температуры, °C."""
    temperatures = [float(month["temperature_c"]) + warmer for month in months]
    return {
        "heat": heat_sum(temperatures),
        "rain": sum(float(month["rain_mm"]) for month in months),
        "evaporation": sum(0.0018 * (25 + t) ** 2 * (100 - float(month["humidity_pct"]))  # формула Иванова
                           for t, month in zip(temperatures, months)),
        "continentality": min(360 * (max(temperatures) - min(temperatures)) / (float(months[0]["latitude"]) + 10), 200),
    }


def zone_climates(warmer=0):
    """{зона: климат}. Для Кубани это среднее двух станций."""
    stations = {}
    with open(HERE / "climate.csv", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            stations.setdefault((row["zone"], row["station"]), []).append(row)
    zones = {}
    for (zone, _), months in stations.items():
        zones.setdefault(zone, []).append(station_climate(months, warmer))
    return {zone: {key: mean(one[key] for one in parts) for key in parts[0]} for zone, parts in zones.items()}


if __name__ == "__main__":
    print("| Зона | Тепло, °C | Осадки, мм | Испаряемость, мм | Континентальность | Климат | В soils.py |\n|---|---|---|---|---|---|---|")
    for zone, climate in zone_climates().items():
        print(f"| {zone} | {' | '.join(ru(value, 0) for value in climate.values())} | "
              f"{ru(climate_factor(climate), 3)} | {ru(climate_factor(ZONES[zone]), 3)} |")
    usual, warm = zone_climates()["Кубань"], zone_climates(warmer=1)["Кубань"]
    print("\nКубань, если весь год теплее на 1 °C:")
    for share in (0.8, 1.0, 1.2):
        change = climate_factor(warm, share) / climate_factor(usual, share) - 1
        print(f"осадки {share:.0%} нормы: урожай {'+' if change > 0 else ''}{ru(change * 100, 1)} %")
