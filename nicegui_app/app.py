"""Интерфейс калькулятора урожая на NiceGUI.

Запуск из корня проекта: python nicegui_app/app.py
Формулы лежат в calc.py, почвы в soils.py, культуры в crops.py. Здесь только ввод и вывод.
Слева фермер отвечает на вопросы, справа сразу виден прогноз.
"""

import argparse
import re
import sys
from pathlib import Path

from nicegui import app, native, ui

# calc.py и справочники лежат на уровень выше, в корне проекта
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calc import (
    CARE, COMPOSITION, SCENARIOS, USUAL, WEATHER, calc_crop, calc_field, calc_removal, compare_crops, compare_varieties,
    area_error, field_problem, field_soil, input_errors, known, mass, missing_data, missing_text, near_varieties,
    rain_limit_reached, ru, short, soil_parts, soil_warnings,
)
from checks import EXAMPLE, run_checks
from crops import CROPS, SOURCES
from soils import DEFECTS, OWN_SOIL, REFERENCE_SOIL, SOILS, STATION, STATIONS, ZONES
from trials import TRIALS, variety_places

ICONS = {crop: (Path(__file__).parent / "icons" / f"{crop}.svg").read_text(encoding="utf-8") for crop in CROPS}
MANUAL = "Ввести вручную"
HINT = 'display-value="Выберите"'  # подсказка в пустом списке, самим вариантом она не бывает
IN_YEAR = dict(zip(WEATHER, ("в сухой год", "в обычный год", "во влажный год")))
VERDICTS = ["Не окупится даже во влажный год", "Окупится только во влажный год",
            "Не окупится только в сухой год", "Окупится даже в сухой год"]
MONEY = {"price": "Цена, ₽/т", "cost": "Затраты, ₽/га", "fixed_cost": "Разовые, ₽", "capacity": "Склад, т"}
NUTRIENTS = {"N": "азот", "P₂O₅": "фосфор", "K₂O": "калий"}
FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Golos+Text:wght@400;500;600;700'
         '&family=Sofia+Sans+Extra+Condensed:wght@800;900&display=swap">')

# При перерисовке страница на миг становится короче, и прокрутка сбивается.
# Поэтому после каждого действия секунду держим прежнюю высоту.
KEEP_SCROLL = """<script>
(() => {
  let timer;
  const hold = () => {
    const split = document.querySelector(".split");
    if (!split) return;
    clearTimeout(timer);
    split.style.minHeight = split.offsetHeight + "px";
    timer = setTimeout(() => { split.style.minHeight = ""; }, 1000);
  };
  for (const name of ["click", "keydown", "input"]) document.addEventListener(name, hold, true);
})();
</script>"""

