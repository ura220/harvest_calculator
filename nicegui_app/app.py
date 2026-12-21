"""Интерфейс калькулятора урожая, версия на NiceGUI.

Запуск из корня проекта: python nicegui_app/app.py
Формулы лежат в calc.py, здесь только ввод и вывод.
"""

import sys
from math import sqrt
from pathlib import Path

from nicegui import ui

# calc.py и checks.py лежат на уровень выше, в корне проекта
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calc import (
    BASE, COEFFICIENTS, CROPS, DISTRICTS, FACTORS, FINANCE, SEASONS,
    calc_farm, calc_money, calc_storage, harvest_by_crop, missing_data, read_csv, ru,
)
from checks import EXAMPLE, run_checks

UNKNOWN = "Не знаю"
START_DISTRICTS = ["Усть-Лабинский район", "Белоглинский район"]  # центральная и северная зоны
CROP_OF = {"winter_wheat": "пшеницы", "sunflower": "подсолнечника"}
COLORS = {"winter_wheat": "#dd9a00", "sunflower": "#2f8f5b"}
SKY = {  # цвет верхней панели зависит от сезона
    "Засуха": "#a94a24", "Неблагоприятный": "#56666f", "Базовый": "#2a679c", "Благоприятный": "#1f7680",
}
COST_LEVELS = {"cost_per_ha": "Низкие", "cost_per_ha_high": "Высокие"}

CSS = """
:root { --ink: #16212b; --soft: #5a6873; --line: #dbe2e7; --page: #f2f5f7; }
body { background: var(--page); color: var(--ink);
       font-family: "Avenir Next", "Segoe UI", system-ui, sans-serif; }
.nicegui-content { padding: 0; gap: 0; align-items: stretch; }
.wrap { width: 100%; max-width: 1240px; margin: 0 auto; padding: 0 28px; }
.num { font-variant-numeric: tabular-nums; }
.soft { color: var(--soft); }

.sky { color: #fff; transition: background-color .7s ease; padding: 22px 0 0; }
.sky-top { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
.brand { font-weight: 600; font-size: 17px; }
.sky-body { display: flex; justify-content: space-between; align-items: flex-end; gap: 40px; flex-wrap: wrap; }
.answer { flex: 1 1 480px; padding: 30px 0 34px; }
.answer .big { font-size: clamp(44px, 6vw, 76px); line-height: 1.02; font-weight: 600; letter-spacing: -.02em; }
.answer .line { font-size: 19px; line-height: 1.45; max-width: 34em; }
.what-if { background: #fff; color: var(--ink); border-radius: 8px; padding: 11px 18px; font-weight: 600;
           margin-top: 18px; cursor: pointer; border: 0; font-size: 16px; }
.what-if:hover { background: #ffe9d9; }
.farm { display: flex; align-items: flex-end; gap: 14px; min-height: 250px; }
.plot { text-align: left; font-size: 14px; line-height: 1.3; }
.plot-soil { margin-top: 8px; border-radius: 6px 6px 0 0;
             transition: width .6s ease, height .6s ease, background-size .6s ease; }

.seasons { display: flex; background: rgba(0,0,0,.18); border-radius: 9px; padding: 3px; flex-wrap: wrap; }
.seasons button { background: none; border: 0; color: #fff; padding: 7px 14px; border-radius: 7px;
                  cursor: pointer; font-size: 15px; }
.seasons button:hover { background: rgba(255,255,255,.14); }
.seasons button.on { background: #fff; color: var(--ink); font-weight: 600; }

section { padding: 34px 0 6px; }
h2 { font-size: 25px; line-height: 1.2; font-weight: 600; margin: 0 0 14px; letter-spacing: -.01em; }
.panel { background: #fff; border: 1px solid var(--line); border-radius: 10px; }

.field { padding: 16px 18px; border-left: 6px solid var(--crop); }
.field + .field { margin-top: 10px; }
.field-row { display: grid; grid-template-columns: 1.3fr .8fr 1.4fr 1.4fr 1fr .8fr 34px; gap: 12px;
             align-items: start; }
.field-out { text-align: right; line-height: 1.2; }
.field-out b { font-size: 23px; font-weight: 600; }
.note { background: #fff3d6; border-radius: 7px; padding: 9px 12px; margin-top: 10px; line-height: 1.4; }

.season-row { display: grid; grid-template-columns: 170px 1fr 100px 130px 190px; gap: 16px; align-items: center;
              width: 100%; text-align: left; padding: 12px 18px; background: none; border: 0;
              border-top: 1px solid var(--line); cursor: pointer; font-size: 16px; }
.season-row:hover { background: #f7fafb; }
.season-row.on { background: #eaf1f6; font-weight: 600; }
.season-head { cursor: default; border-top: 0; color: var(--soft); font-size: 14px; }
.season-head:hover { background: none; }
.right { text-align: right; }
.bar { display: flex; gap: 2px; height: 20px; }
.bar div { height: 100%; }
.bar div:last-child { border-radius: 0 4px 4px 0; }
.key { display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 7px; }

.pair { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.crop-card { padding: 18px 20px; }
.crop-title { font-size: 19px; font-weight: 600; margin-bottom: 10px; }
.triple { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.facts { display: grid; grid-template-columns: 1fr auto; gap: 7px 16px; margin-top: 16px; }
.loss { color: #a3271b; font-weight: 600; }

.chain { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 10px; }
.chain .step { max-width: 168px; line-height: 1.25; padding: 8px 12px; background: var(--page); border-radius: 7px; }
.chain .step small { display: block; color: var(--soft); font-size: 13px; }
.chain .step b { font-size: 20px; font-weight: 600; }
.chain .sign { font-size: 20px; padding-bottom: 9px; color: var(--soft); }
.chain .total { background: var(--ink); color: #fff; }
.chain .total small { color: #c7d2da; }
.case { width: 100%; padding: 16px 18px; margin-bottom: 10px; line-height: 1.5; }
.ok { color: #1c7044; font-weight: 600; }
.q-tab-panels { background: none; }
.q-tab-panel { padding: 16px 0 0; }

@media (max-width: 1000px) {
  .field-row { grid-template-columns: 1fr 1fr; }
  .field-out { text-align: left; }
  .pair, .triple { grid-template-columns: 1fr; }
  .season-row { grid-template-columns: 1fr auto; }
  .season-row .bar { grid-column: 1 / -1; }
  .season-head { display: none; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
"""


