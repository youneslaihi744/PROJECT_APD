"""
M3. Tijera alquiler–renta — ¿ha subido el alquiler más que los ingresos?

- Índices base 100 en 2017 (alquiler, renta, precio/m², alquiler Q1).
- brecha_alq_renta_<A>_<B>_pp = crec_alquiler − crec_renta (puntos), ventanas 2017-2024 y 2021-2024
  (la segunda incluye Pamplona). Calculadas en 02_base_metrics.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402

VENTANAS = ["2017_2024", "2021_2024"]
BASE = config.ANIO_BASE_TIJERA


def main():
    print("== M3 tijera ==")
    p = utils.panel()
    c = utils.cambios()
    mun = utils.municipios().set_index("cod_municipio")

    municipios = {}
    for cod, g in p.groupby("cod_municipio"):
        gi = g.set_index("periodo")
        indices = {}
        for var in config.VARIABLES_TIJERA:
            base = gi.at[BASE, var]
            indices[var] = utils.serie({a: (x / base * 100 if not utils.es_nulo(base) else None)
                                        for a, x in gi[var].items()}, 1, config.ANIOS)
        municipios[cod] = {"indices": indices}
        for v in VENTANAS:
            municipios[cod][f"crec_alquiler_{v}"] = utils.r(c.at[cod, f"crec_alquiler_{v}"], 1)
            municipios[cod][f"crec_renta_{v}"] = utils.r(c.at[cod, f"crec_renta_{v}"], 1)
            municipios[cod][f"brecha_alq_renta_{v}_pp"] = utils.r(c.at[cod, f"brecha_alq_renta_{v}_pp"], 1)

    resumen, ranking = {}, {}
    for v in VENTANAS:
        b = c[f"brecha_alq_renta_{v}_pp"].dropna().sort_values(ascending=False)
        resumen[v] = {"n": int(len(b)), "n_brecha_positiva": int((b > 0).sum()),
                      "mediana_brecha_pp": utils.r(b.median(), 1),
                      "mediana_crec_alquiler": utils.r(c[f"crec_alquiler_{v}"].median(), 1),
                      "mediana_crec_renta": utils.r(c[f"crec_renta_{v}"].median(), 1)}
        ranking[v] = [{"cod_municipio": k, "brecha_pp": utils.r(x, 1)} for k, x in b.items()]

    # Agregados: índice del año t = agregado_t / agregado_base con los municipios que tienen ambos años
    agregados = {"total": None, "ccaa": {}, "provincias": {}}
    grupos = [("total", "ES", p)] + [("ccaa", k, g) for k, g in p.groupby("cod_ccaa")] + \
             [("provincias", k, g) for k, g in p.groupby("cod_provincia")]
    for nivel, cod, g in grupos:
        bloque = {"indices": {}}
        for var in config.VARIABLES_TIJERA:
            idx = {}
            for a in config.ANIOS:
                xa, xb, n = utils.agregar_composicion_constante(g, var, BASE, a)
                idx[a] = xb / xa * 100 if n else None
            bloque["indices"][var] = utils.serie(idx, 1, config.ANIOS)
        for v in VENTANAS:
            a, b_ = config.VENTANAS[v]
            ca = utils.crec(*utils.agregar_composicion_constante(g, "alquiler_mensual_medio", a, b_)[:2])
            cr = utils.crec(*utils.agregar_composicion_constante(g, "renta_media_anual_hogar", a, b_)[:2])
            bloque[f"brecha_alq_renta_{v}_pp"] = utils.r(ca - cr, 1)
        if nivel == "total":
            agregados["total"] = bloque
        else:
            agregados[nivel][cod] = bloque

    utils.guardar_resultado("tijera", {
        "anio_base": BASE, "variables": config.VARIABLES_TIJERA, "ventanas": VENTANAS,
        "resumen": resumen, "ranking": ranking, "municipios": municipios, "agregados": agregados,
        "notas": ["Pamplona no tiene alquiler en 2017-2020: no entra en la ventana 2017-2024 ni en los índices "
                  "base 2017 del alquiler, pero sí en 2021-2024."],
    })

    e = utils.registrar_referencia("m03_brecha_positiva_2017_2024", resumen["2017_2024"]["n_brecha_positiva"],
                                   f"n={resumen['2017_2024']['n']}")
    L = ["# M3 — Tijera alquiler–renta", "", "## Resumen", ""]
    L += utils.tabla_md(pd.DataFrame([{"ventana": k, **x} for k, x in resumen.items()]), dec=1)
    L += ["", "## Referencias", "", utils.linea_referencia(e), "", "## Mayores brechas 2017-2024", ""]
    t = pd.DataFrame(ranking["2017_2024"][:10])
    t["municipio"] = t["cod_municipio"].map(mun["municipio"])
    L += utils.tabla_md(t, dec=1)
    L += ["", f"Total (composición constante): brecha 2017-2024 = {agregados['total']['brecha_alq_renta_2017_2024_pp']} "
              f"puntos; 2021-2024 = {agregados['total']['brecha_alq_renta_2021_2024_pp']} puntos."]
    utils.escribir_informe("m03_tijera", L)
    print(f"  Brecha > 0 en 2017-2024: {resumen['2017_2024']['n_brecha_positiva']} de {resumen['2017_2024']['n']} "
          f"-> referencia {'OK' if e['ok'] else 'NO COINCIDE'}")


if __name__ == "__main__":
    main()