CSS = """
:root { --ink: #1F1A17; --soft: #625B55; --line: #DEE1DB; --edge: #857E77; --dark: #2A211C; }
/* иначе при перерисовке браузер теряет свою точку привязки и прыгает наверх */
html, body { overflow-anchor: none; }
body { background: #fff; color: var(--ink); font: 16px/1.45 "Golos Text", "Segoe UI", Arial, sans-serif; }
.nicegui-content { padding: 0; gap: 0; align-items: stretch; }
.head, .foot { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 12px; padding: 18px 40px;
               border-bottom: 1px solid var(--line); }
.soft { color: var(--soft); font-size: 14px; }
.notice { padding: 12px 16px; background: #FFF2D6; color: #522D0A; font-size: 15px; }
.scenarios { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px 16px; padding: 0 40px 20px;
             font-size: 15px; background: var(--dark); color: #fff; }
.scenarios small { display: block; font-size: 14px; font-weight: 400; color: #D9D3CD; }
.scenarios .range { grid-column: 1 / -1; }
.year small { display: block; font-size: 13px; font-weight: 400; }
.calculation summary { padding: 4px 0; }
.calculation[open] { padding-bottom: 4px; }
.b { font-weight: 600; font-size: 18px; line-height: 1.45; letter-spacing: 0; margin: 0; }
.num { font-variant-numeric: tabular-nums; }
.split { display: flex; flex-wrap: wrap; align-items: stretch; min-height: calc(100vh - 114px); }
.form { flex: 1 1 440px; min-width: 0; padding: 32px 40px 40px; display: flex; flex-direction: column; gap: 24px; }
.answer { flex: 1.3 1 560px; min-width: 0; display: flex; flex-direction: column; position: relative; isolation: isolate; }
/* полоски одним слоем на все карточки, чтобы сходились на стыках; тёмные блоки и текст лежат выше */
.answer::before { content: ""; position: absolute; inset: 0; pointer-events: none;
                  background: repeating-linear-gradient(101deg, rgba(31,26,23,.06) 0 3px, transparent 3px 28px); }
.answer .notice, .total, .scenarios, .dark, .field > * { position: relative; z-index: 1; }
.stack { display: flex; flex-direction: column; gap: 10px; width: 100%; }
.big-title { font: 800 clamp(52px, 6vw, 68px)/.92 "Sofia Sans Extra Condensed", "Arial Narrow", sans-serif; margin: 0; }
.step { font-weight: 600; font-size: 18px; }
.step i { font-style: normal; font-weight: 500; color: var(--soft); }
.four { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.three { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; }
.two { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 4px 16px; align-items: center; }
.cap { font-size: 14px; color: #45403B; }
.q-field--outlined .q-field__control, .q-field__control:before { border-radius: 10px; }
.q-field--outlined .q-field__control:before { border: 1.5px solid var(--edge); }
.q-field__native, .q-field__input { font-size: 17px; color: var(--ink); }
.large .q-field__control { height: 56px; }
.btn { min-height: 48px; padding: 0 20px; border: 1.5px solid var(--ink); border-radius: 10px; background: #fff;
       color: var(--ink); font: inherit; font-weight: 600; cursor: pointer; }
.btn.main { background: var(--ink); color: #fff; }
.btn.light { background: var(--dark); border-color: #fff; color: #fff; }
.btn:focus-visible, .crop:focus-visible, .year:focus-visible { outline: 3px solid var(--ink); outline-offset: 3px; }
.crop { display: flex; flex-direction: column; justify-content: space-between; gap: 8px; min-height: 116px;
        padding: 12px 9px; border: 0; border-radius: 10px; color: var(--ink); text-align: left; cursor: pointer; }
.crop b { display: block; font-size: clamp(14px, 1.15vw, 16px); line-height: 1.2; font-weight: 600; }
.crop.on { box-shadow: 0 0 0 3px #fff, 0 0 0 6px var(--ink); }
.ends { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 20px; }
.closed { display: grid; grid-template-columns: 26px minmax(0, 1fr) auto; gap: 2px 14px; padding-bottom: 18px;
          border-bottom: 1px solid var(--line); font-size: 15px; }
.key { width: 26px; height: 26px; border-radius: 6px; }
.field { flex: 1 0 auto; padding: 40px 48px; display: flex; flex-direction: column; justify-content: space-between;
         gap: 28px; font-size: 17px; }
.dark { background-color: var(--dark); color: #fff;
        background-image: repeating-linear-gradient(101deg, rgba(255,255,255,.055) 0 3px, transparent 3px 28px); }
.huge { font: 900 230px/.76 "Sofia Sans Extra Condensed", "Arial Narrow", sans-serif; letter-spacing: -.01em; }
.huge small { font-size: .48em; }
.year { display: grid; grid-template-columns: 128px minmax(0, 1fr) 70px; align-items: center; gap: 14px;
        min-height: 48px; padding: 0; border: 0; background: none; text-align: left; cursor: pointer; }
.year.on { font-weight: 700; }
.bar { display: flex; height: 38px; }
.bar i { background: rgba(31,26,23,.62); border-radius: 5px; }
.year.on .bar i { background: var(--ink); }
.bar i.over { background: repeating-linear-gradient(135deg, var(--ink) 0 3px, rgba(31,26,23,.15) 3px 7px) !important; }
.bar i.ghost { background: none; border: 2px dashed rgba(255,255,255,.6); }
.right { text-align: right; }
.total { align-items: flex-end; padding: 24px 40px 26px; background: var(--dark); color: #fff; font-size: 18px; }
.total .huge { font-size: clamp(56px, 16vw, 106px); margin-top: 10px; }
.tile { padding: 22px 40px 28px; justify-content: center; gap: 12px; font-size: 16px; }
.tile .year { grid-template-columns: 120px minmax(0, 1fr) 62px 112px; gap: 12px; min-height: 30px; }
.tile .bar { height: 22px; }
.rows { position: relative; display: flex; flex-direction: column; gap: 6px; padding-top: 28px; }
.marks { position: absolute; top: 0; bottom: 0; left: 132px; right: 198px; pointer-events: none; font-size: 14px; }
.marks i { position: absolute; top: 24px; bottom: -4px; width: 2px; background: var(--ink); }
.marks span { position: absolute; top: 0; white-space: nowrap; }
.loss { color: #7A0C28; }
.foot { border: 0; border-top: 1px solid var(--line); padding: 0 40px; gap: 0 36px; font-size: 15px; }
details { min-width: 0; }
details[open] { flex: 1 1 100%; padding-bottom: 16px; }
summary { padding: 14px 0; cursor: pointer; }
@media (max-width: 640px) {
  .head, .form, .total, .field, .foot, .scenarios { padding-left: 16px; padding-right: 16px; }
  .huge { font-size: 130px; }
  .scenarios { grid-template-columns: 1fr; }
  .four { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .year { grid-template-columns: 104px minmax(0, 1fr) 62px; gap: 8px; }
  .tile .year { grid-template-columns: 104px minmax(0, 1fr) 54px 96px; gap: 8px; }
  .marks { display: none; }
  .rows { padding-top: 0; }
}
"""


# ---------- Вывод чисел ----------

def rub(value):
    """1860278 превращает в «1,86 млн ₽», а 74646 в «75 тыс. ₽»."""
    return f"{ru(value / 1e6, 2)} млн ₽" if abs(value) >= 1e6 else f"{ru(value / 1e3, 0)} тыс. ₽"


def signed(tons):
    return ("+" if round(tons, 2) > 0 else "") + mass(tons) + " т"


def as_percent(factor):
    """1,07 превращает в «+7 %», а 0,84 в «−16 %»."""
    percent = round((factor - 1) * 100)
    return f"{'+' if percent > 0 else '−' if percent < 0 else ''}{abs(percent)} %"


# ---------- Что ввёл фермер ----------

