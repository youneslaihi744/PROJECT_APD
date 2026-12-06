"""
M5. Relaciones entre variables — ¿qué variables se mueven junto con el precio y el alquiler?

1. Niveles (2024): Pearson y Spearman.
2. Cambios (2017-2024; turismo 2020-2024).
3. Parciales: niveles 2024 controlando por log(poblacion). Delitos y centros solo aquí y por habitante.
Para cada par: r de Pearson, r de Spearman, n, pendiente y ordenada (recta y ~ x) y `mecanica`.
Sin contrastes de hipótesis (no se calculan p-valores): solo se describe la fuerza de la relación.
"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402
from variables import etiqueta  # noqa: E402


def es_mecanica(a, b):
    d = config.DERIVADAS_DE
    if a in d.get(b, []) or b in d.get(a, []):
        return True
    return a in d and b in d and bool(set(d[a]) & set(d[b]))


def recta(x, y):
    pend, orden = np.polyfit(x, y, 1)
    return pend, orden


def par(x: pd.Series, y: pd.Series):
    """Pearson (relación lineal entre los valores) y Spearman (entre los puestos), n y recta y ~ x."""
    m = x.notna() & y.notna()
    x, y = x[m].astype(float), y[m].astype(float)
    n = int(m.sum())
    if n < 5:
        return None
    pend, orden = recta(x, y)
    return {"n": n, "pearson": {"r": utils.r(float(x.corr(y)), 3)},
            "spearman": {"r": utils.r(float(x.corr(y, method="spearman")), 3)},
            "pendiente": utils.r(pend, 6), "ordenada": utils.r(orden, 4)}


def residuos(s: pd.Series, control: pd.Series) -> pd.Series:
    m = s.notna() & control.notna()
    b = np.polyfit(control[m], s[m], 1)
    return (s - np.polyval(b, control)).where(m)


def matriz(datos: pd.DataFrame, variables):
    pares = []
    for a, b in itertools.combinations(variables, 2):
        res = par(datos[a], datos[b])
        if res is None:
            continue
        pares.append({"x": a, "y": b, **res, "mecanica": es_mecanica(a, b)})
    return pares


def puntos(datos: pd.DataFrame, variables, dec=None):
    return {v: {c: utils.r(x, dec if dec is not None else utils.dec_var(v, 2))
                for c, x in datos[v].items() if not utils.es_nulo(x)} for v in variables}


def buscar(pares, a, b):
    for q in pares:
        if {q["x"], q["y"]} == {a, b}:
            return q
    return None


def main():
    print("== M5 correlaciones ==")
    niveles = utils.corte(config.ANIO_CORTE)
    camb = utils.cambios()

    p_niv = matriz(niveles, config.CORR_NIVELES)
    p_cam = matriz(camb, config.CORR_CAMBIOS)
    ctrl = niveles[config.CORR_CONTROL]
    resid = pd.DataFrame({v: residuos(niveles[v], ctrl) for v in config.CORR_PARCIALES})
    p_par = matriz(resid, config.CORR_PARCIALES)

    # Relaciones destacadas (referencias del SPECS). Turismo: se publican las dos definiciones; la principal
    # es el nivel 2024. Centros sanitarios: por 100.000 hab. y parcial (controlando por log(población)).
    tur = par(camb["crec_alquiler_2017_2024"], niveles["pct_vivienda_turistica"])
    tur_dif = buscar(p_cam, "crec_alquiler_2017_2024", "dif_turisticas_2020_2024_pp")
    cen_hab = par(niveles["alquiler_mensual_medio"], niveles["centros_por_100k_hab"])
    cen_par_hab = buscar(p_par, "alquiler_mensual_medio", "centros_por_100k_hab")
    destacadas = [
        {"id": "poblacion", "x": "crec_alquiler_2017_2024", "y": "crec_poblacion_2017_2024", "tipo": "cambios",
         "principal": True, "titulo": "Subida del alquiler y crecimiento de la población (2017-2024)",
         **buscar(p_cam, "crec_alquiler_2017_2024", "crec_poblacion_2017_2024")},
        {"id": "renta", "x": "crec_alquiler_2017_2024", "y": "crec_renta_2017_2024", "tipo": "cambios",
         "principal": True, "titulo": "Subida del alquiler y subida de la renta (2017-2024)",
         **buscar(p_cam, "crec_alquiler_2017_2024", "crec_renta_2017_2024")},
        {"id": "turisticas_nivel", "x": "crec_alquiler_2017_2024", "y": "pct_vivienda_turistica",
         "tipo": "cambio_frente_a_nivel", "principal": True,
         "titulo": "Subida del alquiler (2017-2024) y peso de la vivienda turística en 2024",
         "nota": "Nivel de vivienda turística en 2024 (% del parque) frente al crecimiento del alquiler 2017-2024.",
         **tur},
        {"id": "turisticas_variacion", "x": "crec_alquiler_2017_2024", "y": "dif_turisticas_2020_2024_pp",
         "tipo": "cambios", "principal": False,
         "titulo": "Subida del alquiler (2017-2024) y aumento de la vivienda turística (2020-2024)",
         "nota": "Variación en puntos de la vivienda turística 2020-2024 (la estadística empieza en 2020).",
         **tur_dif},
        {"id": "centros_hab_parcial", "x": "alquiler_mensual_medio", "y": "centros_por_100k_hab", "tipo": "parcial",
         "principal": True, "titulo": "Alquiler y centros sanitarios por 100.000 habitantes (2024)",
         "nota": "Correlación parcial controlando por log(población). Sin controlar: "
                 f"r = {str(cen_hab['pearson']['r']).replace('.', ',').replace('-', '−')}.", **cen_par_hab},
    ]

    puntos_niv = puntos(niveles, sorted(set(config.CORR_NIVELES) | {"centros_por_100k_hab"}))
    puntos_cam = puntos(camb, config.CORR_CAMBIOS, dec=2)
    puntos_par = puntos(resid, config.CORR_PARCIALES, dec=4)

    todas = set(config.CORR_NIVELES) | set(config.CORR_CAMBIOS) | set(config.CORR_PARCIALES) | {
        "centros_por_100k_hab"}
    utils.guardar_resultado("correlaciones", {
        "anio": config.ANIO_CORTE,
        "control_parciales": config.CORR_CONTROL,
        "variables": {"niveles": config.CORR_NIVELES, "cambios": config.CORR_CAMBIOS,
                      "parciales": config.CORR_PARCIALES},
        "etiquetas": {v: etiqueta(v) for v in sorted(todas)},
        "pares": {"niveles": p_niv, "cambios": p_cam, "parciales": p_par},
        "destacadas": destacadas,
        "puntos": {"niveles": puntos_niv, "cambios": puntos_cam, "parciales": puntos_par},
        "notas": [
            "Correlación no implica causalidad.",
            "Pares `mecanica: true`: una variable se calcula a partir de la otra; su correlación es en parte "
            "aritmética.",
            "Parciales: correlación de los residuos de cada variable tras regresarla sobre log(población); "
            "los puntos son esos residuos.",
            "Sin contrastes estadísticos: r describe la fuerza de la relación en estos municipios.",
            "Delitos y centros sanitarios solo se usan en parciales y por habitante (centros por 100.000 hab.).",
        ],
    })

    refs = [
        utils.registrar_referencia("m05_cambios_poblacion", destacadas[0]["pearson"]["r"],
                                   "crec_alquiler_2017_2024 vs crec_poblacion_2017_2024"),
        utils.registrar_referencia("m05_cambios_renta", destacadas[1]["pearson"]["r"],
                                   "crec_alquiler_2017_2024 vs crec_renta_2017_2024"),
        utils.registrar_referencia("m05_turisticas_nivel", tur["pearson"]["r"],
                                   "crec_alquiler_2017_2024 vs pct_vivienda_turistica (nivel 2024)"),
        utils.registrar_referencia("m05_turisticas_variacion", tur_dif["pearson"]["r"],
                                   "crec_alquiler_2017_2024 vs dif_turisticas_2020_2024_pp"),
        utils.registrar_referencia("m05_parcial_alquiler_centros_hab", cen_par_hab["pearson"]["r"],
                                   "alquiler_mensual_medio vs centros_por_100k_hab, parcial | log(población); "
                                   f"sin controlar r = {cen_hab['pearson']['r']}"),
    ]

    def top(pares, k=10):
        t = sorted([q for q in pares if not q["mecanica"]], key=lambda q: -abs(q["pearson"]["r"]))[:k]
        return pd.DataFrame([{"x": q["x"], "y": q["y"], "r": q["pearson"]["r"], "spearman": q["spearman"]["r"],
                              "n": q["n"]} for q in t])

    L = ["# M5 — Correlaciones", "",
         f"- Pares: niveles {len(p_niv)}, cambios {len(p_cam)}, parciales {len(p_par)}; "
         f"mecánicos: {sum(q['mecanica'] for q in p_niv + p_cam + p_par)}.", "", "## Referencias", ""]
    L += [utils.linea_referencia(e) for e in refs]
    for nombre, pares in [("Niveles 2024", p_niv), ("Cambios", p_cam), ("Parciales (| log población)", p_par)]:
        L += ["", f"## {nombre}: pares no mecánicos más fuertes (Pearson)", ""] + utils.tabla_md(top(pares), dec=3)
    utils.escribir_informe("m05_correlaciones", L)
    print("  Referencias: " + ", ".join(f"{e['clave']}={e['obtenido']} ({'OK' if e['ok'] else 'NO'})" for e in refs))


if __name__ == "__main__":
    main()
