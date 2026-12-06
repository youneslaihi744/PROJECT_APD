"""
M12. Comunidades autónomas: construcción y población — ¿cuántas personas nuevas hay por vivienda terminada?

- Por año: ratio_saldo_viviendas (BD); null con motivo si saldo ≤ 0.
- Acumulado 2021-2024 = Σ saldo_total ÷ Σ viviendas_terminadas (cifra principal).
- Línea de referencia: personas por hogar (Σ poblacion ÷ Σ num_hogares de los 102 municipios).
- Índices base 100 (2010) de indice_ipv y salario_medio (2010-2024) y su brecha en puntos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402

AVISOS = [
    "2021 tiene un saldo migratorio muy bajo en casi todas las CCAA: los años sueltos dan saltos; "
    "la cifra principal es el acumulado 2021-2024.",
    "Si el saldo es ≤ 0 el ratio no tiene sentido y se deja vacío.",
    "Lectura: si una CCAA está muy por encima de las personas por hogar, llegan más personas de las que caben "
    "en las viviendas que se terminan.",
    "salario_medio no tiene dato en Ceuta ni Melilla.",
]
MOTIVO = "saldo negativo"


def main():
    print("== M12 CCAA ==")
    f = utils.leer_parquet(config.CLEAN, "fact_vivienda_ccaa")
    f = f[f["periodo"].between(config.ANIO_INICIO_CCAA, config.ANIO_FIN_CCAA)]
    nombres = utils.leer_parquet(config.CLEAN, "dim_ccaa").set_index("cod_ccaa")["ccaa"]
    a, b = config.VENTANA_SALDO
    base = config.ANIO_BASE_CCAA

    p = utils.panel()
    g = p.groupby("periodo")[["poblacion", "num_hogares"]].sum()
    personas_hogar = g["poblacion"] / g["num_hogares"]

    ccaa, filas = {}, []
    for cod, d in f.groupby("cod_ccaa"):
        di = d.set_index("periodo")
        ratio, motivos = {}, {}
        for anio in config.ANIOS_CCAA:
            s = di.at[anio, "saldo_total"]
            if utils.es_nulo(s):
                ratio[anio] = None
            elif s <= 0:
                ratio[anio], motivos[str(anio)] = None, MOTIVO
            else:
                ratio[anio] = di.at[anio, "ratio_saldo_viviendas"]
        v = di.loc[a:b]
        saldo, viv = v["saldo_total"].sum(), v["viviendas_terminadas"].sum()
        acum = saldo / viv if saldo > 0 else None
        idx = {}
        for var in ["indice_ipv", "salario_medio"]:
            b0 = di.at[base, var]
            idx[var] = {x: (di.at[x, var] / b0 * 100 if not utils.es_nulo(b0) else None) for x in config.ANIOS_CCAA}
        brecha = {x: (None if utils.es_nulo(idx["salario_medio"][x]) else idx["indice_ipv"][x] - idx["salario_medio"][x])
                  for x in config.ANIOS_CCAA}
        ccaa[cod] = {
            "nombre": nombres[cod],
            "series": {
                "indice_ipv": utils.serie(di["indice_ipv"], 2, config.ANIOS_CCAA),
                "salario_medio": utils.serie(di["salario_medio"], 0, config.ANIOS_CCAA),
                "viviendas_terminadas": utils.serie(di["viviendas_terminadas"], 0, config.ANIOS_CCAA),
                "saldo_total": utils.serie(di["saldo_total"], 0, config.ANIOS_CCAA),
                "ratio_saldo_viviendas": utils.serie(ratio, 2, config.ANIOS_CCAA),
            },
            "motivos": {"ratio_saldo_viviendas": motivos},
            f"acumulado_{a}_{b}": {"saldo_total": int(saldo), "viviendas_terminadas": int(viv),
                                   "ratio": utils.r(acum, 2), "motivo": None if acum is not None else MOTIVO},
            f"indices_base_{base}": {k: utils.serie(x, 1, config.ANIOS_CCAA) for k, x in idx.items()},
            "brecha_ipv_salario_pp": utils.serie(brecha, 1, config.ANIOS_CCAA),
        }
        filas.append({"cod": cod, "ccaa": nombres[cod], "saldo": int(saldo), "viviendas": int(viv),
                      "acumulado": acum, "brecha_2024": brecha[config.ANIO_FIN_CCAA]})

    utils.guardar_resultado("ccaa", {
        "anios": config.ANIOS_CCAA, "ventana_saldo": [a, b], "anio_base_indices": base,
        "referencia_personas_hogar": utils.serie(personas_hogar, 2, config.ANIOS),
        "avisos": AVISOS, "ccaa": ccaa,
    })

    refs = [utils.registrar_referencia("m12_personas_hogar_2024", personas_hogar[2024]),
            utils.registrar_referencia("m12_acumulado_madrid", ccaa["13"][f"acumulado_{a}_{b}"]["ratio"]),
            utils.registrar_referencia("m12_acumulado_asturias", ccaa["03"][f"acumulado_{a}_{b}"]["ratio"]),
            utils.registrar_referencia("m12_acumulado_andalucia", ccaa["01"][f"acumulado_{a}_{b}"]["ratio"])]
    t = pd.DataFrame(filas).sort_values("acumulado", ascending=False, na_position="last")
    L = ["# M12 — CCAA: construcción y población", "", *[f"- {x}" for x in AVISOS], "",
         f"- Personas por hogar (referencia) 2024: {personas_hogar[2024]:.3f}", "",
         "## Referencias", "", *[utils.linea_referencia(e) for e in refs], "",
         f"## Acumulado {a}-{b} y brecha IPV − salario 2024 (índices base {base})", ""]
    L += utils.tabla_md(t, dec=2)
    utils.escribir_informe("m12_ccaa", L)
    print(f"  personas/hogar 2024 = {personas_hogar[2024]:.3f}; acumulado Madrid "
          f"{ccaa['13'][f'acumulado_{a}_{b}']['ratio']}, Ceuta {ccaa['18'][f'acumulado_{a}_{b}']}")


if __name__ == "__main__":
    main()