def new_field():
    """Пустое поле. soil_choice это ответ в списке: не выбран (почва неизвестна), «Ввести вручную» или тип почвы."""
    return {"name": "", "soil_choice": None, "soil": None, "zone": None, **dict.fromkeys(COMPOSITION),
            "defect": "Нет", "area": None, "crop": None, "variety": None, "care": None}


def new_state():
    return {
        "fields": [new_field()], "active": 0, "weather": USUAL, "money_on": False, "example": False,
        "from_example": False,  # начали с примера: кнопка «Ввести свои данные» остаётся и после правок
        **{key: {crop: CROPS[crop].get(key, 0) for crop in CROPS} for key in MONEY},
    }


def example_state():
    fields = [{**field, "soil_choice": field["soil"]} for field in EXAMPLE]
    return {**new_state(), "fields": fields, "active": None, "money_on": True, "example": True,
            "from_example": True}


def counted(state):
    """Поля, по которым уже можно посчитать тонны."""
    return [field for field in state["fields"] if not field_problem(field)]


def is_farm(state):
    """Показываем всё хозяйство, когда полей несколько или открыты деньги."""
    return bool(counted(state)) and (len(state["fields"]) > 1 or state["money_on"])


def steps_of(field, weather):
    return {title: value for title, _, value in calc_field(field, weather)["steps"]}


def formula(field, weather, named=True):
    result = calc_field(field, weather)
    parts = [f"{title.lower() + ' ' if named else ''}{ru(value, 4 if title in ('Почва', 'Климат') else 2)}"
             for title, _, value in result["steps"]]
    return " × ".join(parts) + f" ≈ {ru(result['yield'], 2)} т/га"


def draw_formula(field, weather):
    """Доступный для ручной проверки расчёт с дополнительными знаками."""
    result = calc_field(field, weather)
    html(formula(field, weather, named=False), "soft")
    with ui.element("details").classes("calculation soft"):
        html("Как посчитали", tag="summary")
        for title, _, value in result["steps"]:
            number = ru(value, 10).rstrip("0").rstrip(",")
            html(f"{title} {number} т/га" if title == "Норматив" else f"{title} × {number}")
        html(f"Урожайность {ru(result['yield'], 6)} т/га.")
        if result["harvest"] is not None:
            html(f"Сбор с {short(field['area'])} га ≈ {ru(result['harvest'], 4)} т.")
        html("Для показа числа округлены. Сбор и деньги рассчитаны до округления.")


def gaps(field, weather):
    """Чего фермер не указал, что мы взяли вместо этого, какой возможен разброс и что уточнить."""
    notes = [missing_text(note) for note in missing_data(field, weather)]
    return "<br>".join([*notes, *soil_warnings(field)])


def wet_year_note(field):
    """Почему на влажных почвах вроде дерново-подзолистой влажный год равен обычному."""
    if not rain_limit_reached(field_soil(field)["climate"]):
        return ""
    return ("Осадков здесь хватает и в обычный год, поэтому во влажный прибавки нет. "
            "Вред от лишней воды формула ГОСТа не учитывает.")


def crop_result(state, crop):
    """Одна культура на всех её полях: сбор, деньги и склад по годам. Пустые разовые затраты это ноль."""
    money = {key: known(state[key][crop]) for key in MONEY}
    if state["fixed_cost"][crop] is None:
        money["fixed_cost"] = 0
    return calc_crop(counted(state), crop, **money)


def wrong_money(state, crop):
    """Введённые числа, которые не годятся для расчёта, например отрицательные."""
    return [title for key, title in MONEY.items() if state[key][crop] is not None and known(state[key][crop]) is None]


# ---------- Страница ----------

def html(content, classes="", tag="div"):
    content = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "\u00a0", content)  # 1 204,9 не рвём между строками
    content = re.sub(r"(\d) (т|га|₽|%|млн|тыс\.)(?=\W|$)", "\\1\u00a0\\2", content)  # число не отрываем от единицы
    return ui.html(content, sanitize=False, tag=tag).classes(classes)


def caption(title):
    """Подпись, под которой стоит поле ввода."""
    with ui.element("div").classes("cap") as box:
        html(title)
    return box


def button(text, action, classes=""):
    html(text, f"btn {classes}", tag="button").props("type=button").on("click", action)


