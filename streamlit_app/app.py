"""Интерфейс калькулятора урожая, версия на Streamlit.

Запуск из корня проекта: streamlit run streamlit_app/app.py
Формулы лежат в calc.py, здесь только ввод и вывод.
"""

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

# calc.py и checks.py лежат на уровень выше, в корне проекта
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from calc import (
    BASE, COEFFICIENTS, CROPS, FACTORS, FINANCE, SCENARIOS, SEASONS,
    calc_farm, calc_money, calc_storage, harvest_by_crop, missing_data,
    read_csv, ru,
)
from checks import EXAMPLE, run_checks

UNKNOWN = "Не знаю"
CROP_COLORS = {"winter_wheat": "#257de0", "sunflower": "#f47230"}
COST_LEVELS = {
    "Низкие: бизнес-план для Черноземья и юга": "cost_per_ha",
    "Высокие: по оценке министра сельского хозяйства края": "cost_per_ha_high",
}

st.set_page_config(page_title="Калькулятор урожая", page_icon="🌾", layout="wide")


def factor_text(value):
    """Поправка без лишних нулей: 1,00; 1,125; 0,9683."""
    text = ru(value, 4).rstrip("0")
    decimals = len(text.split(",")[1])
    return text + "0" * max(2 - decimals, 0)


def percent_text(value):
    """Поправка в процентах: 1,07 это «+7,0 %»."""
    percent = round((value - 1) * 100, 1)
    return "0 %" if percent == 0 else f"{'+' if percent > 0 else ''}{ru(percent)} %"


# ---------- Ввод участков ----------

def field_form(number):
    """Поля ввода одного участка. Возвращает словарь для calc_field."""
    default = EXAMPLE[number % len(EXAMPLE)]
    name = f"Поле {number + 1}"

    with st.expander(name, expanded=True):
        crop = st.selectbox(
            "Культура", list(CROPS), index=list(CROPS).index(default["crop"]),
            format_func=CROPS.get, key=f"crop_{number}",
        )
        # Начальное значение задаём через session_state: тогда поле площади можно очистить.
        st.session_state.setdefault(f"area_{number}", float(default["area"]))
        area = st.number_input(
            "Площадь уборки, га", min_value=0.0, value=None, step=10.0, key=f"area_{number}",
            format="%.1f",
            help="Если очистить поле, покажем только урожайность.",
        )
        field = {"name": name, "crop": crop, "area": area}

        for factor, title in FACTORS.items():
            options = [UNKNOWN, *COEFFICIENTS[crop][factor]]
            start = options.index(default[factor]) if crop == default["crop"] else 0
            choice = st.selectbox(title, options, index=start, key=f"{factor}_{number}_{crop}")
            field[factor] = None if choice == UNKNOWN else choice
    return field


with st.sidebar:
    st.header("Условия")
    scenario = st.radio(
        "Сезон", SEASONS, index=SEASONS.index("Базовый"), key="season",
        help="Один на все участки. Откуда взялись поправки, написано на вкладке «Сценарии».",
    )
    count = st.number_input("Число участков", min_value=1, max_value=10, value=2, key="count")
    fields = [field_form(number) for number in range(count)]

farm = calc_farm(fields, scenario)
farms = {name: calc_farm(fields, name) for name in SEASONS}
ready = [result for result in farm["fields"] if result["harvest"] is not None]


# ---------- Шапка с главным результатом ----------

st.title("Калькулятор прогноза урожайности")
st.caption("Краснодарский край, озимая пшеница и подсолнечник. Прогноз до посева по открытым данным.")

columns = st.columns(3)
difference = farm["total"] - farms["Базовый"]["total"]
columns[0].metric(
    f"Общий сбор, сезон: {scenario.lower()}", f"{ru(farm['total'])} т",
    delta=f"{ru(difference)} т к базовому".replace("−", "-") if scenario != "Базовый" else None,
)
for column, (crop, harvest) in zip(columns[1:], harvest_by_crop(farm).items()):
    column.metric(CROPS[crop], f"{ru(harvest)} т")

