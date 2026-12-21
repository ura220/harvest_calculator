"""Собирает архив для сдачи: ../harvest_calculator.zip

Ранний вариант с кукурузой (docs/model.md, docs/water.md, data/soil_yields.csv)
и рабочий план команды в архив не входят.
Запуск: python scripts/make_archive.py
"""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "README.md", "requirements.txt", ".streamlit/config.toml",
    "streamlit_app/app.py", "calc.py", "checks.py", "test_calc.py",
    "scripts/check_scenarios.py",
    "data/coefficients.csv", "data/krasnodar_yields.csv",
    "data/krasnodar_weather_monthly.csv", "data/prices_costs.csv", "data/districts.csv",
    "docs/parameters.md", "docs/checks.md", "docs/finance.md",
]

if __name__ == "__main__":
    target = ROOT.parent / "harvest_calculator.zip"
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT / name, f"harvest_calculator/{name}")
    print(f"Готово: {target}, файлов: {len(FILES)}, {target.stat().st_size / 1024:.0f} КБ")