async def page():
    ui.add_head_html(FONTS + KEEP_SCROLL)
    ui.add_css(CSS)
    ui.colors(primary="#1F1A17")
    # Ввод хранится у вкладки: после обновления страницы или обрыва связи он остаётся на месте
    await ui.context.client.connected()
    if not ui.context.client.has_socket_connection:  # вкладку закрыли раньше, чем страница подключилась
        return
    app.storage.tab.setdefault("state", new_state())
    state = app.storage.tab["state"]

    def update():
        """Изменилось число: пересчитать всё, кроме полей ввода, чтобы не сбить курсор."""
        for part in (draw_intro, draw_soil_note, draw_crops, draw_refine, draw_grow, draw_money, draw_answer):
            part.refresh()

    def rebuild(**changes):
        """Изменился состав страницы: перерисовать и ввод, и прогноз."""
        state.update(changes)
        draw_form.refresh()
        draw_answer.refresh()

    def change(field, **changes):
        field.update(changes)
        rebuild(example=False)

    def money_changed():
        """Изменились деньги: поля ввода не трогаем, чтобы не сбить курсор."""
        draw_intro.refresh()
        draw_answer.refresh()

    def setter(target, key, action):
        def save(event):
            target[key] = event.value
            state["example"] = False  # данные уже не из примера
            action()
        return save

    # --- Слева: вопросы ---

    @ui.refreshable
    def draw_intro():
        if state["from_example"]:
            with ui.element("div"):
                button("Ввести свои данные", lambda: rebuild(**new_state()), "main")
        if is_farm(state):
            html("Поля из примера" if state["example"] else "Ваши поля", "b", tag="h1")
            return
        with ui.element("div").classes("stack"):
            html("Какой урожай даст поле?", "big-title", tag="h1")
            if not counted(state):
                html("Прогноз до посева для любого поля. Ответьте на три вопроса, остальное можно уточнить потом.") \
                    .style("font-size: 18px; color: #45403B")

    @ui.refreshable
    def draw_soil_note(field):
        """Чем почва и климат её зоны отличаются от эталона."""
        if errors := input_errors(field):
            html(" ".join(errors), "notice").props('role="alert"')
            return
        if field["soil"]:
            for note in soil_warnings(field):
                html(note, "notice")
            sample = {**field, "crop": field["crop"] or "winter_wheat"}  # культуру могли ещё не выбрать
            for note in missing_data(sample, state["weather"]):
                if note["title"].startswith("состав"):
                    html(missing_text(note), "notice")
            steps = steps_of(sample, state["weather"])
            html(f"Почва даёт {as_percent(steps['Почва'])} к нормативу ГОСТа, "
                 f"климат ({field_soil(field)['zone']}) {as_percent(steps['Климат'])}.", "soft")
            if field["soil"] == OWN_SOIL and not field["zone"]:
                text = "Выберите зону, от неё зависит климат. Пока считаем по климату Кубани"
                if field["crop"]:
                    yields = [calc_field({**field, "zone": zone}, state["weather"])["yield"] for zone in ZONES]
                    text += f". По всем зонам выйдет от {ru(min(yields), 2)} до {ru(max(yields), 2)} т/га"
                html(text + ".", "notice")
            return
        text = "Тип почвы указан в агрохимическом паспорте поля."
        if field["crop"]:
            note = missing_data(field, state["weather"])[0]
            text = (f"Взяли эталонную почву ГОСТа и климат Кубани. На других почвах выйдет от {ru(note['min'], 2)} "
                    f"до {ru(note['max'], 2)} т/га. {text}")
        html(text, "soft")

    @ui.refreshable
    def draw_crops(field):
        """Сколько даст каждая культура на этой почве."""
        valid = (field["soil_choice"] or field["crop"]) and not input_errors(field)
        yields = compare_crops(field, state["weather"]) if valid else {}
        with ui.element("div").classes("three"):
            for crop, data in CROPS.items():
                text = f"{ru(yields[crop]['yield'], 2)} т/га" if yields else ""
                html(f'{ICONS[crop]}<span><b>{data["name"]}</b><span style="font-size: 14px">{text}</span></span>',
                     "crop" + (" on" if crop == field["crop"] else ""), tag="button") \
                    .style(f"background: {data['color']}").props(f"aria-pressed={str(crop == field['crop']).lower()}") \
                    .on("click", lambda crop=crop: change_crop(field, crop))
        if yields:
            html("Для пшеницы и ячменя прогноз одинаковый: норматив ГОСТа общий для всех зерновых. Разницу даёт только сорт. "
                 "По Росстату в Краснодарском крае ячмень даёт на 6 % меньше пшеницы.", "soft")

    @ui.refreshable
    def draw_refine(field):
        """После трёх ответов: сорт, агротехника и кнопки поля."""
        several = len(state["fields"]) > 1
        ready = not field_problem(field)
        if ready:
            html("Сделать прогноз точнее", "b").style("border-top: 1px solid var(--line); padding-top: 18px")
            now = calc_field(field, state["weather"])["harvest"]
            typical = calc_field({**field, "variety": None}, state["weather"])["harvest"]
            varieties = compare_varieties(field, state["weather"])
            tons = [varieties[name] * field["area"] - typical for name in near_varieties(field)]
            effect = f"{signed(now - typical)} к типичному сорту" if field["variety"] \
                else f"изменит на {signed(min(tons))}…{signed(max(tons))}"
            draw_choice(field, "variety", "Сорт", effect,
                        {None: "Типичный сорт", **{
                            name: f"{name}, {ru(value, 2)} т/га ({variety_places(field['crop'], name)})"
                            for name, value in varieties.items()}})
            other = "Интенсивная" if field["care"] == "Обычная" else "Обычная"
            tons = calc_field({**field, "care": other}, state["weather"])["harvest"] - now
            assumed = "" if field["care"] else "взяли интенсивную, "
            draw_choice(field, "care", "Агротехника", f"{assumed}{other.lower()}: {signed(tons)}",
                        {name: name for name in CARE})
        if several or (ready and state["money_on"]):
            with ui.element("div").style("display: flex; gap: 12px"):
                if ready:
                    button("Готово", lambda: rebuild(active=None), "main")
                if several:
                    button("Убрать поле", lambda: drop(field))

    def draw_choice(field, key, title, effect, options):
        with ui.element("div").classes("two"):
            html(f'{title}<br><span class="soft num">{effect}</span>')
            ui.select(options, value=field[key], on_change=setter(field, key, rebuild),
                      with_input=key == "variety") \
                .props(f'outlined dense aria-label="{title}" ' + ("" if field[key] in options else HINT))

    def drop(field):
        state["fields"].remove(field)
        rebuild(active=None if is_farm(state) else 0)

    def change_soil(field, choice):
        """Новый тип почвы: подставляем его обычный состав. При ручном вводе состав и зона пустые."""
        soil = SOILS.get(choice, {})
        change(field, soil_choice=choice, soil=OWN_SOIL if choice == MANUAL else choice if soil else None, zone=None,
               defect=soil.get("defect", "Нет"), **{key: soil.get(key) for key in COMPOSITION})

    def change_crop(field, crop):
        """Другая культура: сорт выбираем заново. Повторное нажатие ничего не меняет."""
        if crop != field["crop"]:
            change(field, crop=crop, variety=None)

    def draw_open(field):
        with ui.element("div").classes("stack"):
            html("<i>1.</i> Какая почва?", "step")
            # clearable даёт крестик: фермер может снять выбор, если не уверен в типе
            ui.select({MANUAL: MANUAL, **{name: name for name in SOILS}}, value=field["soil_choice"],
                      on_change=lambda event: change_soil(field, event.value)) \
                .props('outlined aria-label="Какая почва?" ' + ("clearable" if field["soil_choice"] else HINT)).classes("large")
            if field["soil"] == OWN_SOIL:
                with caption("Где поле? Зона задаёт климат"):
                    ui.select(list(ZONES), value=field["zone"],
                              on_change=setter(field, "zone", rebuild)) \
                        .props('outlined dense aria-label="Зона" ' + ("" if field["zone"] else HINT))
            if field["soil"]:
                with ui.element("div").classes("four"):
                    for key, title in {"humus": "Гумус, %", "depth": "Слой, см", "clay": "Глина, %"}.items():
                        with caption(title):
                            ui.number(value=field[key], step=0.1 if key == "humus" else 1,
                                      placeholder=short(SOILS.get(field["soil"], REFERENCE_SOIL)[key]),
                                      on_change=setter(field, key, update)) \
                                .props(f'outlined dense aria-label="{COMPOSITION[key]}"')
                    with caption("Недостаток"):
                        ui.select(list(DEFECTS), value=field["defect"], on_change=setter(field, "defect", update)) \
                            .props('outlined dense aria-label="Недостаток почвы"')
            draw_soil_note(field)
        with ui.element("div").classes("stack"):
            html("<i>2.</i> Площадь, га", "step")
            ui.number(value=field["area"], min=0, step=10, placeholder="например, 100",
                      on_change=setter(field, "area", update)) \
                .props('outlined aria-label="Площадь, га"').classes("large")
        with ui.element("div").classes("stack"):
            html("<i>3.</i> Что посеете?", "step")
            draw_crops(field)
        with ui.element("div").classes("stack"):
            draw_refine(field)

    def draw_closed(number, field):
        crop = CROPS.get(field["crop"], {"name": "Новое поле", "color": "#D5D8D1"})
        with ui.element("div").classes("closed num"):
            ui.element("div").classes("key").style(f"background: {crop['color']}")
            problem = field_problem(field)
            area = f", {short(field['area'])} га" if field["area"] and not area_error(field) else ""
            html(f"{field['name']} · {crop['name']}{area}", "b")
            harvest = None if problem else calc_field(field, state["weather"])["harvest"]
            tons = f"{mass(harvest, 1)} т<br>{ru(harvest / field['area'], 2)} т/га" if harvest else ""
            html(tons, "b right")
            with ui.element("div").style("grid-column: 2"):
                care = f"{field['care'].lower()} агротехника" if field["care"] else ""
                html(", ".join(filter(None, [field["soil"] or "почва не указана", field["variety"], care])))
                if problem:
                    html(problem, "notice")
                else:
                    draw_formula(field, state["weather"])
                    if note := gaps(field, state["weather"]):
                        html(note, "notice")
            with ui.element("div").style("align-self: end"):
                button("Изменить", lambda: rebuild(active=number))

    @ui.refreshable
    def draw_grow():
        if len(counted(state)) < len(state["fields"]):
            return
        with ui.element("div").style("display: flex; flex-wrap: wrap; gap: 12px"):
            if not state["money_on"]:
                button("Деньги и склад", lambda: rebuild(money_on=True, active=None), "main")
            if len(state["fields"]) < 8:
                button("Добавить поле", add_field)

    def add_field():
        state["fields"].append(new_field())
        rebuild(active=len(state["fields"]) - 1)

    @ui.refreshable
    def draw_money():
        crops = {field["crop"] for field in counted(state)}
        if not state["money_on"] or not crops:
            return
        with ui.element("div").classes("stack"):
            html("Деньги и склад", "b")
            barley = ("<br>Цена ячменя июльская, пшеницы и подсолнечника декабрьская. Чтобы сравнить культуры, "
                      "впишите цены на одну дату.") if "winter_barley" in crops else ""
            html("Цены и затраты здесь демонстрационные, впишите свои.<br>"
                 "Затраты взяты из модели хозяйства, где пшеница даёт 3,8 т/га, ячмень 3,2 т/га, подсолнечник 2,2 т/га. "
                 "При смене сорта или агротехники они не пересчитываются, а интенсивная агротехника обычно стоит дороже."
                 + barley, "notice")
            for crop in filter(crops.__contains__, CROPS):
                html(f'<span style="color: {CROPS[crop]["color"]}">■</span> {CROPS[crop]["name"]}')
                with ui.element("div").classes("three"):
                    for key, title in MONEY.items():
                        with caption(title):
                            # без min: иначе NiceGUI молча заменит отрицательное число нулём
                            ui.number(value=state[key][crop],
                                      on_change=setter(state[key], crop, money_changed)) \
                                .props(f'outlined dense aria-label="{title}"')

    @ui.refreshable
    def draw_form():
        draw_intro()
        for number, field in enumerate(state["fields"]):
            field["name"] = f"Поле {number + 1}"
            if number == state["active"]:
                draw_open(field)
            else:
                draw_closed(number, field)
        draw_grow()
        draw_money()

    # --- Справа: прогноз ---

    def draw_row(weather, bars, cells, note=""):
        """Полоса одного года. По нажатию этот год становится выбранным."""
        on = " on" if weather == state["weather"] else ""
        html(f'<span>{weather}{note}</span><span class="bar">{bars}</span>{cells}', "year num" + on, tag="button") \
            .on("click", lambda: rebuild(weather=weather))

    def draw_empty():
        with ui.element("div").classes("field dark"):
            with ui.element("div").classes("stack").style("max-width: 540px"):
                html("Поле пока пустое", "big-title")
                html("Здесь появится ваш прогноз: сколько тонн выйдет в сухой, обычный и влажный год.")
            with ui.element("div").classes("stack"):
                for weather, share in zip(WEATHER, (70, 87, 100)):
                    bar = f'<i class="ghost" style="width: {share}%"></i>'
                    html(f'<span>{weather}</span><span class="bar">{bar}</span>', "year").style("cursor: default")
            with ui.element("div").style("display: flex; flex-wrap: wrap; align-items: center; gap: 12px 18px"):
                button("Показать на примере", lambda: rebuild(**example_state()), "light")

    def draw_single(field):
        """Одно поле: тонны крупно и три года полосами."""
        crop, weather = CROPS[field["crop"]], state["weather"]
        result = calc_field(field, weather)
        with ui.element("div").classes("field").style(f"background-color: {crop['color']}"):
            with ui.element("div").classes("stack").style("gap: 20px"):
                area = f"{short(field['area'])} га" if field["area"] else ""
                html(", ".join(filter(None, [crop["name"], area, field["soil"]])))
                if not field["area"]:
                    html(f"{ru(result['yield'], 2)}<small> т/га</small>", "huge").style("font-size: 150px")
                    html("Впишите площадь, и посчитаем тонны.")
                    html(gaps(field, weather))
                    return
                html(f"{mass(result['harvest'])}<small> т</small>", "huge")
                html(f"Столько выйдет {IN_YEAR[weather]}, это <b>{ru(result['yield'], 2)} т/га</b>.") \
                    .style("font-size: 20px")
            with ui.element("div").classes("stack"):
                tons = {name: calc_field(field, name)["harvest"] for name in WEATHER}
                for name, value in tons.items():
                    draw_row(name, f'<i style="width: {value / max(tons.values()) * 100:.1f}%"></i>',
                             f'<span class="right">{mass(value)} т</span>', f"<small>{SCENARIOS[name]}</small>")
                if note := wet_year_note(field):
                    html(note)
            with ui.element("div").classes("num"):
                note = gaps(field, weather)
                html(note or "Все данные о поле указаны.", "notice" if note else "")
                draw_formula(field, weather)

    def draw_tile(crop, years):
        """Культура хозяйства: полосы по годам, черта окупаемости и черта склада."""
        data, now = CROPS[crop], years[state["weather"]]
        capacity = known(state["capacity"][crop]) if state["money_on"] else None  # без размера склада черты нет
        show_profit = state["money_on"] and now["profit"] is not None
        even = now["break_even"] * now["area"] if show_profit and now["break_even"] is not None else None
        longest = max(capacity or 0, even or 0, *(year["tons"] for year in years.values()))
        good = sum(year["profit"] >= 0 for year in years.values()) if show_profit else 0
        with ui.element("div").classes("field tile num").style(f"background-color: {data['color']}"):
            with ui.element("div").classes("ends"):
                html(f"{data['name']}, {ru(now['tons'] / now['area'], 2)} т/га", "b")
                html(VERDICTS[good] if show_profit and even is not None else "")
            with ui.element("div").classes("rows"):
                for weather, year in years.items():
                    stored, extra = ((year[key] or 0) / longest * 100 for key in ("stored", "extra"))
                    loss = " loss" if show_profit and year["profit"] < 0 else ""
                    money = ""
                    if show_profit:
                        money = f"{'+' if year['profit'] > 0 else ''}{rub(year['profit'])}"
                    if not state["money_on"]:  # пока деньги не открыты, склад и прибыль не показываем
                        stored, extra, money = stored + extra, 0, ""
                    bars = f'<i style="width: {stored:.1f}%"></i><i class="over" style="width: {extra:.1f}%"></i>'
                    draw_row(weather, bars, f'<span class="right">{mass(year["tons"])} т</span>'
                                            f'<span class="right{loss}">{money}</span>')
                if state["money_on"]:
                    marks = [] if capacity is None else [(capacity, f"склад {short(capacity)} т")]
                    if even is not None:
                        marks.append((even, f"окупится с {mass(even)} т"))
                        marks.sort()
                    lines = ""
                    for (value, text), side in zip(marks, ("right", "left")):  # подписи смотрят в разные стороны
                        place = value / longest * 100
                        lines += (f'<i style="left: {place:.1f}%"></i><span style="{side}: calc('
                                  f'{100 - place if side == "right" else place:.1f}% + 6px)">{text}</span>')
                    html(lines, "marks")
            if state["money_on"]:
                if wrong := wrong_money(state, crop):
                    html(f"Нужны числа от нуля: {'; '.join(wrong)}.", "notice").props('role="alert"')
                if now["extra"] is None:
                    place = "Укажите размер склада, и посчитаем, поместится ли урожай."
                else:
                    place = f"Не поместится {mass(now['extra'])} т." if now["extra"] \
                        else f"На складе останется место на {mass(now['free'])} т."
                if not show_profit:
                    lacking = [name for name, key in (("цену за тонну", "revenue"), ("затраты", "costs")) if now[key] is None]
                    ready = "".join(f" {name} {rub(now[key])}." for name, key in (("Выручка", "revenue"), ("Затраты", "costs"))
                                    if now[key] is not None)
                    html(f"Укажите {' и '.join(lacking)} для расчёта прибыли.{ready} {place}")
                elif even is None:
                    note = "При нулевой цене затраты не окупятся." if now["costs"] else "Цена и затраты равны нулю."
                    html(f"Выручка 0 ₽, затраты {rub(now['costs'])}. {note} {place}")
                else:
                    html(f"Выручка {rub(now['revenue'])}, затраты {rub(now['costs'])}, окупается с "
                         f"{ru(now['break_even'], 2)} т/га или при цене от {ru(now['break_even_price'], 0)} ₽/т. {place}")
                removal = calc_removal(crop, now["tons"])
                html("С урожаем уйдёт из почвы: "
                     + ", ".join(f"{NUTRIENTS[name]} {ru(tons)} т" for name, tons in removal.items()) + ".")

    def draw_whole_farm():
        fields = counted(state)
        crops = {crop: crop_result(state, crop) for crop in CROPS if any(f["crop"] == crop for f in fields)}
        now = {crop: years[state["weather"]] for crop, years in crops.items()}
        totals = {weather: sum(years[weather]["tons"] for years in crops.values()) for weather in WEATHER}
        partial = len(fields) != len(state["fields"])
        with ui.element("div").classes("ends total num"):
            with ui.element("div"):
                scope = "Учтённые поля" if partial else "Всё хозяйство"
                html(f"{scope} {IN_YEAR[state['weather']]}")
                html(f"{mass(totals[state['weather']], 1)}<small> т</small>", "huge")
            if state["money_on"]:
                if any(year["profit"] is None for year in now.values()):
                    balance = "Для расчёта прибыли укажите цены и затраты"
                else:
                    profit = sum(year["profit"] for year in now.values())
                    balance = f"{'Прибыль' if profit >= 0 else 'Убыток'} {rub(abs(profit))}"
                if any(year["extra"] is None for year in now.values()):
                    room = "Укажите размер склада"
                else:
                    lack = sum(year["extra"] for year in now.values())
                    room = f"Не поместится {mass(lack)} т" if lack else "Урожай поместится"
                html(f"{balance}<br>{room}")
        with ui.element("div").classes("scenarios num"):
            for weather, tons in totals.items():
                change = "" if weather == USUAL else f", {as_percent(tons / totals[USUAL])}"
                html(f"{weather}: {mass(tons, 1)} т<small>{SCENARIOS[weather]}{change}</small>",
                     tag="b" if weather == state["weather"] else "span")
            low, high = min(totals.values()), max(totals.values())
            html(f"Диапазон {mass(low, 1)}–{mass(high, 1)} т, это от {as_percent(low / totals[USUAL])} "
                 f"до {as_percent(high / totals[USUAL])} к обычному году.", "range")
            for note in dict.fromkeys(filter(None, map(wet_year_note, fields))):
                html(note, "range")
            if unsure := [field["name"] for field in fields if missing_data(field, state["weather"])]:
                html(f"Диапазон учитывает только погоду. Не все данные указаны: {', '.join(unsure)}. "
                     "Как это влияет на урожай, написано под полем.", "range")
        for crop, years in crops.items():
            draw_tile(crop, years)

    @ui.refreshable
    def draw_answer():
        fields = counted(state)
        skipped = [f"{f['name']}. {reason}" for f in state["fields"] if (reason := field_problem(f))]
        if skipped and len(state["fields"]) > 1:
            scope = "Сбор, деньги и склад" if state["money_on"] else "Сбор"
            html(f"Учтено полей {len(fields)} из {len(state['fields'])}. {scope} только по учтённым полям.<br>"
                 + "<br>".join(skipped), "notice").props('role="status"')
        if is_farm(state):
            draw_whole_farm()
            return
        field = state["fields"][0]
        if len(state["fields"]) > 1 or input_errors(field):
            with ui.element("div").classes("field dark"):
                html("Проверьте данные полей", "b")
                if len(state["fields"]) == 1:
                    html(field_problem(field))
        elif field["crop"]:
            draw_single(field)
        else:
            draw_empty()

    with ui.element("header").classes("head"):
        html("Калькулятор урожая", "b", tag="span")
    with ui.element("main").classes("split"):
        with ui.element("section").classes("form"):
            draw_form()
        with ui.element("section").classes("answer"):
            draw_answer()
    with ui.element("footer").classes("foot"):
        for title, draw in {"Как посчитано": draw_method, "Проверки": draw_checks, "Почвы": draw_soils,
                            "Культуры и источники": draw_sources}.items():
            with ui.element("details"):
                html(title, tag="summary")
                draw()


