"""
M4. Simulador de zona tensionada (Ley 12/2023, art. 18, redacción de 2023)

Criterio de esfuerzo (criterio A de la ley): coste mensual × 12 ÷ renta media del hogar > 30 %.
  - versión alquiler: alquiler_mensual_medio
  - versión compra:   cuota de M2 (vivienda tipo)
  Sin suministros -> la versión alquiler es una cota inferior.

Lógica de tres valores: cumple = True si alguna versión es True; null si alguna es desconocida
y ninguna es True; False en otro caso.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402
from modules.m02_comprar_alquilar import calcular  # noqa: E402

UMBRAL_PCT = config.UMBRAL_ESFUERZO_LEY * 100
AVISOS = [
    "Es una simulación con los criterios de la Ley 12/2023 (redacción de 2023) aplicados a 2017-2024, "
    "no una declaración oficial: la declaran las CCAA o los ayuntamientos, por zonas que pueden ser más "
    "pequeñas que un municipio.",
    "Se evalúa el criterio de esfuerzo de la ley (coste de la vivienda por encima del 30 % de la renta del "
    "hogar) en dos versiones: con el alquiler medio y con la cuota hipotecaria. La de "
    "alquiler es una cota inferior porque no incluye los suministros básicos (luz, agua, gas…): un municipio "
    "que no cumple aquí podría cumplir al sumarlos.",
    f"La versión de compra usa la cuota de una vivienda tipo de {config.SUPERFICIE_TIPO_M2} m² "
    f"({int(config.FINANCIACION * 100)} % financiado a {config.PLAZO_ANIOS} años).",
]


def o3(*valores):
    """OR de tres valores (True / False / None)."""
    if any(v is True for v in valores):
        return True
    if any(v is None for v in valores):
        return None
    return False


def cumple(x):
    return None if utils.es_nulo(x) else bool(x > UMBRAL_PCT)


def main():
    print("== M4 zona tensionada ==")
    p = utils.panel()
    tipos = utils.fecha().set_index("periodo")["tipo_interes"]
    res = calcular(p["precio_m2_vivienda"], p["alquiler_anual_m2_medio"], p["renta_media_anual_hogar"],
                   p["periodo"].map(tipos))
    p["esfuerzo_alquiler_pct"] = p["esfuerzo_pct"]
    p["esfuerzo_compra_pct"] = res["esfuerzo_compra_pct"]

    por_anio, resumen_anio = {}, {}
    for _, f in p.iterrows():
        a_alq, a_com = cumple(f["esfuerzo_alquiler_pct"]), cumple(f["esfuerzo_compra_pct"])
        por_anio.setdefault(f["cod_municipio"], {})[str(int(f["periodo"]))] = {
            "esfuerzo_alquiler_pct": utils.r(f["esfuerzo_alquiler_pct"], 1),
            "esfuerzo_compra_pct": utils.r(f["esfuerzo_compra_pct"], 1),
            "cumple_a_alquiler": a_alq, "cumple_a_compra": a_com, "cumple_a": o3(a_alq, a_com),
        }
    for a in config.ANIOS:
        regs = [por_anio[c][str(a)] for c in por_anio]
        resumen_anio[str(a)] = {k: sum(1 for x in regs if x[k] is True)
                                for k in ("cumple_a_alquiler", "cumple_a_compra", "cumple_a")}
        resumen_anio[str(a)]["n_desconocido"] = sum(1 for x in regs if x["cumple_a"] is None)

    utils.guardar_resultado("zona_tensionada", {
        "umbral_esfuerzo_pct": UMBRAL_PCT, "incluye_suministros": config.INCLUIR_SUMINISTROS,
        "criterio": f"Coste mensual de la vivienda × 12 ÷ renta media del hogar > {UMBRAL_PCT:.0f} % "
                    "(alquiler medio o cuota hipotecaria; sin suministros).",
        "avisos": AVISOS,
        "resumen": {"por_anio": resumen_anio},
        "por_anio": por_anio,
    })

    nombres = utils.municipios().set_index("cod_municipio")["municipio"]
    L = ["# M4 — Simulador de zona tensionada (criterio de esfuerzo)", "", *[f"- {a}" for a in AVISOS], "",
         "## Municipios que cumplen el criterio de esfuerzo por año", ""]
    L += utils.tabla_md(pd.DataFrame([{"anio": a, **x} for a, x in resumen_anio.items()]), dec=0)
    m = p["esfuerzo_alquiler_pct"].max()
    L += ["", f"- Esfuerzo máximo del alquiler en todo el periodo: **{m:.1f} %** → ningún municipio supera "
              f"el {UMBRAL_PCT:.0f} % con el alquiler medio (sin suministros).", "",
          "## Cumplen por la versión compra en 2024", ""]
    t = p[(p["periodo"] == 2024) & (p["esfuerzo_compra_pct"] > UMBRAL_PCT)].sort_values(
        "esfuerzo_compra_pct", ascending=False)
    t = t.assign(municipio=t["cod_municipio"].map(nombres))[
        ["cod_municipio", "municipio", "esfuerzo_compra_pct", "esfuerzo_alquiler_pct"]]
    L += utils.tabla_md(t, dec=1)
    utils.escribir_informe("m04_zona_tensionada", L)
    print("  Cumplen el criterio de esfuerzo por año: " + ", ".join(f"{a}: {x['cumple_a']}" for a, x in resumen_anio.items()))


if __name__ == "__main__":
    main()
