"""Оценка урожая зерна или семян по QUEFTS, все массы в кг/га сухого вещества."""

import argparse

from scripts.quefts import elements, run, soil_supply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crop", choices=("wheat", "sunflower", "maize"), required=True)
    soil = parser.add_mutually_exclusive_group(required=True)
    soil.add_argument("--supply", type=float, nargs=3, metavar=("N", "P", "K"),
                      help="Поступление из почвы за 120 дней, кг/га элементарных веществ")
    soil.add_argument("--lab", type=float, nargs=4, metavar=("pH", "SOC", "Kex", "Polsen"),
                      help="pH воды, органический C в г/кг, обменный K в ммоль/кг, P по Олсену в мг/кг")
    parser.add_argument("--total-p", type=float, help="Общий P в мг/кг для --lab")
    parser.add_argument("--temperature", type=float, help="Средняя температура сезона, °C, для nutSupply2")
    parser.add_argument("--dose", required=True, type=float, nargs=3, metavar=("N", "P2O5", "K2O"),
                        help="Внесено действующего вещества, кг/га")
    parser.add_argument("--biomass", required=True, type=float, nargs=3, metavar=("LEAF", "STEM", "GRAIN"),
                        help="Достижимая масса листьев, стеблей, зерна или семян")
    parser.add_argument("--days", type=int, default=120, help="Длина сезона, по умолчанию 120 дней")
    parser.add_argument("--recovery", type=float, nargs=3, default=(.5, .1, .5),
                        help="Усвоение из удобрений, доли N P K, по умолчанию 0.5 0.1 0.5")
    args = parser.parse_args()
    if args.biomass[2] <= 200:
        parser.error("В режиме расчёта зерна или семян нужна достижимая масса более 200 кг/га")
    if not args.lab and (args.temperature is not None or args.total_p is not None):
        parser.error("Температура и общий P применяются только с --lab")
    try:
        supply = args.supply
        if args.lab:
            ph, carbon, k, p = args.lab
            supply = soil_supply(ph_water=ph, carbon_g_kg=carbon, k_mmol_kg=k, olsen_p_mg_kg=p,
                                 total_p_mg_kg=args.total_p, temperature_c=args.temperature)
        result = run(args.crop, soil=supply, fertilizer=elements(*args.dose), attainable=args.biomass,
                     days=args.days, recovery=args.recovery)
    except ValueError as exc:
        parser.error(str(exc))
    print("Эксперимент QUEFTS. Результат зависит от оценки поступления из почвы.")
    print("Доступно N, P, K, кг/га:", *[round(x, 2) for x in result.supply])
    print("Поглощено N, P, K, кг/га:", *[round(x, 2) for x in result.uptake])
    print(f"Урожайность по сухому веществу {result.grain_kg_ha/1000:.3f} т/га")
    print(f"Потери от недостатка питания относительно заданного уровня "
          f"{1 - result.grain_kg_ha/args.biomass[2]:.1%}")


if __name__ == "__main__":
    main()