for result in farm["fields"]:
    if result["harvest"] is None:
        st.warning(
            f"**{result['name']}: не указана площадь.** Сбор посчитать нельзя, участок не вошёл "
            "в общий итог. Уточните площадь уборки в гектарах."
        )

tab_forecast, tab_scenarios, tab_money, tab_storage, tab_checks, tab_sources = st.tabs(
    ["Прогноз", "Сценарии", "Деньги", "Хранение", "Проверки", "Источники"]
)


# ---------- Прогноз ----------

with tab_forecast:
    st.dataframe(
        pd.DataFrame([
            {
                "Участок": r["name"],
                "Культура": CROPS[r["crop"]],
                "Площадь, га": ru(r["area"], 0) if r["area"] else "не указана",
                "Урожайность, т/га": ru(r["yield"], 2),
                "Сбор, т": ru(r["harvest"]) if r["harvest"] is not None else "нет данных",
            }
            for r in farm["fields"]
        ]),
        hide_index=True, width="stretch",
    )

    st.subheader("Как получилось")
    st.caption("Считаем без округления, округляем только то, что показываем.")
    for field, result in zip(fields, farm["fields"]):
        with st.container(border=True):
            st.markdown(f"**{result['name']}. {CROPS[result['crop']]}**")
            formula = " × ".join(factor_text(value) for _, _, value in result["steps"])
            st.markdown(f"Урожайность = {formula} = **{ru(result['yield'], 2)} т/га**")
            if result["harvest"] is not None:
                st.markdown(
                    f"Сбор = {ru(result['yield'], 2)} × {ru(result['area'], 0)} га "
                    f"= **{ru(result['harvest'])} т**"
                )
            st.dataframe(
                pd.DataFrame([
                    {
                        "Множитель": title,
                        "Выбрано": choice,
                        "Значение": f"{ru(value, 2)} т/га" if title == "База" else factor_text(value),
                        "Меняет урожайность": "" if title == "База" else percent_text(value),
                    }
                    for title, choice, value in result["steps"]
                ]),
                hide_index=True, width="stretch",
            )
            for note in missing_data(field, scenario):
                st.warning(
                    f"**Не указано: {note['title'].lower()}.** Приняли 1,00, то есть «типично для края». "
                    f"По вариантам справочника урожайность была бы от {ru(note['min'], 2)} "
                    f"до {ru(note['max'], 2)} т/га. {note['hint']}"
                )
            if result["crop"] == "sunflower":
                st.caption(
                    "Подсказка: закон края № 725-КЗ разрешает возвращать подсолнечник на то же поле "
                    "не раньше чем через восемь лет."
                )


# ---------- Сценарии ----------

