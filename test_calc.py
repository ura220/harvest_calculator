"""Автотесты модели. Запуск: pytest"""

import pytest

from calc import (
    BASE, CARE, SCENARIOS, CLAY, COMPOSITION, DEPTH, HUMUS, USUAL, WEATHER, calc_crop, calc_farm, calc_field, calc_money,
    calc_removal, calc_storage, climate_factor, compare_crops, compare_varieties, field_problem, interpolate, known,
    mass, missing_data, missing_text, near_varieties, rain_limit_reached, short, soil_factor, soil_warnings, sum_by_crop,
)
from checks import EXAMPLE, run_checks
from crops import CROPS, SOURCES
from comparison.climate import zone_climates
from soils import DEFECTS, OWN_SOIL, SOILS, STATIONS, ZONES
from trials import TRIALS, local_varieties, variety_factors, variety_places

WHEAT, SUNFLOWER = EXAMPLE


@pytest.mark.parametrize("check", run_checks(), ids=lambda check: check["title"])
def test_required_checks(check):
    assert check["actual"] == check["expected"]


def test_control_example_by_hand():
    """Те же поля, посчитанные без calc.py: числа вписаны прямо из таблиц ГОСТа и справочников."""
    climate = 3949 * (646 / 940) / (162 + 100) / 10
    wheat = 3.32 * 1.4 * climate * (.97 + .03 * .6) * 1.09 * (1 - .02 * .4) * 1.05
    sunflower = 3.32 * 1.4 * climate * (.94 + .03 * .4) * 1.12 * (1 - .02 * .4) * .98 * .5 * 1.00
    farm = calc_farm(EXAMPLE)
    assert [field["yield"] for field in farm["fields"]] == pytest.approx([wheat, sunflower])
    assert farm["total"] == pytest.approx(wheat * 100 + sunflower * 50)


def test_reference_soil_of_the_standard_gives_one():
    """Эталон ГОСТа: гумус 4 %, слой 50 см, глина 50 %. Все коэффициенты равны 1."""
    field = {**WHEAT, "humus": 4, "depth": 50, "clay": 50, "defect": "Нет"}
    assert soil_factor(field) == pytest.approx(1)


@pytest.mark.parametrize("table, x, expected", [  # строки ГОСТа, которых нет среди узлов
    (HUMUS, 3.8, .99), (HUMUS, 7.3, 1.15), (HUMUS, 12, 1.16), (DEPTH, 22, .84), (DEPTH, 35, .94), (DEPTH, 45, .98),
    (DEPTH, 55, 1.02), (DEPTH, 65, 1.05), (DEPTH, 75, 1.07), (DEPTH, 150, 1.13), (CLAY, 15, .88), (CLAY, 25, .92),
    (CLAY, 35, .96), (CLAY, 45, .99), (CLAY, 67, .97), (CLAY, 72, .95), (CLAY, 88, .84), (CLAY, 100, .82),
])
def test_interpolation_is_close_to_the_standard(table, x, expected):
    assert interpolate(table, x) == pytest.approx(expected, abs=0.0101)


def test_climate_matches_published_value():
    """КубГАУ приводит для центральной зоны края 10, у нас по метеостанциям 10,4."""
    assert climate_factor(SOILS["Чернозём обыкновенный (Кубань)"]["climate"]) * 10 == pytest.approx(10, rel=0.05)


@pytest.mark.parametrize("zone", ZONES)
def test_climate_follows_from_station_norms(zone):
    """Климат в soils.py повторяется по месячным нормам станций из comparison/climate.csv."""
    assert climate_factor(ZONES[zone]) == pytest.approx(climate_factor(zone_climates()[zone]), rel=0.01)
    assert zone in STATIONS


def test_wet_year_adds_nothing_only_where_rain_is_enough():
    enough = {name for name, soil in SOILS.items() if rain_limit_reached(soil["climate"])}
    same = {name for name in SOILS if calc_field({**WHEAT, "soil": name}, "Влажный год")["yield"]
            == pytest.approx(calc_field({**WHEAT, "soil": name})["yield"])}
    assert enough == same == {"Дерново-подзолистая"}