# ---------- Подвал: не зависит от ввода ----------

def draw_method():
    html("Урожайность = 3,32 т/га × агротехника × климат × почва × культура × сорт. Сбор = урожайность × площадь.<br>"
         "3,32 т/га это норматив ГОСТ Р 70229-2022 для зерновых на эталонной почве, чернозёме Краснодарского края. "
         "Взяли его, потому что коэффициенты почвы, климата и агротехники в том же ГОСТе заданы именно к этому числу. "
         "Норматив общий для зерновых, поэтому пшеница и ячмень с типичным сортом дают одинаковый прогноз. "
         "Подсолнечник 0,5 от зерновых, это допущение.<br>"
         "Климат берём по зоне, где лежит почва. Три сценария: неблагоприятный это сухой год, осадков на 20 % меньше "
         "обычного; базовый это обычный год; благоприятный это влажный год, осадков на 20 % больше. Температуру не "
         "меняем. Урожаев прошлых лет в расчёте нет.<br>"
         "Фосфор и калий, которые уйдут с урожаем, указаны в пересчёте на P₂O₅ и K₂O, как в удобрениях.")
    parts = [f"{title.split(',')[0].lower()} {ru(factor, 3)}" for title, _, factor in soil_parts(EXAMPLE[0])[:3]]
    html(f"Пример, 100 га пшеницы: {formula(EXAMPLE[0], USUAL)}. Почва: {' × '.join(parts)}.")


