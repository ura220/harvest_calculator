"""Сверка с оригинальным QueftsModel::run() из Rquefts 1.2-8."""

import argparse
import csv
import random
import subprocess
from pathlib import Path
from itertools import product
from math import isfinite

from scripts.quefts import CROPS, run


FIXTURE = Path(__file__).with_name("reference.csv")
INPUTS = "crop leaf stem store days Ns Ps Ks Nf Pf Kf Nr Pr Kr".split()
OUTPUTS = "Nsupply Psupply Ksupply Nuptake Puptake Kuptake Ngap Pgap Kgap leaf_lim stem_lim store_lim".split()


def examples():
    for crop in ("wheat", "sunflower", "maize"):
        yield (crop, 2500, 2500, 5000, 120, 60, 10, 60, 60, 10, 60, .5, .1, .5)
        yield (crop, 1200, 1800, 3000, 95, 22, 7, 40, 0, 0, 0, .65, .175, .55)
        yield (crop, 1100, 2400, 4000, 187, 70, 8, 24, 45, 13, 30, .65, .175, .55)
        yield (crop, 1000, 1000, 2000, 120, 0, 20, 45, 0, 0, 0, .5, .1, .5)
        yield (crop, 1200, 1800, 3000, 275, 300, 150, 500, 60, 10, 60, .5, .1, .5)
    yield ("soyabean", 1300, 2000, 3400, 120, 17, 7, 28, 8, 10, 15, .55, .1, .5)
    yield ("sugarcane", 3000, 8000, 0, 365, 25, 4, 30, 45, 8, 25, .6, .2, .5)
    yield ("tobacco", 2500, 0, 0, 55, 60, 7, 20, 10, 5, 0, .5, .1, .5)


def generated():
    rng = random.Random(2026)
    for crop in CROPS:
        for _ in range(100):
            yield (crop, rng.randrange(200, 4000), rng.randrange(300, 6000), rng.randrange(500, 11000),
                   rng.choice((35, 40, 70, 80, 95, 120, 150, 240, 315, 359, 361, 420)),
                   rng.uniform(0, 160), rng.uniform(0, 35), rng.uniform(0, 210),
                   rng.uniform(0, 140), rng.uniform(0, 60), rng.uniform(0, 90),
                   rng.uniform(.25, .8), rng.uniform(.05, .3), rng.uniform(.2, .8))
    for crop, n, p, k in product(("wheat", "sunflower"), (0, 1, 2, 20, 80, 200),
                                 (0, .1, 1, 5, 10, 100), (0, .5, 2, 10, 120)):
        yield (crop, 2500, 2500, 5000, 120, n, p, k, 0, 0, 0, .5, .1, .5)


def python_result(inputs):
    crop, *x = inputs
    result = run(crop, attainable=x[:3], days=x[3], soil=x[4:7], fertilizer=x[7:10], recovery=x[10:])
    return (*result.supply, *result.uptake, *result.fertilizer_gap, *result.biomass)


def native(executable, cases):
    lines = [" ".join(map(str, (*CROPS[crop].values(), *values))) for crop, *values in cases]
    output = subprocess.run([str(executable.resolve())], input="\n".join(lines)+"\n",
                            text=True, capture_output=True, check=True).stdout
    result = [tuple(map(float, line.split())) for line in output.splitlines()]
    if len(result) != len(cases) or any(len(row) != len(OUTPUTS) for row in result):
        raise ValueError("Неполный вывод эталонной программы")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--save", action="store_true", help="Обновить эталонные примеры")
    args = parser.parse_args()
    fixtures = list(examples())
    cases = fixtures + list(generated())
    outputs = native(args.executable, cases)
    worst = max((abs(a - b) if isfinite(a-b) else float("inf"), i, key)
                for i, (inputs, expected) in enumerate(zip(cases, outputs))
                for key, a, b in zip(OUTPUTS, python_result(inputs), expected))
    print(f"{len(cases)} наборов × {len(OUTPUTS)} показателей, максимальное отклонение {worst}")
    if not worst[0] <= 1e-8:
        raise ValueError(f"Расхождение на наборе {cases[worst[1]]}")
    edge = list(fixtures[0])
    edge[4] = 360
    print("360 дней, N с удобрениями, C++ и Python:", native(args.executable, [edge])[0][0],
          python_result(edge)[0])
    if args.save:
        with FIXTURE.open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(INPUTS + OUTPUTS)
            for case, expected in zip(fixtures, outputs):
                writer.writerow((*case, *expected))


if __name__ == "__main__":
    main()