def test_scenarios_of_the_farm():
    """Неблагоприятный, базовый и благоприятный сценарии: 531,9, 664,8 и 764,1 т, от −20 до +15 %."""
    totals = {SCENARIOS[weather]: calc_farm(EXAMPLE, weather)["total"] for weather in WEATHER}
    assert totals == pytest.approx({"неблагоприятный": 531.9, "базовый": 664.8, "благоприятный": 764.1}, abs=0.06)
    assert totals["неблагоприятный"] / totals["базовый"] == pytest.approx(0.80, abs=0.005)
    assert totals["благоприятный"] / totals["базовый"] == pytest.approx(1.15, abs=0.005)


def test_carbonates_lower_the_forecast():
    assert calc_field({**WHEAT, "defect": "Карбонатность"})["yield"] == pytest.approx(5.13, abs=0.005)


def test_missing_variety_tells_range_and_what_to_clarify():
    text = missing_text(missing_data({**WHEAT, "variety": None})[0])
    assert text.startswith("Не указано: сорт. Взяли типичный сорт, урожай может быть от ") and "Уточните сорт" in text


def test_missing_composition_tells_range():
    note = missing_data({**WHEAT, "humus": None})[0]
    assert (note["min"], note["max"]) == pytest.approx((4.69, 5.93), abs=0.005)
    note = missing_data({**WHEAT, **dict.fromkeys(COMPOSITION)})[0]
    assert (note["min"], note["max"]) == pytest.approx((3.55, 5.89), abs=0.005)


def test_climate_has_no_jumps():
    zone = {"heat": 3000, "rain": 1, "evaporation": 1000, "continentality": 170}
    values = [climate_factor({**zone, "rain": rain}) for rain in range(300, 1200)]
    assert all(0 <= after - before < 0.02 for before, after in zip(values, values[1:]))


@pytest.mark.parametrize("soil", SOILS)
def test_more_rain_never_hurts_the_forecast(soil):
    dry, usual, wet = (climate_factor(SOILS[soil]["climate"], share) for share in WEATHER.values())
    assert dry <= usual <= wet


def test_soil_changes_only_its_field():
    changed = calc_farm([WHEAT, {**SUNFLOWER, "defect": "Уплотнение"}])["fields"]
    assert changed[0]["harvest"] == pytest.approx(calc_field(WHEAT)["harvest"])
    assert changed[1]["harvest"] == pytest.approx(calc_field(SUNFLOWER)["harvest"] * 0.9)


def test_salt_hurts_wheat_more_than_sunflower():
    def loss(crop):
        salty = calc_field({**WHEAT, "crop": crop, "variety": None, "defect": "Засоление, среднее"})["yield"]
        return salty / calc_field({**WHEAT, "crop": crop, "variety": None})["yield"]
    assert loss("winter_wheat") == pytest.approx(0.7)
    assert loss("sunflower") == pytest.approx(0.8)


def test_every_soil_and_crop_can_be_calculated():
    for soil in SOILS:
        for crop, result in compare_crops({**WHEAT, "soil": soil}).items():
            assert result["yield"] > 0 and result["crop"] == crop
    for defect in DEFECTS.values():
        assert not isinstance(defect, dict) or set(defect) == set(CROPS)


def test_every_variety_has_a_trial():
    """Культура и сорт есть в списке, только если по ним есть полевой опыт."""
    assert {test["crop"] for test in TRIALS} == set(CROPS)
    for crop, data in CROPS.items():
        assert all(variety_places(crop, variety) for variety in data["varieties"])
    zones = {soil["zone"] for soil in SOILS.values()}
    for test in TRIALS:
        assert len(test["yields"]) >= 3 and test["link"].startswith("https://") and set(test["zones"]) <= zones


def test_variety_factor_by_hand():
    wheat = variety_factors("winter_wheat")
    assert wheat["Безостая 100"] == round(6.43 / ((6.59 + 6.43 + 6.38 + 6.27 + 6.16 + 4.89) / 6), 2) == 1.05
    # Таня была в двух опытах: 4,89 при среднем 6,12 и 6,24 при среднем 5,96
    assert wheat["Таня"] == pytest.approx((4.89 / 6.12 + 6.24 / 5.96) / 2, abs=0.01)
    assert compare_varieties(WHEAT)["Безостая 100"] == pytest.approx(calc_field(WHEAT)["yield"])