# ---------- Вывод чисел ----------

def rub(value):
    """1860278 превращает в «1,86 млн ₽», а 74646 в «75 тыс. ₽»."""
    if abs(value) >= 1_000_000:
        return f"{ru(value / 1e6, 2)} млн ₽"
    return f"{ru(value / 1e3, 0)} тыс. ₽"


def factor_text(value):
    """Поправка без лишних нулей: 1,00; 1,125; 0,9683."""
    text = ru(value, 4).rstrip("0")
    decimals = len(text.split(",")[1])
    return text + "0" * max(2 - decimals, 0)


# ---------- Что ввёл фермер ----------

def new_field(number):
    """Участок из контрольного примера: чётные пшеница, нечётные подсолнечник."""
    sample = EXAMPLE[number % len(EXAMPLE)]
    return {**sample, "district": START_DISTRICTS[number % len(START_DISTRICTS)]}


def start_state():
    return {
        "season": "Базовый",
        "fields": [new_field(0), new_field(1)],
        "price": {crop: sum(FINANCE[crop]["price"]) / 2 for crop in CROPS},
        "cost": {crop: FINANCE[crop]["cost_per_ha"][0] for crop in CROPS},
        "capacity": {"winter_wheat": 600, "sunflower": 120},
    }


def season_result(state, season):
    """Всё, что показываем по одному сезону: урожай, деньги и хранение."""
    farm = calc_farm(state["fields"], season)
    profit = {}
    for result in farm["fields"]:
        if result["harvest"] is not None:
            crop = result["crop"]
            money = calc_money(result, state["price"][crop] or 0, state["cost"][crop] or 0)
            profit[crop] = profit.get(crop, 0) + money["profit"]
    harvest = harvest_by_crop(farm)
    extra = {crop: calc_storage(tons, state["capacity"][crop] or 0)["extra"] for crop, tons in harvest.items()}
    return {"farm": farm, "total": farm["total"], "harvest": harvest, "profit": profit, "extra": extra}


