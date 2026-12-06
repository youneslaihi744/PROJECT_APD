"""
M2. ¿Comprar o alquilar? — ¿salía más barato al mes pagar una hipoteca o un alquiler,
y cuántos ahorros hacían falta?

Vivienda tipo de SUPERFICIE_TIPO_M2 para que compra y alquiler se refieran al mismo tamaño.
tipo_interes viene de la tabla fecha.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402

AVISOS = [
    "La cuota no incluye IBI, comunidad ni seguros.",
    "Los precios son medios de transacción y el alquiler es el medio de los contratos: no se refieren "
    "a la misma vivienda.",
    f"Vivienda tipo de {config.SUPERFICIE_TIPO_M2} m², financiación del {int(config.FINANCIACION * 100)} %, "
    f"gastos de compra del {int(config.GASTOS_COMPRA * 100)} % y ahorro del {int(config.TASA_AHORRO * 100)} % "
    "de la renta.",
]
CAMPOS = {   # campo: decimales
    "precio_vivienda_tipo": 0, "alquiler_mes": 0, "prestamo": 0, "cuota": 0, "entrada": 0,
    "anios_ahorro_entrada": 1, "dif_cuota_alquiler": 0, "esfuerzo_compra_pct": 1,
}


def calcular(precio_m2, alquiler_anual_m2, renta, tipo_interes, plazo=config.PLAZO_ANIOS):
    """Fórmulas del SPECS (M2). Acepta escalares o arrays."""
    precio = np.asarray(precio_m2, float) * config.SUPERFICIE_TIPO_M2
    alquiler_mes = np.asarray(alquiler_anual_m2, float) / 12 * config.SUPERFICIE_TIPO_M2
    prestamo = precio * config.FINANCIACION
    cuota = utils.cuota_hipoteca(prestamo, tipo_interes, plazo)
    entrada = precio * (1 - config.FINANCIACION) + precio * config.GASTOS_COMPRA
    renta = np.asarray(renta, float)
    return {
        "precio_vivienda_tipo": precio,
        "alquiler_mes": alquiler_mes,
        "prestamo": prestamo,
        "cuota": cuota,
        "entrada": entrada,
        "anios_ahorro_entrada": entrada / (config.TASA_AHORRO * renta),
        "dif_cuota_alquiler": cuota - alquiler_mes,          # < 0 -> comprar sale más barato al mes
        "esfuerzo_compra_pct": cuota * 12 / renta * 100,
    }


def main():
    print("== M2 comprar o alquilar ==")
    p = utils.panel()
    tipos = utils.fecha().set_index("periodo")["tipo_interes"]
    p["tipo_interes"] = p["periodo"].map(tipos)
    res = calcular(p["precio_m2_vivienda"], p["alquiler_anual_m2_medio"], p["renta_media_anual_hogar"],
                   p["tipo_interes"])
    for k, v in res.items():
        p[k] = v
    p["compra_mas_barata"] = np.where(p["dif_cuota_alquiler"].notna(), p["dif_cuota_alquiler"] < 0, np.nan)

    municipios = {}
    for cod, g in p.groupby("cod_municipio"):
        gi = g.set_index("periodo")
        municipios[cod] = {campo: utils.serie(gi[campo], dec, config.ANIOS) for campo, dec in CAMPOS.items()}
        municipios[cod]["compra_mas_barata"] = {
            str(a): (None if pd.isna(x) else bool(x)) for a, x in gi["compra_mas_barata"].items()}

    resumen = {}
    for anio, g in p.groupby("periodo"):
        v = g["compra_mas_barata"].dropna()
        resumen[str(anio)] = {
            "tipo_interes": utils.r(tipos[anio], 3),
            "n": int(len(v)), "n_compra_mas_barata": int(v.sum()),
            "mediana_cuota": utils.r(g["cuota"].median(), 0),
            "mediana_alquiler_mes": utils.r(g["alquiler_mes"].median(), 0),
            "mediana_esfuerzo_compra_pct": utils.r(g["esfuerzo_compra_pct"].median(), 1),
            "mediana_anios_ahorro_entrada": utils.r(g["anios_ahorro_entrada"].median(), 1),
        }

    # Agregados: misma fórmula sobre precio/m², alquiler/m² y renta agregados (ponderados por hogares)
    largo = utils.leer_parquet(config.DERIVED, "agregados")
    sel = largo[largo["variable"].isin(["precio_m2_vivienda", "alquiler_anual_m2_medio", "renta_media_anual_hogar"])]
    ancho = sel.pivot_table(index=["nivel", "codigo", "periodo"], columns="variable", values="valor").reset_index()
    ancho["tipo_interes"] = ancho["periodo"].map(tipos)
    ra = calcular(ancho["precio_m2_vivienda"], ancho["alquiler_anual_m2_medio"],
                  ancho["renta_media_anual_hogar"], ancho["tipo_interes"])
    for k, v in ra.items():
        ancho[k] = v
    agregados = {"total": None, "ccaa": {}, "provincias": {}}
    for (nivel, cod), g in ancho.groupby(["nivel", "codigo"]):
        gi = g.set_index("periodo")
        bloque = {campo: utils.serie(gi[campo], dec, config.ANIOS) for campo, dec in CAMPOS.items()}
        if nivel == "total":
            agregados["total"] = bloque
        else:
            agregados[nivel][cod] = bloque

    utils.guardar_resultado("comprar_alquilar", {
        "parametros": {
            "financiacion": config.FINANCIACION, "gastos_compra": config.GASTOS_COMPRA,
            "plazo_anios": config.PLAZO_ANIOS, "plazos_web": config.PLAZOS_WEB,
            "superficie_tipo_m2": config.SUPERFICIE_TIPO_M2, "tasa_ahorro": config.TASA_AHORRO,
        },
        "tipo_interes": {str(a): utils.r(tipos[a], 3) for a in config.ANIOS},
        "formulas": {
            "precio_vivienda_tipo": "precio_m2_vivienda × superficie_tipo_m2",
            "alquiler_mes": "alquiler_anual_m2_medio ÷ 12 × superficie_tipo_m2",
            "prestamo": "precio_vivienda_tipo × financiacion",
            "cuota": "prestamo × i ÷ (1 − (1 + i)^−n), i = tipo_interes ÷ 100 ÷ 12, n = plazo_anios × 12",
            "entrada": "precio × (1 − financiacion) + precio × gastos_compra",
            "anios_ahorro_entrada": "entrada ÷ (tasa_ahorro × renta_media_anual_hogar)",
            "dif_cuota_alquiler": "cuota − alquiler_mes (< 0: comprar sale más barato al mes)",
            "esfuerzo_compra_pct": "cuota × 12 ÷ renta_media_anual_hogar × 100",
        },
        "avisos": AVISOS,
        "resumen": resumen,
        "municipios": municipios,
        "agregados": agregados,
    })

    # Informe
    nombres = utils.municipios().set_index("cod_municipio")["municipio"]
    L = ["# M2 — ¿Comprar o alquilar?", "", *[f"- {a}" for a in AVISOS], "",
         "## Resumen por año (municipios donde la cuota es menor que el alquiler)", ""]
    L += utils.tabla_md(pd.DataFrame([{"anio": a, **x} for a, x in resumen.items()]), dec=2)
    L += ["", "## Ejemplos 2024", ""]
    ej = p[(p["periodo"] == 2024) & p["cod_municipio"].isin(config.MUNICIPIOS_REVISION)].copy()
    ej["municipio"] = ej["cod_municipio"].map(nombres)
    L += utils.tabla_md(ej[["cod_municipio", "municipio", "precio_vivienda_tipo", "cuota", "alquiler_mes",
                            "dif_cuota_alquiler", "esfuerzo_compra_pct", "anios_ahorro_entrada"]], dec=1)
    utils.escribir_informe("m02_comprar_alquilar", L)
    print("  Municipios con cuota < alquiler: " + ", ".join(
        f"{a}: {x['n_compra_mas_barata']}/{x['n']}" for a, x in resumen.items()))


if __name__ == "__main__":
    main()
