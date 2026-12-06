"""
M1. Asequibilidad — ¿cuánto cuesta vivir aquí en relación con lo que se gana?

esfuerzo_pct, esfuerzo_q1_pct y anios_renta_compra ya vienen de la BD (01_clean los pasa a 0-100);
los agregados se calculan en 02_base_metrics como cociente de agregados.
Aquí: rankings por año y posición de cada municipio frente a su provincia, su CCAA y el total.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402
from variables import VARIABLES  # noqa: E402

ETIQUETAS_WEB = {
    "esfuerzo_pct": "Alquiler medio frente a renta media",
    "esfuerzo_q1_pct": "Alquiler barato frente a renta media",
    "anios_renta_compra": "Años de renta íntegra para comprar la vivienda media",
}
AVISO = ("La renta es la media del hogar: los hogares con menos ingresos soportan un esfuerzo mayor "
         "que el mostrado.")


def main():
    print("== M1 asequibilidad ==")
    p = utils.panel()
    largo = utils.leer_parquet(config.DERIVED, "agregados")
    agg = largo.set_index(["nivel", "codigo", "variable", "periodo"])["valor"]
    mun = utils.municipios().set_index("cod_municipio")

    salida = {c: {} for c in mun.index}
    resumen = {}
    for var in config.VARIABLES_ASEQUIBILIDAD:
        dec = utils.dec_var(var)
        resumen[var] = {}
        for anio, g in p.groupby("periodo"):
            g = g.set_index("cod_municipio")
            validos = g[var].dropna()
            rank = validos.rank(ascending=False, method="min").astype(int)   # 1 = menos asequible
            for cod in g.index:
                v = g.at[cod, var]
                prov, ccaa = mun.at[cod, "cod_provincia"], mun.at[cod, "cod_ccaa"]
                ref = {
                    "provincia": agg.get(("provincias", prov, var, anio)),
                    "ccaa": agg.get(("ccaa", ccaa, var, anio)),
                    "total": agg.get(("total", "ES", var, anio)),
                }
                # El valor está en series_municipios.json y n en resumen (no se duplican)
                salida[cod].setdefault(var, {})[str(anio)] = {
                    "rank": int(rank[cod]) if cod in rank.index else None,
                    **{f"dif_{k}": utils.r(utils.dif(x, v), dec + 1) for k, x in ref.items()},
                }
            orden = validos.sort_values(ascending=False)
            resumen[var][str(anio)] = {
                "n": int(len(validos)),
                "mediana": utils.r(validos.median(), dec),
                "mas_alto": [{"cod_municipio": c, "valor": utils.r(x, dec)} for c, x in orden.head(5).items()],
                "mas_bajo": [{"cod_municipio": c, "valor": utils.r(x, dec)} for c, x in orden.tail(5).items()],
            }

    utils.guardar_resultado("asequibilidad", {
        "variables": {v: {"etiqueta": ETIQUETAS_WEB[v], "unidad": VARIABLES[v]["unidad"],
                          "orden_ranking": "desc", "nota_ranking": "1 = menos asequible"}
                      for v in config.VARIABLES_ASEQUIBILIDAD},
        "aviso": AVISO,
        "municipios": salida,
        "resumen": resumen,
    })

    # Informe
    nombres = mun["municipio"]
    L = ["# M1 — Asequibilidad", "", f"- Municipios: {len(mun)}; años {config.ANIOS[0]}-{config.ANIOS[-1]}.",
         f"- Aviso: {AVISO}", "- Ranking: 1 = valor más alto (menos asequible). Diferencias = municipio − referencia.", ""]
    for var in config.VARIABLES_ASEQUIBILIDAD:
        g = p[p["periodo"] == 2024].set_index("cod_municipio")[var].dropna().sort_values(ascending=False)
        L += [f"## {ETIQUETAS_WEB[var]} (`{var}`), 2024 — n={len(g)}", ""]
        filas = []
        for cod in list(g.index[:8]) + list(g.index[-3:]):
            d = salida[cod][var]["2024"]
            filas.append({"rank": d["rank"], "cod": cod, "municipio": nombres[cod], "valor": g[cod],
                          "dif_provincia": d["dif_provincia"], "dif_ccaa": d["dif_ccaa"], "dif_total": d["dif_total"]})
        L += utils.tabla_md(pd.DataFrame(filas), dec=2) + [""]
    utils.escribir_informe("m01_asequibilidad", L)
    top = p[p.periodo == 2024].set_index("cod_municipio")["esfuerzo_pct"].idxmax()
    print(f"  Mayor esfuerzo 2024: {nombres[top]} ({p[p.periodo == 2024].set_index('cod_municipio').at[top, 'esfuerzo_pct']:.1f} %)")


if __name__ == "__main__":
    main()