with tab_scenarios:
    low, high = farms[SCENARIOS[0]]["total"], farms[SCENARIOS[-1]]["total"]
    st.markdown(f"Обычно ждём **от {ru(low)} до {ru(high)} т**, а в засуху, как в 2020 году, "
                f"**{ru(farms['Засуха']['total'])} т**. "
                "Участки, культуры и технология одинаковы, меняется только сезон.")

    rows = []
    for name in SEASONS:
        row = {"Сезон": name}
        for r in farms[name]["fields"]:
            row[f"{r['name']}, т/га"] = ru(r["yield"], 2)
            row[f"{r['name']}, т"] = ru(r["harvest"]) if r["harvest"] is not None else "нет данных"
        row["Всего, т"] = ru(farms[name]["total"])
        row["Разница с базой, т"] = ru(farms[name]["total"] - farms["Базовый"]["total"])
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    if ready:
        chart_data = pd.DataFrame([
            {"Сезон": name, "Культура": CROPS[crop], "Сбор, т": round(harvest, 1)}
            for name in SEASONS for crop, harvest in harvest_by_crop(farms[name]).items()
        ])
        totals = pd.DataFrame([
            {"Сезон": name, "Всего": farms[name]["total"], "Подпись": f"{ru(farms[name]['total'])} т"}
            for name in SEASONS
        ])
        y_axis = alt.Y("Сезон:N", sort=SEASONS, title=None, axis=alt.Axis(labelLimit=200))
        bars = alt.Chart(chart_data).mark_bar(size=24, stroke="white", strokeWidth=2).encode(
            y=y_axis,
            x=alt.X("Сбор, т:Q", title="Сбор, т",
                    scale=alt.Scale(domain=[0, max(totals["Всего"]) * 1.1], nice=False)),
            color=alt.Color(
                "Культура:N", title=None, legend=alt.Legend(orient="top"),
                scale=alt.Scale(domain=list(CROPS.values()), range=list(CROP_COLORS.values())),
            ),
            tooltip=["Сезон", "Культура", "Сбор, т"],
        )
        labels = alt.Chart(totals).mark_text(align="left", dx=6, color="#191919").encode(
            y=y_axis, x="Всего:Q", text="Подпись:N",
        )
        st.altair_chart((bars + labels).properties(height=280), width="stretch")

    st.subheader("Почему такие поправки")
    st.dataframe(
        pd.DataFrame([
            {"Сезон": name, **{CROPS[c]: factor_text(COEFFICIENTS[c]["weather"][name]) for c in CROPS}}
            for name in SEASONS
        ]),
        hide_index=True, width="stretch",
    )
    st.markdown(
        "Взяли урожайность фермеров края за 2015–2024 годы (Росстат) и сравнили с медианой, то есть "
        "с обычным годом.\n"
        "- **Неблагоприятный:** нижний квартиль. Хуже была примерно четверть лет.\n"
        "- **Благоприятный:** верхний квартиль. Лучше была примерно четверть лет.\n"
        "- **Засуха:** худший год из десяти, 2020-й. Тогда посевы пострадали от "
        "[весенних заморозков и засухи](https://www.interfax.ru/russia/734558)."
    )
    st.warning(
        "Бывает и хуже: в 2025 году подсолнечник в среднем по всем хозяйствам края дал 14,3 ц/га, "
        "а в 2020-м 20,4 ц/га. Данные за 2025 год предварительные, в расчёт они не входят. Урожайность по годам зависит и от погоды, "
        "и от технологии, разделить их по этим данным нельзя."
    )


# ---------- Деньги ----------

with tab_money:
    st.info("Цены и затраты учебные. Они не влияют на прогноз урожая. Подставьте свои значения.")
    level = st.radio("Уровень затрат для подсказки", list(COST_LEVELS), key="cost_level")

    prices, costs = {}, {}
    used_crops = [crop for crop in CROPS if any(r["crop"] == crop for r in ready)]
    for crop in used_crops:
        left, right = st.columns(2)
        price_min, price_max = FINANCE[crop]["price"]
        prices[crop] = left.number_input(
            f"{CROPS[crop]}: цена, ₽/т без НДС", min_value=0.0, step=100.0, format="%.0f",
            value=(price_min + price_max) / 2, key=f"price_{crop}",
            help=f"Цены в крае на 21.12.2026: от {ru(price_min, 0)} до {ru(price_max, 0)} ₽/т.",
        )
        costs[crop] = right.number_input(
            f"{CROPS[crop]}: затраты, ₽/га", min_value=0.0, step=1000.0, format="%.0f",
            value=FINANCE[crop][COST_LEVELS[level]][0], key=f"cost_{crop}_{level}",
        )

    def money_for(farm_result):
        return [
            (r, calc_money(r, prices[r["crop"]], costs[r["crop"]]))
            for r in farm_result["fields"] if r["harvest"] is not None
        ]

    if ready:
        money = money_for(farm)
        total = {key: sum(m[key] for _, m in money) for key in ("costs", "revenue", "profit")}

        columns = st.columns(3)
        columns[0].metric("Затраты", f"{ru(total['costs'] / 1e6, 2)} млн ₽")
        columns[1].metric("Выручка", f"{ru(total['revenue'] / 1e6, 2)} млн ₽")
        columns[2].metric("Прибыль" if total["profit"] >= 0 else "Убыток",
                          f"{ru(total['profit'] / 1e6, 2)} млн ₽")

        rows = [
            {
                "Участок": f"{r['name']}, {CROPS[r['crop']].lower()}",
                "Затраты, ₽": ru(m["costs"], 0),
                "Выручка, ₽": ru(m["revenue"], 0),
                "Прибыль, ₽": ru(m["profit"], 0),
                "Рентабельность, %": ru(m["margin"]) if m["margin"] is not None else "нет данных",
                "Прогноз, т/га": ru(r["yield"], 2),
                "Безубыточность, т/га": ru(m["break_even"], 2) if m["break_even"] is not None else "нет данных",
            }
            for r, m in money
        ]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

        losing = [r["name"] for r, m in money if m["profit"] < 0]
        if losing:
            st.warning(f"Убыток при таких ценах и затратах: {', '.join(losing)}.")

        st.subheader("Прибыль по сезонам")
        rows = []
        for name in SEASONS:
            by_field = money_for(farms[name])
            row = {"Сезон": name}
            row.update({f"{r['name']}, ₽": ru(m["profit"], 0) for r, m in by_field})
            row["Хозяйство, ₽"] = ru(sum(m["profit"] for _, m in by_field), 0)
            rows.append(row)
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption(
            "Считаем, что весь урожай продан по одной цене. Затраты на гектар не меняются от выбора "
            "удобрений и сезона. Если доза другая, введите свои затраты."
        )


