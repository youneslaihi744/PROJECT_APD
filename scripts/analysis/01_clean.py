"""
01_clean.py — Fase 1: limpieza, validación y tabla de municipios -> data/clean/*.parquet

- Códigos como texto con ceros (municipio 5, provincia 2, CCAA 2).
- Tabla de municipios completa (municipio + provincia + CCAA + régimen foral + lat/lon).
- Nulos: se respetan (nunca 0) y se contrastan con los huecos conocidos.
- Los valores atípicos NO se tratan aquí (se tratan aparte, en los CSV de entrada).
- Escalas: esfuerzo y esfuerzo_q1 también en 0-100 (esfuerzo_pct, esfuerzo_q1_pct).
- Comprobaciones automáticas de SPECS 5.1 e informe reports/data_quality.md + data_quality.json.
"""
import numpy as np
import pandas as pd

import config
import utils
from variables import VARIABLES

VARS_PORCENTAJE = [v for v, m in VARIABLES.items() if m["unidad"] == "%"]


def codigos_texto(fact, fact_ccaa, dim_mun, dim_prov, dim_ccaa):
    fact["cod_municipio"] = fact["cod_municipio"].astype(int).map("{:05d}".format)
    fact_ccaa["cod_ccaa"] = fact_ccaa["cod_ccaa"].astype(int).map("{:02d}".format)
    dim_mun["cod_municipio"] = dim_mun["cod_municipio"].astype(int).map("{:05d}".format)
    dim_mun["cod_provincia"] = dim_mun["cod_provincia"].astype(int).map("{:02d}".format)
    dim_prov["cod_provincia"] = dim_prov["cod_provincia"].astype(int).map("{:02d}".format)
    dim_prov["cod_ccaa"] = dim_prov["cod_ccaa"].astype(int).map("{:02d}".format)
    dim_ccaa["cod_ccaa"] = dim_ccaa["cod_ccaa"].astype(int).map("{:02d}".format)


def tabla_municipios(fact, dim_mun, dim_prov, dim_ccaa):
    cods = sorted(fact["cod_municipio"].unique())
    t = (dim_mun[dim_mun["cod_municipio"].isin(cods)]
         .merge(dim_prov, on="cod_provincia", how="left")
         .merge(dim_ccaa[["cod_ccaa", "ccaa", "regimen_foral"]], on="cod_ccaa", how="left"))
    # Centroides desde las geometrías del IGN (es-atlas). Sin el archivo, lat/lon quedan null.
    if config.GEO_MUNICIPIOS.exists():
        cent = utils.centroides_topojson(config.GEO_MUNICIPIOS)
        t["lat"] = t["cod_municipio"].map(lambda c: cent.get(c, (np.nan, np.nan))[0])
        t["lon"] = t["cod_municipio"].map(lambda c: cent.get(c, (np.nan, np.nan))[1])
        faltan = t.loc[t["lat"].isna(), "cod_municipio"].tolist()
        if faltan:
            print(f"  AVISO: sin geometría para {faltan}")
    else:
        print(f"  AVISO: no está {config.GEO_MUNICIPIOS}; lat/lon quedan null")
        t["lat"] = np.nan
        t["lon"] = np.nan
    return t[["cod_municipio", "municipio", "cod_provincia", "provincia", "cod_ccaa", "ccaa",
              "regimen_foral", "lat", "lon"]].sort_values("cod_municipio").reset_index(drop=True)


def comprobacion(nombre, ok, detalle="", bloqueante=True):
    return {"nombre": nombre, "ok": bool(ok), "detalle": detalle, "bloqueante": bloqueante}


def comprobar_derivada(fact, nombre, calc, tol):
    real = fact[nombre]
    d = (calc - real).abs()
    validos = d.notna()
    fallos = int((d[validos] > tol).sum())
    return comprobacion(
        f"{nombre} ≈ fórmula (tolerancia {tol})", fallos == 0,
        f"n={int(validos.sum())}, diferencia máxima={d[validos].max():.4f}, fallos={fallos}")


def huecos_esperados(cods_todos):
    """Conjunto de (cod, var, anio) que deben ser nulos según config.HUECOS_CONOCIDOS."""
    esperado = {}
    for h in config.HUECOS_CONOCIDOS:
        cods = cods_todos if h["municipios"] == "todos" else h["municipios"]
        for c in cods:
            for v in h["variables"]:
                for a in h["anios"]:
                    esperado[(c, v, a)] = h["id"]
    return esperado


