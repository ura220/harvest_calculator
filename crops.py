"""Данные по культурам: сорта, семена, вынос питания, учебные цены.

Культура попадает сюда, только если по её сортам есть полевые опыты. Сами опыты лежат в trials.py.

factor это урожайность культуры относительно зерновых на той же почве (КубГАУ, таблица 11).
Источники собраны в SOURCES внизу файла. Цены и затраты учебные, на урожай они не влияют.
"""

from trials import variety_factors

CROPS = {
    "winter_wheat": {
        "name": "Озимая пшеница", "color": "#EDB22C", "factor": 1.0,
        "seed_rate": 210, "removal": {"N": 33.0, "P₂O₅": 10.4, "K₂O": 21.7},
        "price": 9000, "cost": 45377, "capacity": 600,
    },
    "winter_barley": {
        "name": "Озимый ячмень", "color": "#D8C39A", "factor": 1.0,
        "seed_rate": 170, "removal": {"N": 27.3, "P₂O₅": 10.4, "K₂O": 23.6},
        "price": 11600, "cost": 45377, "capacity": 300,
    },
    "sunflower": {
        "name": "Подсолнечник", "color": "#74B87E", "factor": 0.5,
        "seed_rate": 4.2, "removal": {"N": 52.7, "P₂O₅": 19.6, "K₂O": 100.6},
        "price": 21750, "cost": 48797, "capacity": 120,
    },
}
for crop, data in CROPS.items():
    data["varieties"] = variety_factors(crop)  # {сорт: множитель}

KUBSAU = "https://kubsau.ru/upload/iblock/e0a/e0a25e8ed7fabc822ced9503f58c7090.pdf#page=113"
SEEDS = "https://ukragroconsult.com/ru/news/k-kazhdomu-polyu-v-agroprodservise-podbirayut-individualnye-normy-vyseva/"
BARLEY = "https://agris.fao.org/search/ru/records/6943c426f2f3b9724407600e"
REMOVAL = "https://kubsau.ru/upload/iblock/284/28447c3deb0ec544abc94b12dfdd06ee.pdf#page=31"
FARM_MODEL = "https://www.jetbusiness.ru/business-plans/biznes-plan-fermerskogo-hoziaistva/"

# SOURCES[параметр][культура] = (статус, ссылка); "all" значит для всех культур
SOURCES = {
    "factor": {"all": ("Расчёт по таблице 11 КубГАУ: культура / зерновые", KUBSAU),
               "winter_wheat": ("Норматив ГОСТа задан для зерновых", ""),
               "winter_barley": ("Норматив ГОСТа задан для зерновых", "")},
    "seed_rate": {"all": ("Учебное: число семян из практики хозяйства × обычная масса 1000 семян", SEEDS),
                  "winter_wheat": ("Допущение: 5 млн семян × 42 г на тысячу", ""),
                  "winter_barley": ("Расчёт по опыту: 4 млн семян × 43 г на тысячу", BARLEY)},
    "removal": {"all": ("Справочные данные КубГАУ, вместе с побочной продукцией", REMOVAL)},
    "price": {
        "winter_wheat": ("Учебное, 4 класс, 21.12.2026", "https://www.zerno.ru/regional-prices-wheat-minimum-and-maximum"),
        "winter_barley": ("Учебное, индекс за июль 2026", "https://cbonds.ru/indexes/154306/"),
        "sunflower": ("Учебное, 21.12.2026", "https://zernoagent.ru/ceny/podsolnechnik/")},
    "cost": {
        "winter_wheat": ("Учебное, модель хозяйства", FARM_MODEL),
        "sunflower": ("Учебное, модель хозяйства", FARM_MODEL),
        "winter_barley": ("Допущение: как у пшеницы", "")},
}