# ---------- Хранение ----------

with tab_storage:
    st.markdown("Культуры хранят раздельно, поэтому место считаем отдельно для каждой.")
    default_capacity = {"winter_wheat": 600.0, "sunflower": 120.0}
    capacity = {}
    for crop, column in zip(used_crops, st.columns(max(len(used_crops), 1))):
        capacity[crop] = column.number_input(
            f"{CROPS[crop]}: своё хранилище, т", min_value=0.0, step=50.0, format="%.0f",
            value=default_capacity[crop], key=f"capacity_{crop}",
            help="Учебное значение, введите своё.",
        )
    months = st.slider("Сколько месяцев хранить на элеваторе", 1, 12, 3)
    fee_min, fee_max = FINANCE["any"]["storage"]

    rows = []
    for name in SEASONS:
        for crop, harvest in harvest_by_crop(farms[name]).items():
            storage = calc_storage(harvest, capacity[crop])
            extra = storage["extra"]
            rows.append({
                "Сезон": name,
                "Культура": CROPS[crop],
                "Сбор, т": ru(harvest),
                "Поместится, т": ru(storage["stored"]),
                "Разместить отдельно, т": ru(extra),
                "Останется места, т": ru(storage["free"]),
                "Элеватор, ₽": f"{ru(extra * fee_min * months, 0)} – {ru(extra * fee_max * months, 0)}"
                if extra else "0",
            })
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        for crop, harvest in harvest_by_crop(farm).items():
            extra = calc_storage(harvest, capacity[crop])["extra"]
            if extra:
                st.warning(f"{CROPS[crop]}, сезон {scenario.lower()}: не хватает места на {ru(extra)} т.")
            else:
                st.success(f"{CROPS[crop]}, сезон {scenario.lower()}: места хватает.")
        st.caption(f"Элеватор: {ru(fee_min, 0)}–{ru(fee_max, 0)} ₽/т в месяц, обзорная оценка, "
                   "не прайс элеватора края. В прибыль на вкладке «Деньги» хранение не входит.")


# ---------- Проверки ----------

with tab_checks:
    st.markdown("Три обязательные проверки из условия кейса. Приложение каждый раз считает их заново "
                "на контрольном примере, поля слева на них не влияют.")
    for number, check in enumerate(run_checks(), start=1):
        with st.container(border=True):
            st.markdown(f"**{number}. {check['title']}**")
            st.markdown(f"Входные данные: {check['input']}")
            st.markdown(f"Ожидаемый результат: {check['expected']}")
            st.markdown(f"Фактический результат: {check['actual']}")
            if check["passed"]:
                st.success("Проверка пройдена")
            else:
                st.error("Проверка не пройдена")


