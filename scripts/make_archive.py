"""Собирает архив для сдачи: ../harvest_calculator_gost.zip

Файлы прошлой модели (data/, часть docs/ и scripts/) в архив не входят.
Запуск: python scripts/make_archive.py
"""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "README.md", "requirements.txt",
    "nicegui_app/app.py", "nicegui_app/icons.py", "calc.py", "soils.py", "crops.py", "trials.py", "checks.py", "test_calc.py",
    "comparison/README.md", "comparison/compare.py", "comparison/rosstat.csv",
    "docs/parameters.md", "docs/checks.md", "docs/finance.md",
]

if __name__ == "__main__":
    target = ROOT.parent / "harvest_calculator_gost.zip"
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT / name, f"harvest_calculator/{name}")
    print(f"Готово: {target}, файлов: {len(FILES)}, {target.stat().st_size / 1024:.0f} КБ")
