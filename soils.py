"""Характеристики почв: состав и климат зоны, где такая почва лежит.

Урожаев здесь нет. Состав это обычное значение для пашни, фермер может вписать своё.
Источники: ЕГРПР (реестр почв), КубГАУ (монография), Алябина и др. (классы мощности и глины),
«Агрохимия» 2021 № 3 (гумус пашни по областям). Подробно в docs/parameters.md.
"""

EGRPR = "https://egrpr.esoil.ru/content/soils/soil{}.html"
KUBSAU = "https://kubsau.ru/upload/iblock/e0a/e0a25e8ed7fabc822ced9503f58c7090.pdf"
CLASSES = "https://files.soil-db.ru/files2/raschet_normativnoj_urozhajnosti.pdf"
HUMUS_CENTRE = "https://sciencejournals.ru/view-article/?j=agro&y=2021&v=0&n=3&a=Agro2103011Lukin"
STATIONS = "http://www.pogodaiklimat.ru/climate.php"


def climate(heat, rain, evaporation, continentality):
    """Сумма температур выше 10 °C; осадки и испаряемость, мм в год; континентальность."""
    return {"heat": heat, "rain": rain, "evaporation": evaporation, "continentality": continentality}


# Климат посчитан по нормам метеостанций зоны, формулы в docs/parameters.md
KUBAN = climate(3949, 646, 940, 162)      # Краснодар и Приморско-Ахтарск, среднее
KURSK = climate(2670, 631, 695, 153)
ELETS = climate(2635, 562, 671, 156)      # Липецкая область
VORONEZH = climate(2833, 572, 733, 158)
TULA = climate(2368, 615, 592, 148)
ROSTOV = climate(3522, 609, 941, 170)
ERSHOV = climate(2950, 378, 921, 191)     # Саратовское Заволжье
VOLGOGRAD = climate(3503, 390, 1149, 187)
RYAZAN = climate(2398, 594, 604, 150)
OREL = climate(2520, 625, 614, 148)
MOSCOW = climate(2367, 712, 551, 142)


def soil(zone, zone_climate, humus, depth, clay, sources, status, subtype=1.0, defect="Нет"):
    return {"zone": zone, "climate": zone_climate, "humus": humus, "depth": depth, "clay": clay,
            "subtype": subtype, "defect": defect, "sources": sources, "status": status}


# subtype: выщелоченный чернозём 0,98 и оподзоленный 0,95 (ГОСТ Р 70229-2022)
SOILS = {
    "Чернозём обыкновенный (Кубань)": soil(
        "Кубань", KUBAN, 3.8, 80, 62, [KUBSAU, EGRPR.format(124)], "по источникам"),
    "Чернозём типичный (Кубань)": soil(
        "Кубань", KUBAN, 3.5, 120, 62, [KUBSAU, EGRPR.format(123)], "по источникам"),
    "Чернозём выщелоченный (Кубань)": soil(
        "Кубань", KUBAN, 3.2, 100, 62, [KUBSAU, EGRPR.format(122)], "по источникам", subtype=0.98),
    "Лугово-чернозёмная (Кубань)": soil(
        "Кубань", KUBAN, 3.8, 70, 57, [EGRPR.format(136)], "гумус допущение, как у соседних чернозёмов",
        defect="Переувлажнение"),
    "Чернозём слитой (Кубань)": soil(
        "Кубань", KUBAN, 3.8, 120, 74, [EGRPR.format(133)], "гумус допущение, как у соседних чернозёмов",
        defect="Слитость"),
    "Чернозём типичный (Черноземье)": soil(
        "Курская область", KURSK, 4.6, 100, 53, [HUMUS_CENTRE, CLASSES], "по источникам, глина допущение"),
    "Чернозём выщелоченный (Черноземье)": soil(
        "Липецкая область", ELETS, 5.5, 60, 53, [HUMUS_CENTRE, CLASSES], "по источникам, глина допущение",
        subtype=0.98),
    "Чернозём обыкновенный (Черноземье)": soil(
        "Воронежская область", VORONEZH, 5.6, 60, 53, [HUMUS_CENTRE, CLASSES], "по источникам, глина допущение"),
    "Чернозём оподзоленный": soil(
        "Тульская область", TULA, 4.7, 60, 53, [EGRPR.format(116), CLASSES], "по источникам", subtype=0.95),
    "Чернозём южный": soil(
        "Ростовская область", ROSTOV, 3.0, 60, 53, [EGRPR.format(120), CLASSES],
        "гумус по нижней границе реестра, глина допущение"),
    "Тёмно-каштановая": soil(
        "Саратовское Заволжье", ERSHOV, 3.0, 50, 34, [EGRPR.format(143)], "гумус по нижней границе реестра"),
    "Каштановая": soil(
        "Волгоградская область", VOLGOGRAD, 2.5, 40, 35, [EGRPR.format(144), CLASSES],
        "гумус по нижней границе реестра"),
    "Тёмно-серая лесная": soil(
        "Рязанская область", RYAZAN, 5.0, 30, 46, [EGRPR.format(104)], "гумус по нижней границе реестра"),
    "Серая лесная": soil(
        "Орловская область", OREL, 4.0, 25, 35, [EGRPR.format(103)], "гумус по нижней границе реестра"),
    "Дерново-подзолистая": soil(
        "Московская область", MOSCOW, 1.9, 23, 36, [EGRPR.format("042")], "по источникам"),
}

ZONES = {data["zone"]: data["climate"] for data in SOILS.values()}  # {зона: климат}

# Если тип почвы неизвестен: эталон ГОСТа, чернозём Краснодарского края на лёссе
REFERENCE_SOIL = soil("Кубань", KUBAN, 4.0, 50, 50, [], "эталон ГОСТа")
OWN_SOIL = "Своя почва"  # состав и зону указал фермер, пропуски берём у REFERENCE_SOIL


def by_crop(grain, sunflower):
    return {"winter_wheat": grain, "winter_barley": grain, "sunflower": sunflower}


# Недостатки почвы, ГОСТ Р 70229-2022. Одно число действует для всех культур.
DEFECTS = {
    "Нет": 1.0,
    "Уплотнение": 0.90,
    "Слитость": 0.80,
    "Переувлажнение": 0.80,
    "Смыв, средний": 0.90,
    "Засоление, слабое": by_crop(.85, .90),
    "Засоление, среднее": by_crop(.70, .80),
    "Солонцеватость, слабая": by_crop(.80, .75),
    "Солонцеватость, средняя": by_crop(.56, .40),
}