# ---------- Источники ----------

FACTOR_INFO = {
    # параметр: (название, статус)
    "zone": ("Зона: почва и климат", "Расчёт по нормам закона, точка отсчёта 1,00 (допущение)"),
    "variety": ("Сорт", "Расчёт по полевому опыту"),
    "fertilizer": ("Удобрения", "Расчёт по полевому опыту, точка отсчёта 1,00 (допущение)"),
    "weather": ("Сезон", "Расчёт по Росстату, выбор лет и квартилей (допущение)"),
}
FINANCE_INFO = {
    "price": "Цена",
    "production_cost": "Себестоимость",
    "cost_per_ha": "Затраты на гектар, низкие",
    "cost_per_ha_high": "Затраты на гектар, высокие",
    "storage": "Хранение на элеваторе",
    "bulk_density": "Насыпная плотность (в расчёте не используется)",
}
UNITS = {"rub/t": "₽/т", "rub/ha": "₽/га", "rub/t/month": "₽/т в месяц", "t/m3": "т/м³"}

with tab_sources:
    st.markdown(
        "**Входят в расчёт напрямую:** площадь, база, зона, сорт, удобрения. "
        "**Определяет сценарий:** сезон. **Не влияют на урожай:** цены, затраты и хранение."
    )
    rows = [{
        "Параметр": "Площадь уборки", "Культура": "любая", "Вариант": "", "Значение": "ввод",
        "Единица": "га", "Статус": "Данные фермера", "Примечание": "Меняет сбор, не урожайность",
        "Источник": "",
    }]
    for crop, value in BASE.items():
        rows.append({
            "Параметр": "База", "Культура": CROPS[crop], "Вариант": "", "Значение": ru(value, 2),
            "Единица": "т/га", "Статус": "Расчёт по Росстату",
            "Примечание": "Среднее по КФХ и ИП края за 2020–2024 годы",
            "Источник": "https://www.fedstat.ru/indicator/31533",
        })
    for row in read_csv("coefficients.csv"):
        title, status = FACTOR_INFO[row["factor"]]
        rows.append({
            "Параметр": title, "Культура": CROPS[row["crop"]], "Вариант": row["option"],
            "Значение": factor_text(float(row["coefficient"])) if row["coefficient"] else "не используется",
            "Единица": "множитель", "Статус": status, "Примечание": row["note"], "Источник": row["source"],
        })
    for row in read_csv("prices_costs.csv"):
        low, high = float(row["min"]), float(row["max"])
        digits = 2 if low < 1 else 0
        rows.append({
            "Параметр": FINANCE_INFO[row["parameter"]], "Культура": CROPS.get(row["crop"], "любая"),
            "Вариант": "",
            "Значение": ru(low, digits) if low == high else f"{ru(low, digits)} – {ru(high, digits)}",
            "Единица": UNITS[row["unit"]], "Статус": "Учебное значение", "Примечание": row["note"],
            "Источник": row["source"],
        })
    st.dataframe(
        pd.DataFrame(rows), hide_index=True, width="stretch", height=600,
        column_order=["Параметр", "Культура", "Вариант", "Значение", "Единица", "Источник", "Статус", "Примечание"],
        column_config={"Источник": st.column_config.LinkColumn(display_text="открыть")},
    )
    st.subheader("Что ограничивает точность")
    st.markdown(
        "- Поправки взяты из разных опытов. Мы их перемножаем, то есть считаем, что они не зависят друг от друга.\n"
        "- Нормы по зонам старые, они действовали до 1 марта 2025 года. "
        "Из них берём только соотношение между зонами.\n"
        "- Опыт с сортами пшеницы длился один сезон, опыты с подсолнечником проведены в 1999–2001 годах.\n"
        "- Урожай подсолнечника взят до доработки. После очистки и сушки вес меньше, в среднем на 2 %.\n"
        "- Анализ почвы конкретного поля калькулятор не учитывает, вместо него берёт зону."
    )
