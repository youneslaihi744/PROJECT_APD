"""
run_all.py — Ejecuta todo el análisis en orden:  python run_all.py

00_extract -> 01_clean -> 02_base_metrics -> módulos (M1-M5, M7, M9, M10, M12) -> 99_export
Cada paso se ejecuta en un proceso aparte; si uno falla, se detiene.
"""
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent

PASOS = [
    "00_extract.py",
    "01_clean.py",
    "02_base_metrics.py",
    *[f"modules/{p.name}" for p in sorted((BASE / "modules").glob("m[0-9][0-9]_*.py"))],
    "99_export.py"
]


def main():
    referencias = BASE / "data" / "results" / "_referencias.json"
    if referencias.exists():
        referencias.unlink()          # se regeneran en cada ejecución
    t0 = time.time()
    for paso in PASOS:
        t = time.time()
        r = subprocess.run([sys.executable, str(BASE / paso)], cwd=BASE)
        if r.returncode != 0:
            sys.exit(f"\n*** Falló {paso} (código {r.returncode}) ***")
        print(f"   [{time.time() - t:5.1f} s] {paso}\n")
    print(f"Todo correcto en {time.time() - t0:.0f} s. JSON en web/public/data, informes en analysis/reports.")


if __name__ == "__main__":
    main()