def main():
    print("== 01_clean ==")
    fact = utils.leer_parquet(config.RAW, "fact_vivienda")
    fact_ccaa = utils.leer_parquet(config.RAW, "fact_vivienda_ccaa")
    dim_mun = utils.leer_parquet(config.RAW, "dim_municipio")
    dim_prov = utils.leer_parquet(config.RAW, "dim_provincia")
    dim_ccaa = utils.leer_parquet(config.RAW, "dim_ccaa")
    fecha = utils.leer_parquet(config.RAW, "fecha")

    # Comprobaciones de integridad referencial con los códigos enteros de la BD
    checks = []
    fk_mun = set(fact["cod_municipio"]) <= set(dim_mun["cod_municipio"])
    checks.append(comprobacion("Todos los cod_municipio de fact_vivienda existen en dim_municipio", fk_mun))
    prov_fact = set(dim_mun.loc[dim_mun["cod_municipio"].isin(fact["cod_municipio"]), "cod_provincia"])
    checks.append(comprobacion("Todas sus provincias existen en dim_provincia",
                               prov_fact <= set(dim_prov["cod_provincia"])))
    checks.append(comprobacion("Todos los cod_ccaa de fact_vivienda_ccaa existen en dim_ccaa",
                               set(fact_ccaa["cod_ccaa"]) <= set(dim_ccaa["cod_ccaa"])))

    codigos_texto(fact, fact_ccaa, dim_mun, dim_prov, dim_ccaa)

    # --- Estructura -----------------------------------------------------------
    n_mun = fact["cod_municipio"].nunique()
    anios = sorted(fact["periodo"].unique())
    duplicados = int(fact.duplicated(["cod_municipio", "periodo"]).sum())
    completo = fact.groupby("cod_municipio")["periodo"].nunique().eq(len(config.ANIOS)).all()
    checks.insert(0, comprobacion(
        f"{config.N_MUNICIPIOS_ESPERADO} municipios × {len(config.ANIOS)} años, sin claves duplicadas",
        n_mun == config.N_MUNICIPIOS_ESPERADO and anios == config.ANIOS and duplicados == 0 and completo,
        f"{n_mun} municipios, años {anios[0]}-{anios[-1]}, {len(fact)} filas, {duplicados} duplicados"))
    checks.append(comprobacion(
        "fact_vivienda_ccaa sin claves duplicadas",
        not fact_ccaa.duplicated(["cod_ccaa", "periodo"]).any(),
        f"{fact_ccaa['cod_ccaa'].nunique()} CCAA × {fact_ccaa['periodo'].nunique()} años"))
    no_num = [c for c in fact.columns if c != "cod_municipio" and not pd.api.types.is_numeric_dtype(fact[c])]
    checks.append(comprobacion("Todas las columnas numéricas llegan como números", not no_num, str(no_num or "")))

    # --- Fórmulas de la BD (SPECS 5.1) --------------------------------------------
    T = config.TOLERANCIAS
    checks.append(comprobar_derivada(fact, "esfuerzo",
                                     fact.alquiler_mensual_medio * 12 / fact.renta_media_anual_hogar, T["esfuerzo"]))
    checks.append(comprobar_derivada(fact, "esfuerzo_q1",
                                     fact.alquiler_mensual_q1 * 12 / fact.renta_media_anual_hogar,
                                     T["esfuerzo_q1"]))
    checks.append(comprobar_derivada(fact, "anios_renta_compra",
                                     fact.precio_medio_vivienda / fact.renta_media_anual_hogar,
                                     T["anios_renta_compra"]))
    checks.append(comprobar_derivada(fact, "ratio_precio_alquiler",
                                     fact.precio_m2_vivienda / fact.alquiler_anual_m2_medio,
                                     T["ratio_precio_alquiler"]))
    r_ccaa = fact_ccaa.saldo_total.astype(float) / fact_ccaa.viviendas_terminadas.astype(float)
    d = (r_ccaa - fact_ccaa.ratio_saldo_viviendas).abs().dropna()
    checks.append(comprobacion(f"ratio_saldo_viviendas ≈ saldo_total / viviendas_terminadas "
                               f"(tolerancia {T['ratio_saldo_viviendas']})",
                               (d <= T["ratio_saldo_viviendas"]).all(), f"n={len(d)}, diferencia máxima={d.max():.4f}"))

    # --- Dispersión relativa: la BD la guarda redondeada a 0,1 -> versión recalculada
    for sufijo, q1, q3, med in [
        ("mensual", "alquiler_mensual_q1", "alquiler_mensual_q3", "alquiler_mensual_mediana"),
        ("anual_m2", "alquiler_anual_m2_q1", "alquiler_anual_m2_q3", "alquiler_anual_m2_mediana"),
    ]:
        col_bd = f"dispersion_{sufijo}_relativa"
        calc = (fact[q3] - fact[q1]) / fact[med]
        fact[f"{col_bd}_calc"] = calc
        dd = (calc - fact[col_bd]).abs().dropna()
        checks.append(comprobacion(
            f"{col_bd} (BD, redondeada a 0,1) ≈ (Q3 − Q1) ÷ mediana", dd.max() <= 0.06,
            f"diferencia máxima={dd.max():.3f}; se añade {col_bd}_calc sin redondear"))

    # --- Escalas ----------------------------------------------------------------------
    fact["esfuerzo_pct"] = fact["esfuerzo"] * 100
    fact["esfuerzo_q1_pct"] = fact["esfuerzo_q1"] * 100
    fuera = {v: float(fact[v].max()) for v in VARS_PORCENTAJE if v in fact and fact[v].max() > 100}
    escala_fraccion = {v: float(fact[v].max()) for v in VARS_PORCENTAJE
                       if v in fact and v not in ("pct_vivienda_turistica",) and fact[v].max() <= 1}
    checks.append(comprobacion("Porcentajes en escala 0-100", not fuera and not escala_fraccion,
                               f"fuera de rango: {fuera}; posibles fracciones: {escala_fraccion}"))

    # --- Nulos frente a huecos conocidos --------------------------------------------------
    cods = sorted(fact["cod_municipio"].unique())
    esperado = huecos_esperados(cods)
    columnas_bd = [c for c in utils.leer_parquet(config.RAW, "fact_vivienda").columns
                   if c not in ("cod_municipio", "periodo")]
    observado = set()
    for v in columnas_bd:
        for _, fila in fact.loc[fact[v].isna(), ["cod_municipio", "periodo"]].iterrows():
            observado.add((fila["cod_municipio"], v, int(fila["periodo"])))
    inesperados = sorted(observado - set(esperado))
    no_observados = sorted(set(esperado) - observado)
    checks.append(comprobacion(
        "Todos los nulos corresponden a huecos conocidos", not inesperados,
        f"{len(observado)} celdas nulas; inesperadas: {len(inesperados)}; "
        f"huecos documentados que sí tienen dato: {len(no_observados)}",
        bloqueante=False))   # aviso: un tratamiento de atípicos puede dejar nulos nuevos

    # --- Tabla de municipios ------------------------------------------------------------
    municipios = tabla_municipios(fact, dim_mun, dim_prov, dim_ccaa)
    assert len(municipios) == n_mun and municipios["provincia"].notna().all() and municipios["ccaa"].notna().all()

    # --- Guardar capa limpia ----------------------------------------------------------------
    utils.guardar_parquet(fact, config.CLEAN, "fact_vivienda")
    utils.guardar_parquet(fact_ccaa, config.CLEAN, "fact_vivienda_ccaa")
    utils.guardar_parquet(municipios, config.CLEAN, "municipios")
    utils.guardar_parquet(dim_prov, config.CLEAN, "dim_provincia")
    utils.guardar_parquet(dim_ccaa, config.CLEAN, "dim_ccaa")
    utils.guardar_parquet(fecha, config.CLEAN, "fecha")

    # --- data_quality.json ---------------------------------------------------------------------
    nombres = municipios.set_index("cod_municipio")["municipio"]
    motivo_hueco = {h["id"]: h["motivo"] for h in config.HUECOS_CONOCIDOS}
    globales = {h["id"] for h in config.HUECOS_CONOCIDOS if h["municipios"] == "todos"}

    nulos_var = {}
    for v in columnas_bd:
        n = fact[v].isna()
        if n.any():
            nulos_var[v] = {"total": int(n.sum()),
                            "por_anio": {str(a): int(x) for a, x in fact[n].groupby("periodo").size().items()}}

    por_mun = {c: {"sin_dato": {}} for c in cods}
    for (c, v, a) in sorted(observado):
        hid = esperado.get((c, v, a))
        if hid in globales:
            continue
        reg = por_mun[c]["sin_dato"].setdefault(v, {"anios": [], "motivo": motivo_hueco.get(hid, "Sin dato en la fuente")})
        reg["anios"].append(a)
    por_mun = {c: v for c, v in por_mun.items() if v["sin_dato"]}

    ccaa_nombres = dim_ccaa.set_index("cod_ccaa")["ccaa"]
    saldo_neg = fact_ccaa[fact_ccaa["saldo_total"].astype(float) <= 0]
    notas = [
        "Fuente: CSV procesados (los mismos que Pentaho carga en MySQL); columnas con el nombre del CSV (en minúsculas).",
        "El código INE 07026 es Eivissa (Palma es 07040): los huecos de mercado laboral 2017-2023 son de Eivissa. "
        "(La primera versión del SPECS lo atribuía a Palma; ya está corregido.)",
        "Los valores atípicos no se tratan en este pipeline: se corrigen aparte en los CSV de entrada.",
        "En la tabla fecha, covid = 2019-2022 (regla de cargar_fecha.ktr: periodo > 2018 y ≤ 2022).",
        "dispersion_*_relativa está redondeada a 0,1 en la BD; se añade la versión recalculada *_calc.",
        "lat/lon: centroide del polígono principal de cada municipio (IGN, es-atlas 0.6.0).",
        "Los agregados de provincia y CCAA son la media de los municipios disponibles (en muchas provincias "
        "solo está la capital), no de toda la provincia.",
    ]
    calidad = {
        "resumen": {
            "filas": len(fact), "municipios": n_mun, "anios": [int(a) for a in anios],
            "variables": len(columnas_bd), "celdas_nulas": len(observado),
            "pct_celdas_nulas": utils.r(len(observado) / (len(fact) * len(columnas_bd)) * 100, 2),
        },
        "comprobaciones": checks,
        "huecos_conocidos": [
            {**{k: h[k] for k in ("id", "variables", "anios", "motivo")}, "municipios": h["municipios"]}
            for h in config.HUECOS_CONOCIDOS
        ],
        "nulos_por_variable": nulos_var,
        "nulos_inesperados": [{"cod_municipio": c, "variable": v, "anio": a} for c, v, a in inesperados],
        "municipios": por_mun,
        "ccaa": {
            "avisos": [
                "salario_medio: sin dato en 2025 ni en Ceuta y Melilla.",
                "saldo_total y ratio_saldo_viviendas: solo 2021-2024.",
                "2021 tiene un saldo migratorio muy bajo en casi todas las CCAA.",
            ],
            "saldo_no_positivo": [{"cod_ccaa": s["cod_ccaa"], "ccaa": ccaa_nombres[s["cod_ccaa"]],
                                   "anio": int(s["periodo"]), "saldo_total": int(s["saldo_total"])}
                                  for _, s in saldo_neg.iterrows()],
        },
        "notas": notas,
    }
    utils.guardar_resultado("data_quality", calidad)

    # --- data_quality.md ----------------------------------------------------------------------
    L = ["# Calidad de datos (fase 1)", "",
         f"- Filas: **{len(fact)}** ({n_mun} municipios × {len(anios)} años, {anios[0]}-{anios[-1]})",
         f"- Celdas nulas: **{len(observado)}** ({calidad['resumen']['pct_celdas_nulas']} %)",
         "", "## Comprobaciones", ""]
    for c in checks:
        L.append(f"- [{'x' if c['ok'] else ' '}] {c['nombre']}" + (f" — {c['detalle']}" if c["detalle"] else ""))
    L += ["", "## Nulos por variable", "", "| variable | total | por año |", "|---|---|---|"]
    for v, x in nulos_var.items():
        L.append(f"| {v} | {x['total']} | {', '.join(f'{a}: {n}' for a, n in x['por_anio'].items())} |")
    L += ["", "## Huecos conocidos", ""]
    for h in config.HUECOS_CONOCIDOS:
        ms = h["municipios"] if h["municipios"] == "todos" else ", ".join(f"{c} {nombres.get(c, '?')}"
                                                                         for c in h["municipios"])
        L.append(f"- **{h['id']}** ({ms}; {h['anios'][0]}-{h['anios'][-1]}): {h['motivo']}")
    if inesperados:
        L += ["", "## Nulos inesperados", ""] + [f"- {c} {nombres[c]} · {v} · {a}" for c, v, a in inesperados]
    L += ["", "## CCAA", ""] + [f"- {a}" for a in calidad["ccaa"]["avisos"]]
    L += [f"- Saldo ≤ 0: {s['ccaa']} {s['anio']} ({s['saldo_total']})" for s in calidad["ccaa"]["saldo_no_positivo"]]
    L += ["", "## Notas", ""] + [f"- {n}" for n in notas]
    utils.escribir_informe("data_quality", L)

    for c in checks:
        print(f"  [{'OK' if c['ok'] else ('FALLO' if c['bloqueante'] else 'AVISO')}] {c['nombre']} {('— ' + c['detalle']) if c['detalle'] else ''}")
    fallos = [c["nombre"] for c in checks if not c["ok"] and c["bloqueante"]]
    if fallos:
        raise SystemExit(f"Comprobaciones fallidas: {fallos}")


if __name__ == "__main__":
    main()
