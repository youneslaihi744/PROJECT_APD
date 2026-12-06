"""
M10. Convergencia — ¿los municipios baratos se han encarecido más rápido que los caros?

Correlación entre log(nivel 2017) y crec_2017_2024 para alquiler y precio/m².
r < 0 indicaría convergencia (los baratos suben más).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402
from modules.m05_correlaciones import par  # noqa: E402

A, B = config.VENTANAS["2017_2024"]


def main():
    print("== M10 convergencia ==")
    p = utils.panel()
    ini = p[p["periodo"] == A].set_index("cod_municipio")
    fin = p[p["periodo"] == B].set_index("cod_municipio")
    salida, L = {}, ["# M10 — Convergencia", "", "r < 0 → convergencia (los baratos suben más).", ""]
    for clave, var in config.CONVERGENCIA_VARIABLES.items():
        x = np.log(ini[var])
        y = (fin[var] / ini[var] - 1) * 100
        res = par(x, y)
        dec = utils.dec_var(var)
        salida[clave] = {
            "variable": var, "x": f"log({var} {A})", "y": f"crecimiento {A}-{B} (%)", **res,
            "lectura": "convergencia" if res["pearson"]["r"] < -0.1 else
                       ("divergencia" if res["pearson"]["r"] > 0.1 else "sin relación clara"),
            "puntos": {cod: {"nivel_inicial": utils.r(ini.at[cod, var], dec), "log_nivel_inicial": utils.r(x[cod], 4),
                             "crec": utils.r(y[cod], 2)} for cod in x.index if not utils.es_nulo(y[cod])},
        }
        L.append(f"- **{var}**: r = {res['pearson']['r']} (n = {res['n']}), "
                 f"Spearman = {res['spearman']['r']} → {salida[clave]['lectura']}")
    utils.guardar_resultado("convergencia", {"anios": [A, B], **salida})
    e = utils.registrar_referencia("m10_convergencia_alquiler", salida["alquiler"]["pearson"]["r"])
    L += ["", "## Referencias", "", utils.linea_referencia(e)]
    utils.escribir_informe("m10_convergencia", L)
    print("  " + "; ".join(f"{k}: r={v['pearson']['r']} ({v['lectura']})" for k, v in salida.items()))


if __name__ == "__main__":
    main()
