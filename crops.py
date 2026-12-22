"""Данные по культурам: сорта, вынос питания, демонстрационные цены.

Культура попадает сюда, только если по её сортам есть полевые опыты. Сами опыты лежат в trials.py.

factor это урожайность культуры относительно зерновых на той же почве (КубГАУ, таблица 11).
Источники собраны в SOURCES внизу файла. Цены и затраты демонстрационные, на урожай они не влияют.
"""

from trials import variety_factors

CROPS = {
    "winter_wheat": {
        "name": "Озимая пшеница", "color": "#EDB22C", "factor": 1.0,
        "removal": {"N": 33.0, "P₂O₅": 10.4, "K₂O": 21.7},
        "price": 9000, "cost": 45377, "capacity": 600,
    },
    "winter_barley": {
        "name": "Озимый ячмень", "color": "#D8C39A", "factor": 1.0,
        "removal": {"N": 27.3, "P₂O₅": 10.4, "K₂O": 23.6},
        "price": 11600, "cost": 41597, "capacity": 300,
    },
    "sunflower": {
        "name": "Подсолнечник", "color": "#74B87E", "factor": 0.5,
        "removal": {"N": 52.7, "P₂O₅": 19.6, "K₂O": 100.6},
        "price": 21750, "cost": 48797, "capacity": 120,
    },
}
for crop, data in CROPS.items():
    data["varieties"] = variety_factors(crop)  # {сорт: множитель}

KUBSAU = "https://kubsau.ru/upload/iblock/e0a/e0a25e8ed7fabc822ced9503f58c7090.pdf#page=113"
GOST = ("https://meganorm.ru/mega_doc/norm/gost-r_gosudarstvennyj-standart/9/"
        "gost_r_70229-2022_natsionalnyy_standart_rossiyskoy.html")
REMOVAL = "https://kubsau.ru/upload/iblock/284/28447c3deb0ec544abc94b12dfdd06ee.pdf#page=31"
FARM_MODEL = "https://www.jetbusiness.ru/business-plans/biznes-plan-fermerskogo-hoziaistva/"

# SOURCES[параметр][культура] = (статус, ссылка); "all" значит для всех культур
SOURCES = {
    "factor": {"all": ("Допущение: переводной коэффициент из таблицы 11 КубГАУ", KUBSAU),
               "winter_wheat": ("Норматив ГОСТа общий для зерновых", GOST),
               "winter_barley": ("Норматив ГОСТа общий для зерновых, от пшеницы не отличается", GOST)},
    "removal": {"all": ("Справочные данные КубГАУ, вместе с побочной продукцией", REMOVAL)},
    "price": {
        "winter_wheat": ("Демонстрационное, 4 класс, середина 7 300–10 700 ₽/т, 21.12.2026", "https://www.zerno.ru/regional-prices-wheat-minimum-and-maximum"),
        "winter_barley": ("Демонстрационное, индекс за июль 2026", "https://cbonds.ru/indexes/154306/"),
        "sunflower": ("Демонстрационное, середина 21 000–22 500 ₽/т, 21.12.2026", "https://zernoagent.ru/ceny/podsolnechnik/")},
    "cost": {
        "winter_wheat": ("Демонстрационное, модель хозяйства с урожаем 3,8 т/га", FARM_MODEL),
        "sunflower": ("Демонстрационное, модель хозяйства с урожаем 2,2 т/га", FARM_MODEL),
        "winter_barley": ("Демонстрационное, модель хозяйства с урожаем 3,2 т/га", FARM_MODEL)},
}
