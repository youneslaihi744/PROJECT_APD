"""
02_base_metrics.py — Fase 2: métricas derivadas, crecimientos y agregados (SPECS 5.2)

Salidas:
  data/derived/panel.parquet        municipio × año con variables originales y derivadas
  data/derived/cambios.parquet      un registro por municipio con crecimientos y brechas
  data/derived/agregados.parquet    nivel × unidad × variable × año (valor, n)
  data/results/series_municipios.json, agregados.json
"""
import numpy as np
import pandas as pd

import config
import utils
from variables import VARIABLES, VARIABLES_SERIES

VARS_AGREGABLES = [v for v in VARIABLES_SERIES if VARIABLES[v]["agregacion"] is not None]


def construir_panel():
    fact = utils.leer_parquet(config.CLEAN, "fact_vivienda")
    mun = utils.municipios()
    p = fact.merge(mun[["cod_municipio", "cod_provincia", "cod_ccaa"]], on="cod_municipio", how="left")
    for c in ["num_hogares", "poblacion", "personas_extranjeras", "num_centros_sanitarios"]:
        p[c] = p[c].astype(float)
    p["centros_por_100k_hab"] = p["num_centros_sanitarios"] / p["poblacion"] * 100_000
    # Auxiliares en logaritmo para correlaciones parciales y perfiles (no se exportan en series)
    p["log_poblacion"] = np.log(p["poblacion"])
    p["log_renta"] = np.log(p["renta_media_anual_hogar"])
    p["log_precio_m2"] = np.log(p["precio_m2_vivienda"])
    p["log_alquiler_m2"] = np.log(p["alquiler_anual_m2_medio"])
    return p.sort_values(["cod_municipio", "periodo"]).reset_index(drop=True)


def ventanas_de(alias):
    _, _, vents = config.CAMBIOS[alias]
    todas = {**config.VENTANAS, **config.VENTANAS_EXTRA}
    return [(v, *todas[v]) for v in vents]


def construir_cambios(p):
    ancho = {}
    for alias, (var, tipo, _) in config.CAMBIOS.items():
        piv = p.pivot(index="cod_municipio", columns="periodo", values=var)
        for nombre_v, a, b in ventanas_de(alias):
            f = utils.crec if tipo == "crec" else utils.dif
            ancho[utils.nombre_cambio(alias, nombre_v, tipo)] = pd.Series(
                [f(x, y) for x, y in zip(piv[a], piv[b])], index=piv.index)
    c = pd.DataFrame(ancho)
    for v in config.VENTANAS_BRECHA:
        c[f"brecha_alq_renta_{v}_pp"] = c[f"crec_alquiler_{v}"] - c[f"crec_renta_{v}"]
    return c.reset_index()


def unidades(p, mun, dim_prov, dim_ccaa):
    """[(nivel, codigo, nombre, filas_del_panel)]"""
    out = [("total", "ES", f"Total ({mun['cod_municipio'].nunique()} municipios)", p)]
    nom_ccaa = dim_ccaa.set_index("cod_ccaa")["ccaa"]
    nom_prov = dim_prov.set_index("cod_provincia")["provincia"]
    for cod, g in p.groupby("cod_ccaa"):
        out.append(("ccaa", cod, nom_ccaa[cod], g))
    for cod, g in p.groupby("cod_provincia"):
        out.append(("provincias", cod, nom_prov[cod], g))
    return out


def cambios_agregados(g):
    res, cob = {}, {}
    for alias, (var, tipo, _) in config.CAMBIOS.items():
        for nombre_v, a, b in ventanas_de(alias):
            xa, xb, n = utils.agregar_composicion_constante(g, var, a, b)
            nombre = utils.nombre_cambio(alias, nombre_v, tipo)
            res[nombre] = utils.crec(xa, xb) if tipo == "crec" else utils.dif(xa, xb)
            cob[nombre] = n
    for v in config.VENTANAS_BRECHA:
        res[f"brecha_alq_renta_{v}_pp"] = res[f"crec_alquiler_{v}"] - res[f"crec_renta_{v}"]
    return res, cob