def answer_lines(result):
    """Главный ответ фермеру простыми фразами."""
    if not result["harvest"]:
        return ["Укажите площадь хотя бы одного поля, и мы посчитаем сбор."]

    lines = []
    lacking = [f"{ru(tons)} т {CROP_OF[crop]}" for crop, tons in result["extra"].items() if tons > 0]
    lines.append(f"Не хватит места на {' и '.join(lacking)}." if lacking else "Весь урожай поместится в хранилище.")

    total = sum(result["profit"].values())
    lines.append(f"{'Прибыль' if total >= 0 else 'Убыток'} хозяйства {rub(abs(total))}.")
    for crop, profit in result["profit"].items():
        if profit < 0 and len(result["profit"]) > 1:
            lines.append(f"{CROPS[crop]} в минусе на {rub(abs(profit))}.")
    return lines


# ---------- Страница ----------

def page():
    ui.add_css(CSS)
    ui.colors(primary="#16212b")
    state = start_state()

    def update():
        """Любое изменение ввода: пересчитать и перерисовать результаты."""
        draw_season_buttons.refresh()
        draw_answer.refresh()
        resize_plots()
        draw_field_result.refresh()
        draw_notes.refresh()
        draw_seasons.refresh()
        draw_crop_facts.refresh()
        draw_steps.refresh()

    def set_season(season):
        state["season"] = season
        update()

    def setter(target, key):
        """Записать значение поля ввода в словарь и пересчитать."""
        def save(event):
            target[key] = event.value
            update()
        return save

    # --- Верхняя панель: ответ и поля в масштабе ---

    sky = ui.element("div").classes("sky")
    with sky, ui.element("div").classes("wrap"):

        @ui.refreshable
        def draw_season_buttons():
            with ui.element("div").classes("seasons"):
                for name in SEASONS:
                    with ui.element("button").classes("on" if name == state["season"] else "") \
                            .on("click", lambda name=name: set_season(name)):
                        ui.label(name)

        with ui.element("div").classes("sky-top"):
            ui.label("Калькулятор урожая, Краснодарский край").classes("brand")
            draw_season_buttons()

        @ui.refreshable
        def draw_answer():
            season = state["season"]
            result, usual = season_result(state, season), season_result(state, "Базовый")
            sky.style(f"background-color: {SKY[season]}")
            with ui.element("div").classes("answer"):
                ui.label(f"Соберёте {ru(result['total'])}\u00a0т").classes("big num")
                ui.element("div").style("height: 14px")
                if season != "Базовый" and usual["total"]:
                    change = result["total"] - usual["total"]
                    word = "меньше" if change < 0 else "больше"
                    ui.label(f"Это на {ru(abs(change))} т {word}, чем в базовый сезон.").classes("line num")
                for line in answer_lines(result):
                    ui.label(line).classes("line num")
                other = "Базовый" if season == "Засуха" else "Засуха"
                with ui.element("button").classes("what-if").on("click", lambda: set_season(other)):
                    ui.label("А если засуха?" if other == "Засуха" else "Вернуть базовый сезон")

        with ui.element("div").classes("sky-body"):
            with ui.element("div").style("flex: 1 1 560px"):
                draw_answer()
            farm_box = ui.element("div").classes("farm")

    plots = []

    def draw_plots():
        """Нарисовать поля заново: их число или культура изменились."""
        farm_box.clear()
        plots.clear()
        with farm_box:
            for _ in state["fields"]:
                with ui.element("div").classes("plot"):
                    title = ui.label().classes("num")
                    soil = ui.element("div").classes("plot-soil")
                plots.append((title, soil))
        resize_plots()

    def resize_plots():
        """Сторона квадрата пропорциональна корню из площади, поэтому поля в одном масштабе."""
        roots = [sqrt(field["area"] or 0) for field in state["fields"]]
        room = 430 - 14 * (len(roots) - 1)
        scale = min(200 / max(max(roots), 1), room / max(sum(roots), 1))
        for field, root, (title, soil) in zip(state["fields"], roots, plots):
            side = max(root * scale, 4)
            title.set_text(f"{ru(field['area'], 0)} га" if field["area"] else "? га")
            soil.style(
                f"width: {side:.0f}px; height: {side:.0f}px; background: repeating-linear-gradient("
                f"90deg, {COLORS[field['crop']]} 0 8px, rgba(255,255,255,.28) 8px 11px)"
            )

    # --- Поля ---

    with ui.element("div").classes("wrap"):
        with ui.element("section"):
            ui.html("<h2>Ваши поля</h2>", sanitize=False)

            @ui.refreshable
            def draw_field_result(number):
                if number >= len(state["fields"]):
                    return
                result = calc_farm(state["fields"], state["season"])["fields"][number]
                with ui.element("div").classes("field-out num"):
                    ui.html(f"<b>{ru(result['yield'], 2)}</b> т/га", sanitize=False)
                    harvest = f"{ru(result['harvest'])} т" if result["harvest"] is not None else "нет площади"
                    ui.label(harvest).classes("soft")

            @ui.refreshable
            def draw_notes(number):
                if number >= len(state["fields"]):
                    return
                field = state["fields"][number]
                if not field["area"]:
                    ui.label("Не указана площадь. Сбор посчитать нельзя, поле не вошло в общий итог.").classes("note")
                for note in missing_data(field, state["season"]):
                    ui.label(
                        f"Не указано: {note['title'].lower()}. Приняли 1,00, то есть «типично для края». "
                        f"По вариантам справочника вышло бы от {ru(note['min'], 2)} до {ru(note['max'], 2)} т/га. "
                        f"{note['hint']}"
                    ).classes("note num")

            @ui.refreshable
            def draw_fields():
                for number, field in enumerate(state["fields"]):
                    field["name"] = f"Поле {number + 1}"
                    draw_field(number, field)

            def draw_field(number, field):
                options = COEFFICIENTS[field["crop"]]

                def change_crop(event):
                    field.update(crop=event.value, variety=None, fertilizer=None)
                    rebuild()

                def change_area(event):
                    field["area"] = event.value
                    update()

                def change_district(event):
                    field["district"] = event.value
                    field["zone"] = DISTRICTS.get(event.value)
                    district.props(f'hint="{zone_hint(field)}"')
                    update()

                def change_option(event, factor):
                    field[factor] = None if event.value == UNKNOWN else event.value
                    update()

                def remove():
                    state["fields"].remove(field)
                    rebuild()

                with ui.element("div").classes("panel field").style(f"--crop: {COLORS[field['crop']]}"):
                    with ui.element("div").classes("field-row"):
                        ui.select(CROPS, label=field["name"], value=field["crop"], on_change=change_crop) \
                            .props("outlined dense")
                        ui.number("Площадь, га", value=field["area"], min=0, step=10, on_change=change_area) \
                            .props("outlined dense clearable")
                        district = ui.select(
                            [UNKNOWN, *DISTRICTS], label="Район", value=field["district"] or UNKNOWN,
                            with_input=True, on_change=change_district,
                        ).props(f'outlined dense hint="{zone_hint(field)}"')
                        for factor in ("variety", "fertilizer"):
                            ui.select(
                                [UNKNOWN, *options[factor]], label=FACTORS[factor], value=field[factor] or UNKNOWN,
                                on_change=lambda event, factor=factor: change_option(event, factor),
                            ).props("outlined dense")
                        draw_field_result(number)
                        if len(state["fields"]) > 1:
                            ui.button(icon="close", on_click=remove).props("flat round dense") \
                                .tooltip("Убрать поле")
                    draw_notes(number)

            def zone_hint(field):
                return f"{field['zone']} зона" if field["zone"] else "Зона не определена"

            def rebuild():
                """Состав полей изменился: перерисовать и ввод, и результаты."""
                draw_fields.refresh()
                draw_plots()
                update()

            def add_field():
                if len(state["fields"]) < 8:
                    state["fields"].append(new_field(len(state["fields"])))
                    rebuild()

            draw_fields()
            ui.button("Добавить поле", icon="add", on_click=add_field).props("flat no-caps").classes("mt-2")

        # --- Сезоны ---

        with ui.element("section"):
            ui.html("<h2>Что изменит погода</h2>", sanitize=False)

            @ui.refreshable
            def draw_seasons():
                results = {name: season_result(state, name) for name in SEASONS}
                longest = max(r["total"] for r in results.values()) or 1
                with ui.element("div").classes("panel num"):
                    with ui.element("div").classes("season-row season-head"):
                        ui.label("Сезон")
                        with ui.row().classes("gap-5"):
                            for crop, title in CROPS.items():
                                ui.html(f'<span class="key" style="background:{COLORS[crop]}"></span>{title}',
                                        sanitize=False)
                        for title in ("Сбор, т", "Прибыль", "Не поместится, т"):
                            ui.label(title).classes("right")
                    for name, result in results.items():
                        with ui.element("button").on("click", lambda name=name: set_season(name)) \
                                .classes("season-row" + (" on" if name == state["season"] else "")):
                            ui.label(name)
                            with ui.element("div").classes("bar"):
                                for crop, tons in result["harvest"].items():
                                    ui.element("div").style(
                                        f"width: {tons / longest * 100:.1f}%; background: {COLORS[crop]}"
                                    ).tooltip(f"{CROPS[crop]}: {ru(tons)} т")
                            ui.label(ru(result["total"])).classes("right")
                            profit = sum(result["profit"].values())
                            ui.label(rub(profit)).classes("right" + (" loss" if profit < 0 else ""))
                            ui.label(ru(sum(result["extra"].values()))).classes("right")

            draw_seasons()
            ui.html(
                "Засуха повторяет худший год из десяти, 2020-й. Неблагоприятный и благоприятный сезоны взяты по "
                "нижнему и верхнему квартилю урожайности фермеров края за 2015–2024 годы (Росстат).",
                sanitize=False,
            ).classes("soft").style("margin-top: 10px; max-width: 60em")

        # --- Деньги и хранилище ---

        with ui.element("section"):
            ui.html("<h2>Деньги и хранилище</h2>", sanitize=False)
            cost_inputs = {}

            def set_cost_level(event):
                for crop, number in cost_inputs.items():
                    number.set_value(FINANCE[crop][event.value][0])

            with ui.row().classes("items-center gap-4").style("margin-bottom: 14px"):
                ui.label("Цены и затраты учебные, на урожай они не влияют. Подставить затраты:").classes("soft")
                ui.toggle(COST_LEVELS, value="cost_per_ha", on_change=set_cost_level).props("no-caps unelevated")

            @ui.refreshable
            def draw_crop_facts(crop):
                result = season_result(state, state["season"])
                if crop not in result["harvest"]:
                    ui.label("Эта культура не посеяна или у поля нет площади.").classes("soft").style("margin-top: 16px")
                    return
                tons, profit, extra = result["harvest"][crop], result["profit"][crop], result["extra"][crop]
                price, cost = state["price"][crop], state["cost"][crop]
                free = calc_storage(tons, state["capacity"][crop] or 0)["free"]
                with ui.element("div").classes("facts num"):
                    ui.label("Сбор")
                    ui.label(f"{ru(tons)} т").classes("right")
                    ui.label("Прибыль" if profit >= 0 else "Убыток")
                    ui.label(rub(abs(profit))).classes("right" + (" loss" if profit < 0 else ""))
                    ui.label("Урожайность, при которой выходим в ноль")
                    ui.label(f"{ru((cost or 0) / price, 2)} т/га" if price else "нужна цена").classes("right")
                    ui.label("Разместить отдельно" if extra else "Останется места")
                    ui.label(f"{ru(extra or free)} т").classes("right" + (" loss" if extra else ""))
                    if extra:
                        low, high = FINANCE["any"]["storage"]
                        ui.label("Элеватор, за месяц")
                        ui.label(f"{ru(extra * low, 0)}–{ru(extra * high, 0)} ₽").classes("right")

            with ui.element("div").classes("pair"):
                for crop, title in CROPS.items():
                    with ui.element("div").classes("panel crop-card"):
                        ui.html(f'<span class="key" style="background:{COLORS[crop]}"></span>{title}',
                                sanitize=False).classes("crop-title")
                        with ui.element("div").classes("triple"):
                            ui.number("Цена, ₽/т", value=state["price"][crop], min=0, step=100,
                                      on_change=setter(state["price"], crop)).props("outlined dense")
                            cost_inputs[crop] = ui.number(
                                "Затраты, ₽/га", value=state["cost"][crop], min=0, step=1000,
                                on_change=setter(state["cost"], crop)).props("outlined dense")
                            ui.number("Хранилище, т", value=state["capacity"][crop], min=0, step=50,
                                      on_change=setter(state["capacity"], crop)).props("outlined dense")
                        draw_crop_facts(crop)

        # --- Подробности для проверки ---

        with ui.element("section").style("padding-bottom: 60px"):
            with ui.tabs().props("no-caps align=left dense") as tabs:
                for name in ("Как посчитано", "Проверки", "Источники", "Почему не нейросеть"):
                    ui.tab(name)

            @ui.refreshable
            def draw_steps():
                for result in calc_farm(state["fields"], state["season"])["fields"]:
                    with ui.element("div").classes("panel case"):
                        ui.label(f"{result['name']}, {CROPS[result['crop']].lower()}").style("font-weight: 600")
                        with ui.element("div").classes("chain num").style("margin-top: 10px"):
                            for position, (title, choice, value) in enumerate(result["steps"]):
                                if position:
                                    ui.label("×").classes("sign")
                                text = f"{ru(value, 2)} т/га" if title == "База" else factor_text(value)
                                ui.html(f"<small>{title}: {choice}</small><b>{text}</b>", sanitize=False) \
                                    .classes("step")
                            ui.label("=").classes("sign")
                            ui.html(f"<small>Урожайность</small><b>{ru(result['yield'], 2)} т/га</b>",
                                    sanitize=False).classes("step total")
                ui.label("Считаем без округления, округляем только то, что показываем.").classes("soft")

            with ui.tab_panels(tabs, value="Как посчитано").classes("w-full"):
                with ui.tab_panel("Как посчитано"):
                    draw_steps()
                with ui.tab_panel("Проверки"):
                    draw_checks()
                with ui.tab_panel("Источники"):
                    draw_sources()
                with ui.tab_panel("Почему не нейросеть"):
                    draw_why_formula()

    draw_plots()