def test_varieties_tested_nearby_go_first():
    names = list(compare_varieties(WHEAT))
    near = local_varieties("winter_wheat", "Кубань")
    assert set(names[:len(near)]) == near and "Скипетр" not in near
    assert len(names) == len(CROPS["winter_wheat"]["varieties"])
    # В Черноземье опытов по ячменю нет: показываем все сорта
    assert local_varieties("winter_barley", "Курская область") == set(CROPS["winter_barley"]["varieties"])


def test_unknown_area_gives_yield_without_harvest():
    result = calc_field({**WHEAT, "area": None})
    assert result["harvest"] is None and result["yield"] > 0
    assert calc_farm([{**WHEAT, "area": None}, SUNFLOWER])["total"] == calc_field(SUNFLOWER)["harvest"]


@pytest.mark.parametrize("unknown, title", [
    ({"soil": None, "humus": None, "depth": None, "clay": None, "defect": None}, "тип почвы"),
    ({"humus": None}, "состав почвы (гумус)"), ({"variety": None}, "сорт"), ({"care": None}, "агротехника"),
])
def test_every_unknown_is_reported(unknown, title):
    field = {**WHEAT, **unknown}
    notes = missing_data(field)
    assert [note["title"] for note in notes] == [title]
    assert calc_field(field)["yield"] > 0
    if notes[0]["min"] is not None:
        assert notes[0]["min"] < notes[0]["max"]


def test_empty_composition_means_usual_for_this_soil():
    assert calc_field({**WHEAT, **dict.fromkeys(COMPOSITION)})["yield"] == pytest.approx(calc_field(WHEAT)["yield"])


def test_own_soil_uses_entered_composition():
    """Почва, вписанная вручную, считается по своему составу. Пропуски берём у эталона ГОСТа."""
    known = "Чернозём обыкновенный (Кубань)"
    composition = {key: SOILS[known][key] for key in COMPOSITION}
    own = {**WHEAT, "soil": OWN_SOIL, "defect": "Нет"}
    assert soil_factor({**own, **composition}) == pytest.approx(soil_factor({**own, **composition, "soil": known}))
    empty = {**own, **dict.fromkeys(COMPOSITION)}
    assert soil_factor(empty) == pytest.approx(1)
    assert "эталонной почвы" in missing_data(empty)[0]["assumed"]


@pytest.mark.parametrize("name", ["Каштановая", "Чернозём типичный (Черноземье)", "Дерново-подзолистая"])
def test_own_soil_uses_climate_of_its_zone(name):
    """Тот же состав, вписанный вручную, даёт тот же прогноз, если указать зону."""
    soil = SOILS[name]
    typed = {**WHEAT, "soil": name, "variety": None, **{key: soil[key] for key in (*COMPOSITION, "defect")}}
    own = {**typed, "soil": OWN_SOIL, "zone": soil["zone"]}
    assert calc_field(own)["yield"] == pytest.approx(calc_field(typed)["yield"])
    assert near_varieties(own) == near_varieties(typed)
    assert "zone" not in calc_field(own)["missing"]


def test_own_soil_without_zone_is_reported():
    field = {**WHEAT, "soil": OWN_SOIL, "zone": None}
    note = missing_data(field)[0]
    assert (note["title"], note["assumed"]) == ("зона", "взяли климат Кубани")
    assert note["min"] < calc_field(field)["yield"] <= note["max"]
    assert set(ZONES) == {soil["zone"] for soil in SOILS.values()}
    assert "zone" not in calc_field({**WHEAT, "zone": None})["missing"]


def test_care():
    usual, intensive = (calc_field({**WHEAT, "care": care})["yield"] for care in CARE)
    assert intensive / usual == pytest.approx(1.4)
    assert BASE == 3.32


def test_storage():
    assert calc_storage(700, 600) == {"stored": 600, "extra": 100, "free": 0}
    assert calc_storage(500, 600) == {"stored": 500, "extra": 0, "free": 100}
    assert calc_storage(500, None) == {"stored": 500, "extra": None, "free": None}


def test_removal():
    assert calc_removal("winter_wheat", harvest=500) == pytest.approx({"N": 16.5, "P₂O₅": 5.2, "K₂O": 10.85})


def test_money():
    money = calc_money(area=100, harvest=700, price=9_000, cost_per_ha=45_000, fixed_cost=90_000)
    assert money == pytest.approx({"costs": 4_590_000, "revenue": 6_300_000, "profit": 1_710_000, "break_even": 5.1,
                                   "break_even_price": 4_590_000 / 700})
    assert calc_money(100, 700, price=0, cost_per_ha=0)["break_even"] is None