def draw_checks():
    for number, check in enumerate(run_checks(), start=1):
        html(f"<b>{number}. {check['title']}: {'пройдена' if check['passed'] else 'не пройдена'}</b><br>"
             f"Ввод: {check['input']}.<br>Ожидали: {check['expected'].rstrip('.')}.<br>"
             f"Получили: {check['actual'].rstrip('.')}.").style("margin-bottom: 12px")
    html("Удвоенный сбор 1 080,1 т, а не 1 080,2: точный сбор поля 540,0588 т, округляем только при показе.", "soft")


def draw_table(names, rows):
    """Таблица справочника. В последнем столбце список ссылок."""
    cells = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row[:-1]) + "<td>" + " ".join(
        f'<a href="{link}" target="_blank" style="text-decoration: underline">открыть</a>' for link in row[-1])
        + "</td></tr>" for row in rows)
    html(f'<table class="q-table"><thead><tr>{"".join(f"<th>{name}</th>" for name in names)}</tr></thead>'
         f"<tbody>{cells}</tbody></table>").style("overflow-x: auto; text-align: left")


def draw_soils():
    rows = []
    for name, soil in SOILS.items():
        steps, zone = steps_of({"name": "", "soil": name, "crop": "winter_wheat"}, USUAL), soil["climate"]
        rows.append([name, short(soil["humus"]), soil["depth"], soil["clay"], soil["defect"], ru(steps["Почва"], 2),
                     soil["zone"], *zone.values(), ru(steps["Климат"], 2), soil["status"],
                     [*soil["sources"], *map(STATION.format, STATIONS[soil["zone"]])]])
    draw_table(["Почва", "Гумус, %", "Слой, см", "Глина, %", "Недостаток", "Почва, ×", "Зона", "Тепло, °C",
                "Осадки, мм", "Испаряемость, мм", "Континентальность", "Климат, ×", "Статус", "Источники"], rows)