# ---------- Вкладки, которые не зависят от ввода ----------

def draw_checks():
    ui.label("Три обязательные проверки кейса на контрольном примере. Ввод на странице на них не влияет.") \
        .classes("soft").style("margin-bottom: 10px")
    for number, check in enumerate(run_checks(), start=1):
        with ui.element("div").classes("panel case num"):
            ui.label(f"{number}. {check['title']}").style("font-weight: 600")
            ui.label(f"Входные данные: {check['input']}")
            ui.label(f"Ожидаемый результат: {check['expected']}")
            ui.label(f"Фактический результат: {check['actual']}")
            ui.label("Проверка пройдена" if check["passed"] else "Проверка не пройдена") \
                .classes("ok" if check["passed"] else "loss")


def draw_sources():
    titles = {"zone": "Зона", "variety": "Сорт", "fertilizer": "Удобрения", "weather": "Сезон"}
    status = {
        "zone": "Расчёт по нормам закона, точка отсчёта 1,00 (допущение)",
        "variety": "Расчёт по полевому опыту",
        "fertilizer": "Расчёт по полевому опыту, точка отсчёта 1,00 (допущение)",
        "weather": "Расчёт по Росстату, выбор лет и квартилей (допущение)",
    }
    finance = {
        "price": "Цена", "production_cost": "Себестоимость", "cost_per_ha": "Затраты, низкие",
        "cost_per_ha_high": "Затраты, высокие", "storage": "Хранение на элеваторе",
        "bulk_density": "Насыпная плотность (в расчёте не используется)",
    }
    units = {"rub/t": "₽/т", "rub/ha": "₽/га", "rub/t/month": "₽/т в месяц", "t/m3": "т/м³"}

    rows = [["Площадь уборки", "любая", "ввод", "га", "Данные фермера", ""]]
    for crop, value in BASE.items():
        rows.append(["База", CROPS[crop], ru(value, 2), "т/га", "Расчёт по Росстату, среднее за 2020–2024",
                     "https://www.fedstat.ru/indicator/31533"])
    for row in read_csv("coefficients.csv"):
        value = factor_text(float(row["coefficient"])) if row["coefficient"] else "не используется"
        rows.append([f"{titles[row['factor']]}: {row['option']}", CROPS[row["crop"]], value, "множитель",
                     status[row["factor"]], row["source"]])
    for row in read_csv("prices_costs.csv"):
        low, high = float(row["min"]), float(row["max"])
        digits = 2 if low < 1 else 0
        value = ru(low, digits) if low == high else f"{ru(low, digits)}–{ru(high, digits)}"
        rows.append([finance[row["parameter"]], CROPS.get(row["crop"], "любая"), value, units[row["unit"]],
                     "Учебное значение", row["source"]])

    ui.label("Район определяет зону по списку из закона края № 725-КЗ. Площадь, район, сорт и удобрения входят "
             "в расчёт напрямую, сезон задаёт сценарий, а цены и затраты на урожай не влияют.") \
        .classes("soft").style("margin-bottom: 10px")
    names = ["Параметр", "Культура", "Значение", "Единица", "Статус", "Источник"]
    table = ui.table(
        columns=[{"name": name, "label": name, "field": name, "align": "left"} for name in names],
        rows=[{"id": number, **dict(zip(names, row))} for number, row in enumerate(rows)],
        row_key="id", pagination=15,
    ).classes("w-full").props("flat bordered dense wrap-cells")
    table.add_slot("body-cell-Источник", """
        <q-td :props="props">
          <a v-if="props.value" :href="props.value" target="_blank" style="text-decoration: underline">открыть</a>
        </q-td>
    """)


