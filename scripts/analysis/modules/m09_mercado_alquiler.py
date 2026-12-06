"""
M9. Dentro del mercado del alquiler — ¿se encarece más el alquiler barato o el caro?

crec_q1_2017_2024, crec_q3_2017_2024, ratio_q3_q1 por año y evolución de la dispersión relativa
(recalculada sin redondear: dispersion_mensual_relativa_calc).
País Vasco sin cuartiles -> null y aviso.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402

AVISO = ("País Vasco no publica cuartiles del alquiler y Pamplona no tiene alquiler en 2017-2020: "
         "quedan fuera del cálculo 2017-2024.")


def main():
    print("== M9 mercado del alquiler ==")
    p = utils.panel()
    c = utils.cambios()
    p["ratio_q3_q1"] = p["alquiler_mensual_q3"] / p["alquiler_mensual_q1"]

    municipios, sin_datos = {}, []
    for cod, g in p.groupby("cod_municipio"):
        gi = g.set_index("periodo")
        q1, q3 = c.at[cod, "crec_q1_2017_2024"], c.at[cod, "crec_q3_2017_2024"]
        municipios[cod] = {
            "crec_q1_2017_2024": utils.r(q1, 1), "crec_q3_2017_2024": utils.r(q3, 1),
            "crec_q1_2021_2024": utils.r(c.at[cod, "crec_q1_2021_2024"], 1),
            "crec_q3_2021_2024": utils.r(c.at[cod, "crec_q3_2021_2024"], 1),
            "q1_crece_mas": None if utils.es_nulo(q1) or utils.es_nulo(q3) else bool(q1 > q3),
            "ratio_q3_q1": utils.serie(gi["ratio_q3_q1"], 3, config.ANIOS),
            "dispersion_relativa": utils.serie(gi["dispersion_mensual_relativa_calc"], 3, config.ANIOS),
        }
        if gi["alquiler_mensual_q1"].isna().all():
            sin_datos.append(cod)

    ok = c[["crec_q1_2017_2024", "crec_q3_2017_2024"]].dropna()
    resumen = {
        "n": int(len(ok)),
        "mediana_crec_q1": utils.r(ok["crec_q1_2017_2024"].median(), 1),
        "mediana_crec_q3": utils.r(ok["crec_q3_2017_2024"].median(), 1),
        "n_q1_crece_mas": int((ok["crec_q1_2017_2024"] > ok["crec_q3_2017_2024"]).sum()),
        "mediana_ratio_q3_q1": utils.serie(p.groupby("periodo")["ratio_q3_q1"].median(), 3, config.ANIOS),
        "mediana_dispersion_relativa": utils.serie(
            p.groupby("periodo")["dispersion_mensual_relativa_calc"].median(), 3, config.ANIOS),
    }
    utils.guardar_resultado("mercado_alquiler", {"resumen": resumen, "sin_datos": sin_datos, "aviso": AVISO,
                                                 "municipios": municipios})

    refs = [utils.registrar_referencia("m09_mediana_crec_q1", resumen["mediana_crec_q1"]),
            utils.registrar_referencia("m09_mediana_crec_q3", resumen["mediana_crec_q3"]),
            utils.registrar_referencia("m09_q1_crece_mas", resumen["n_q1_crece_mas"], f"n={resumen['n']}")]
    L = ["# M9 — Mercado del alquiler", "", f"- {AVISO}", f"- Sin cuartiles: {', '.join(sin_datos)}", "",
         "## Referencias", "", *[utils.linea_referencia(e) for e in refs], "",
         "## Evolución (medianas entre municipios)", ""]
    L += utils.tabla_md(pd.DataFrame({"anio": config.ANIOS,
                                      "ratio_q3_q1": list(resumen["mediana_ratio_q3_q1"].values()),
                                      "dispersion_relativa": list(resumen["mediana_dispersion_relativa"].values())}),
                        dec=3)
    utils.escribir_informe("m09_mercado_alquiler", L)
    print(f"  mediana Q1 {resumen['mediana_crec_q1']} %, Q3 {resumen['mediana_crec_q3']} %, "
          f"Q1 crece más en {resumen['n_q1_crece_mas']} de {resumen['n']}")


if __name__ == "__main__":
    main()