def main():
    print("== 02_base_metrics ==")
    mun = utils.municipios()
    dim_prov = utils.leer_parquet(config.CLEAN, "dim_provincia")
    dim_ccaa = utils.leer_parquet(config.CLEAN, "dim_ccaa")

    p = construir_panel()
    c = construir_cambios(p)
    utils.guardar_parquet(p, config.DERIVED, "panel")
    utils.guardar_parquet(c, config.DERIVED, "cambios")

    # --- Agregados ------------------------------------------------------------------
    filas_largo = []
    agregados_json = {"total": None, "ccaa": {}, "provincias": {}}
    for nivel, cod, nombre, g in unidades(p, mun, dim_prov, dim_ccaa):
        cods = sorted(g["cod_municipio"].unique())
        series, cobertura = {}, {}
        for var in VARS_AGREGABLES:
            valores, ns = {}, {}
            for anio, ga in g.groupby("periodo"):
                valores[anio], ns[anio] = utils.agregar(ga, var)
                filas_largo.append({"nivel": nivel, "codigo": cod, "variable": var, "periodo": int(anio),
                                    "valor": valores[anio], "n": ns[anio]})
            series[var] = utils.serie(valores, utils.dec_var(var), config.ANIOS)
            incompleto = {str(a): n for a, n in ns.items() if n < len(cods)}
            if incompleto:
                cobertura[var] = incompleto
        camb, cob_camb = cambios_agregados(g)
        unidad = {
            "nombre": nombre, "n_municipios": len(cods), "municipios": cods,
            "series": series, "cobertura": cobertura,
            "cambios": {k: utils.r(v, 2) for k, v in camb.items()},
            "cobertura_cambios": {k: n for k, n in cob_camb.items() if n < len(cods)},
        }
        if nivel == "total":
            agregados_json["total"] = unidad
        else:
            agregados_json[nivel][cod] = unidad
    largo = pd.DataFrame(filas_largo)
    utils.guardar_parquet(largo, config.DERIVED, "agregados")
    utils.guardar_resultado("agregados", agregados_json)

    # --- Series por municipio ------------------------------------------------------------
    series_m = {}
    for cod, g in p.groupby("cod_municipio"):
        gi = g.set_index("periodo")
        series_m[cod] = {var: utils.serie(gi[var], utils.dec_var(var), config.ANIOS) for var in VARIABLES_SERIES}
    cambios_m = {fila["cod_municipio"]: {k: utils.r(v, 2) for k, v in fila.items() if k != "cod_municipio"}
                 for fila in c.to_dict("records")}
    utils.guardar_resultado("series_municipios", {
        "anios": config.ANIOS, "variables": VARIABLES_SERIES,
        "municipios": series_m, "cambios": cambios_m,
    })

    # --- Informe: revisión de agregados en 3 provincias ---------------------------------------
    L = ["# Fase 2 — Métricas base y agregados", "",
         f"- Panel: {len(p)} filas; cambios: {len(c)} municipios × {c.shape[1] - 1} indicadores.",
         f"- Unidades agregadas: 1 total, {len(agregados_json['ccaa'])} CCAA, "
         f"{len(agregados_json['provincias'])} provincias.",
         "- Regla: importes y precios por m² ponderados por hogares; tasas de población por población; "
         "cocientes como cociente de agregados sobre el mismo conjunto de municipios; conteos sumados.",
         "- Crecimientos de agregados con composición constante (solo municipios con dato en ambos años).", ""]
    revisar = ["esfuerzo_pct", "alquiler_mensual_medio", "renta_media_anual_hogar", "precio_m2_vivienda",
               "anios_renta_compra", "tasa_desempleo"]
    for cod_prov in ["28", "08", "11"]:
        u = agregados_json["provincias"][cod_prov]
        L += [f"## Provincia {cod_prov} — {u['nombre']} ({u['n_municipios']} municipios)", ""]
        g = p[(p["cod_provincia"] == cod_prov) & (p["periodo"] == 2024)]
        # Recalculo independiente del esfuerzo agregado y contraste con la media simple de cocientes
        h = g["num_hogares"]
        manual = (g["alquiler_mensual_medio"] * 12 * h).sum() / (g["renta_media_anual_hogar"] * h).sum() * 100
        simple = g["esfuerzo_pct"].mean()
        filas = [{"variable": v, "agregado_2024": u["series"][v]["2024"],
                  "min_municipio": g[v].min(), "max_municipio": g[v].max()} for v in revisar]
        L += utils.tabla_md(pd.DataFrame(filas), dec=2)
        L += ["", f"- Esfuerzo 2024 recalculado a mano Σ(alquiler·12·hogares)/Σ(renta·hogares) = **{manual:.2f} %** "
                  f"(JSON: {u['series']['esfuerzo_pct']['2024']}); media simple de cocientes = {simple:.2f} % "
                  "(no se usa).", ""]
    t = agregados_json["total"]
    L += ["## Total", "",
          f"- Esfuerzo 2024: {t['series']['esfuerzo_pct']['2024']} %; 2017: {t['series']['esfuerzo_pct']['2017']} % "
          f"(2017 con {t['cobertura'].get('esfuerzo_pct', {}).get('2017', t['n_municipios'])} municipios).",
          f"- Crecimiento del alquiler 2017-2024 (composición constante, "
          f"n={t['cobertura_cambios'].get('crec_alquiler_2017_2024', t['n_municipios'])}): "
          f"{t['cambios']['crec_alquiler_2017_2024']} %; renta: {t['cambios']['crec_renta_2017_2024']} %."]
    utils.escribir_informe("fase2_agregados", L)
    print(f"  panel {p.shape}, cambios {c.shape}, agregados {len(largo)} filas")
    print(f"  Total esfuerzo 2024 = {t['series']['esfuerzo_pct']['2024']} %, "
          f"crec alquiler 2017-2024 = {t['cambios']['crec_alquiler_2017_2024']} %")


if __name__ == "__main__":
    main()