@pytest.mark.parametrize("cost, fixed_cost", [(None, 0), (45_000, None)])
def test_unknown_costs_hide_profit(cost, fixed_cost):
    money = calc_money(area=100, harvest=700, price=9_000, cost_per_ha=cost, fixed_cost=fixed_cost)
    assert money == {"costs": None, "revenue": 6_300_000, "profit": None, "break_even": None, "break_even_price": None}


def test_only_numbers_from_zero_are_counted():
    assert [known(value) for value in (None, -5, float("nan"), float("inf"), 0, 7.5)] == [None, None, None, None, 0, 7.5]


def test_numbers_keep_enough_digits():
    assert [short(value) for value in (100, 3.8, 12.55, 0.04, 1_200)] == ["100", "3,8", "12,55", "0,04", "1 200"]
    assert [mass(value) for value in (540.06, 59.94, 2.408, 0)] == ["540", "59,9", "2,41", "0"]
    assert mass(664.82, 1) == "664,8"


def test_fields_of_one_crop_are_summed():
    farm = calc_farm([WHEAT, WHEAT, SUNFLOWER, {**WHEAT, "area": None}])
    assert sum_by_crop(farm, "area") == {"winter_wheat": 200, "sunflower": 50}
    assert sum(sum_by_crop(farm, "harvest").values()) == pytest.approx(farm["total"])


def test_crop_by_years():
    years = calc_crop([WHEAT, WHEAT, SUNFLOWER], "winter_wheat", price=9_000, cost=45_377, fixed_cost=0, capacity=600)
    assert list(years) == list(WEATHER)
    assert years[USUAL]["tons"] == pytest.approx(2 * calc_field(WHEAT)["harvest"])
    assert years[USUAL]["area"] == 200 and years[USUAL]["free"] == 0
    assert years["Сухой год"]["profit"] < years[USUAL]["profit"] < years["Влажный год"]["profit"]


def test_every_number_has_a_status():
    for key in SOURCES:
        for crop, data in CROPS.items():
            assert key in data
            assert not data[key] or crop in SOURCES[key] or "all" in SOURCES[key]
    assert all(soil["status"] for soil in SOILS.values()) and USUAL in WEATHER


@pytest.mark.parametrize("key, value", [
    ("humus", 105), ("humus", -0.1), ("clay", 100.1), ("clay", -1), ("depth", -1),
    ("humus", float("nan")), ("area", float("inf")), ("area", -10),
])
def test_bad_input_is_excluded_before_forecasting(key, value):
    field = {**WHEAT, key: value}
    assert field_problem(field)
    with pytest.raises(ValueError):
        calc_field(field)


@pytest.mark.parametrize("key, value, limit", [("humus", 9, 7.8), ("depth", 150, 124), ("clay", 0, 1)])
def test_outside_table_reports_limit(key, value, limit):
    field = {**WHEAT, key: value}
    assert not field_problem(field)
    assert str(limit).replace(".", ",") in soil_warnings(field)[0]
    assert calc_field(field)["yield"] == calc_field({**field, key: limit})["yield"]
    assert not soil_warnings({**field, key: limit})


@pytest.mark.parametrize("area", [None, 0])
def test_partial_farm_identifies_the_excluded_field(area):
    fields = [{**WHEAT, "area": area}, SUNFLOWER]
    assert "площадь" in field_problem(fields[0])
    valid = [field for field in fields if not field_problem(field)]
    assert valid == [SUNFLOWER]
    assert calc_farm(valid)["total"] == pytest.approx(124.7640183)


def test_missing_soil_discloses_climate():
    assert "климат Кубани" in missing_data({**WHEAT, "soil": None})[0]["assumed"]


def test_missing_price_and_zero_price_are_distinct():
    def scenario(price):
        return calc_crop(EXAMPLE, "winter_wheat", price, 45_377, 100_000, 600)[USUAL]

    blank, zero, normal = (scenario(price) for price in (None, 0, 9_000))
    assert blank["profit"] is blank["revenue"] is blank["break_even"] is None
    assert zero["break_even"] is None and zero["revenue"] == 0
    assert zero["profit"] == -4_637_700 and normal["profit"] > 0
    assert blank["tons"] == zero["tons"] == normal["tons"]
    assert blank["free"] == zero["free"] == normal["free"]