def draw_why_formula():
    with ui.element("div").classes("panel case num").style("max-width: 60em"):
        ui.label("Мы проверили модель и отказались от неё").style("font-weight: 600")
        ui.label("Линейная регрессия предсказывала урожай подсолнечника по температуре июля. "
                 "Училась она на 2010–2024 годах, а проверяли её на двух следующих.")
        ui.table(
            columns=[{"name": n, "label": n, "field": n, "align": "left"}
                     for n in ("Год", "Прогноз модели, ц/га", "Собрали, ц/га")],
            rows=[
                {"Год": "2025, засушливый", "Прогноз модели, ц/га": "21,1", "Собрали, ц/га": "14,3"},
                {"Год": "2026", "Прогноз модели, ц/га": "27,1", "Собрали, ц/га": "26,7"},
            ],
        ).props("flat dense").style("margin: 10px 0")
        ui.label("В засушливый год модель ошиблась почти в полтора раза, а фермеру прогноз нужнее всего именно тогда. "
                 "Данных по отдельным полям в открытом доступе мы не нашли, поэтому считаем по формуле, "
                 "где виден каждый множитель.")
        ui.label("Собранный урожай за 2025 и 2026 годы: оперативные данные края.").classes("soft")


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        page, host="localhost", port=8080, title="Калькулятор урожая", favicon="🌾", language="ru", reload=False,
        show="--no-browser" not in sys.argv,
    )