def draw_sources():
    parameters = {"factor": ("Урожайность к зерновым", "множитель", 1),
                  "removal": ("Вынос питания", "кг/т", 1),
                  "price": ("Цена", "₽/т", 0), "cost": ("Затраты", "₽/га", 0)}
    rows = [["Опыт по сортам", CROPS[test["crop"]]["name"], "; ".join(
        f"{name}: {ru(value, 2)}" for name, value in test["yields"].items()), "т/га",
        f"{test['place']}, {test['about']}", [test["link"]]] for test in TRIALS]
    for key, (title, unit, digits) in parameters.items():
        for crop, data in CROPS.items():
            status, link = SOURCES[key].get(crop) or SOURCES[key].get("all") or ("", "")
            values = data[key] if isinstance(data[key], dict) else {"": data[key]}
            rows += [[f"{title} {name}", data["name"], ru(value, digits), unit, status, [link] if link else []]
                     for name, value in values.items()]
    draw_table(["Параметр", "Культура", "Значение", "Единица", "Статус", "Источник"], rows)


def launch_options():
    parser = argparse.ArgumentParser(description="Калькулятор урожая")
    parser.add_argument("--port", type=int, help="порт страницы, иначе первый свободный от 8080 до 8099")
    parser.add_argument("--no-browser", action="store_true", help="не открывать браузер")
    return parser.parse_known_args()[0]


if __name__ in {"__main__", "__mp_main__"}:
    launch = launch_options()
    ui.run(
        page, host="localhost", port=launch.port or native.find_open_port(8080, 8099, host="localhost"),
        title="Калькулятор урожая", favicon="🌾", language="ru", reload=False, show=not launch.no_browser,
    )
