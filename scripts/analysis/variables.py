"""
variables.py — Diccionario de variables exportado en meta.json.

Para cada variable:
  etiqueta, unidad, descripcion, grupo,  (las fuentes van en config.FUENTES)
  mayor_es_peor  True / False / None (neutra)  -> orientación de la escala de color en la web
  derivada       calculada a partir de otras variables
  decimales      redondeo al exportar (SPECS 7.1: € sin decimales, % y ratios 1-2, índices 1)
  agregacion     cómo se agrega por provincia / CCAA / total (SPECS 5.2):
                   "hogares"   media ponderada por num_hogares
                   "poblacion" media ponderada por poblacion
                   "suma"      suma
                   "cociente"  cociente de agregados (fórmula en utils.COCIENTES)
                   None        no se agrega
"""

def _v(etiqueta, unidad, descripcion, grupo, decimales, agregacion,
       mayor_es_peor=None, derivada=False):
    return {
        "etiqueta": etiqueta,
        "unidad": unidad,
        "descripcion": descripcion,
        "grupo": grupo,
        "mayor_es_peor": mayor_es_peor,
        "derivada": derivada,
        "decimales": decimales,
        "agregacion": agregacion,
    }


VARIABLES = {
    # --- Hogares -----------------------------------------------------------
    "num_hogares": _v("Hogares", "hogares", "Número total de hogares", "hogares", 0, "suma"),
    "pct_hogares_unipersonales": _v(
        "Hogares unipersonales", "%", "Porcentaje de hogares de una sola persona", "hogares", 1, "hogares"),
    "pct_viviendas_vacias": _v(
        "Viviendas vacías", "%", "Porcentaje de viviendas vacías (solo censo 2021)", "hogares", 1, "hogares"),

    # --- Precio de compra ---------------------------------------------------
    "precio_medio_vivienda": _v(
        "Precio medio de la vivienda", "€", "Precio medio de compraventa de vivienda", "compra", 0, "hogares", True),
    "precio_medio_piso": _v(
        "Precio medio (piso)", "€", "Precio medio de compraventa de pisos", "compra", 0, "hogares", True),
    "precio_medio_unifamiliar": _v(
        "Precio medio (unifamiliar)", "€",
        "Precio medio de compraventa de unifamiliares (serie muy ruidosa: no usar en modelos)",
        "compra", 0, "hogares", True),
    "precio_m2_vivienda": _v(
        "Precio por m²", "€/m²", "Precio medio por metro cuadrado de la vivienda", "compra", 0, "hogares", True),
    "precio_m2_piso": _v("Precio por m² (piso)", "€/m²", "Precio medio por m² de pisos", "compra", 0, "hogares", True),
    "precio_m2_unifamiliar": _v(
        "Precio por m² (unifamiliar)", "€/m²", "Precio medio por m² de unifamiliares (serie ruidosa)",
        "compra", 0, "hogares", True),

    # --- Alquiler mensual ---------------------------------------------------
    "alquiler_mensual_medio": _v(
        "Alquiler mensual medio", "€/mes", "Alquiler medio de los contratos de vivienda", "alquiler", 0, "hogares", True),
    "alquiler_mensual_mediana": _v(
        "Alquiler mensual (mediana)", "€/mes", "Mediana del alquiler mensual", "alquiler", 0, "hogares", True),
    "alquiler_mensual_q1": _v(
        "Alquiler mensual barato (Q1)", "€/mes",
        "Primer cuartil del alquiler mensual: el 25 % de los contratos más baratos paga menos que esto",
        "alquiler", 0, "hogares", True),
    "alquiler_mensual_q3": _v(
        "Alquiler mensual caro (Q3)", "€/mes", "Tercer cuartil del alquiler mensual", "alquiler", 0, "hogares", True),

    # --- Alquiler anual por m² ---------------------------------------------
    "alquiler_anual_m2_medio": _v(
        "Alquiler anual por m²", "€/m² al año", "Alquiler anual medio por metro cuadrado", "alquiler", 1, "hogares", True),
    "alquiler_anual_m2_mediana": _v(
        "Alquiler anual por m² (mediana)", "€/m² al año", "Mediana del alquiler anual por m²", "alquiler", 1, "hogares", True),
    "alquiler_anual_m2_q1": _v(
        "Alquiler anual por m² (Q1)", "€/m² al año", "Primer cuartil del alquiler anual por m²", "alquiler", 1, "hogares", True),
    "alquiler_anual_m2_q3": _v(
        "Alquiler anual por m² (Q3)", "€/m² al año", "Tercer cuartil del alquiler anual por m²", "alquiler", 1, "hogares", True),
    "indice_ipva": _v(
        "Índice de precios de alquiler (IPVA)", "índice",
        "Índice de precios de vivienda en alquiler (base 100); solo se usa para crecimientos",
        "alquiler", 1, None, True),

    # --- Derivadas (BD) -----------------------------------------------------
    "rentabilidad_bruta_alquiler": _v(
        "Rentabilidad bruta del alquiler", "%", "Alquiler anual por m² ÷ precio por m² × 100",
        "derivadas", 2, "cociente", None, True),
    "ratio_precio_alquiler": _v(
        "Años de alquiler para pagar la vivienda", "años", "Precio por m² ÷ alquiler anual por m²",
        "derivadas", 2, "cociente", True, True),
    "dispersion_mensual": _v(
        "Dispersión del alquiler (Q3 − Q1)", "€/mes", "Rango intercuartílico del alquiler mensual",
        "derivadas", 0, "cociente", None, True),
    "dispersion_mensual_relativa": _v(
        "Dispersión relativa del alquiler (BD)", "ratio",
        "(Q3 − Q1) ÷ mediana del alquiler mensual, tal como está en la BD (redondeada a 0,1)",
        "derivadas", 1, "cociente", None, True),
    "dispersion_anual_m2": _v(
        "Dispersión del alquiler por m² (Q3 − Q1)", "€/m² al año", "Rango intercuartílico del alquiler anual por m²",
        "derivadas", 1, "cociente", None, True),
    "dispersion_anual_m2_relativa": _v(
        "Dispersión relativa del alquiler por m² (BD)", "ratio",
        "(Q3 − Q1) ÷ mediana del alquiler anual por m², tal como está en la BD (redondeada a 0,1)",
        "derivadas", 1, "cociente", None, True),
    "esfuerzo": _v(
        "Esfuerzo del alquiler (fracción)", "fracción", "Alquiler mensual medio × 12 ÷ renta media del hogar",
        "asequibilidad", 3, "cociente", True, True),
    "esfuerzo_q1": _v(
        "Esfuerzo del alquiler barato (fracción)", "fracción",
        "Alquiler barato (Q1) × 12 ÷ renta media del hogar", "asequibilidad", 3, "cociente", True, True),
    "anios_renta_compra": _v(
        "Años de renta íntegra para comprar la vivienda media", "años",
        "Precio medio de la vivienda ÷ renta media anual del hogar", "asequibilidad", 2, "cociente", True, True),

    # --- Socioeconómico -----------------------------------------------------
    "renta_media_anual_hogar": _v(
        "Renta media del hogar", "€/año", "Renta media anual por hogar", "socioeconomico", 0, "hogares", False),
    "tasa_desempleo": _v("Tasa de desempleo", "%", "Tasa de paro", "socioeconomico", 1, "poblacion", True),
    "tasa_actividad_economica": _v(
        "Tasa de actividad", "%", "Población activa sobre población en edad de trabajar",
        "socioeconomico", 1, "poblacion", False),
    "tasa_empleo": _v("Tasa de empleo", "%", "Población ocupada sobre población en edad de trabajar",
                      "socioeconomico", 1, "poblacion", False),

    # --- Demografía ----------------------------------------------------------
    "poblacion": _v("Población", "habitantes", "Población empadronada", "demografia", 0, "suma"),
    "personas_extranjeras": _v("Población extranjera", "habitantes", "Personas extranjeras empadronadas",
                               "demografia", 0, "suma"),
    "porcentaje_poblacion_extranjera": _v(
        "Población extranjera", "%", "Porcentaje de población extranjera", "demografia", 1, "cociente", None, False),

    # --- Otros ----------------------------------------------------------------
    "tasa_infracciones_penales": _v(
        "Infracciones penales", "por 1.000 hab.", "Tasa de infracciones penales", "otros", 1, "poblacion", True),
    "pct_vivienda_turistica": _v(
        "Viviendas turísticas", "%", "Porcentaje de viviendas de uso turístico (desde 2020)",
        "otros", 2, "hogares", None),
    "num_centros_sanitarios": _v("Centros sanitarios", "centros", "Número de centros sanitarios (hospitales)",
                                 "otros", 0, "suma"),

    # --- Derivadas en Python (02_base_metrics) -------------------------------
    "esfuerzo_pct": _v(
        "Esfuerzo del alquiler", "% de la renta", "Alquiler mensual medio × 12 ÷ renta media del hogar × 100",
        "asequibilidad", 1, "cociente", True, True),
    "esfuerzo_q1_pct": _v(
        "Alquiler barato frente a renta media", "% de la renta",
        "Alquiler barato (Q1) × 12 ÷ renta media del hogar × 100", "asequibilidad", 1, "cociente", True, True),
    "centros_por_100k_hab": _v(
        "Centros sanitarios por 100.000 hab.", "por 100.000 hab.", "num_centros_sanitarios ÷ poblacion × 100.000",
        "otros", 2, "cociente", False, True),
    "dispersion_mensual_relativa_calc": _v(
        "Dispersión relativa del alquiler", "ratio",
        "(Q3 − Q1) ÷ mediana del alquiler mensual, recalculada sin redondear",
        "derivadas", 3, "cociente", None, True),
    "dispersion_anual_m2_relativa_calc": _v(
        "Dispersión relativa del alquiler por m²", "ratio",
        "(Q3 − Q1) ÷ mediana del alquiler anual por m², recalculada sin redondear",
        "derivadas", 3, "cociente", None, True),
}

# Variables que se exportan en series_municipios.json / agregados.json (orden de la web)
VARIABLES_SERIES = list(VARIABLES.keys())

# Etiquetas de las variables de cambio y auxiliares (usadas en M5-M8)
ETIQUETAS_EXTRA = {
    "log_poblacion": "Población (log)",
    "log_renta": "Renta media del hogar (log)",
    "log_precio_m2": "Precio por m² (log)",
    "log_alquiler_m2": "Alquiler anual por m² (log)",
    "brecha_alq_renta_2017_2024_pp": "Brecha alquiler − renta 2017-2024 (puntos)",
    "brecha_alq_renta_2019_2024_pp": "Brecha alquiler − renta 2019-2024 (puntos)",
    "brecha_alq_renta_2021_2024_pp": "Brecha alquiler − renta 2021-2024 (puntos)",
}


def etiqueta(var: str) -> str:
    """Etiqueta legible para cualquier variable, incluidas las de cambio."""
    if var in VARIABLES:
        return VARIABLES[var]["etiqueta"]
    if var in ETIQUETAS_EXTRA:
        return ETIQUETAS_EXTRA[var]
    from config import CAMBIOS
    # alias más largos primero: "alquiler_m2" antes que "alquiler"
    for alias in sorted(CAMBIOS, key=len, reverse=True):
        base, tipo, _ = CAMBIOS[alias]
        for pref in (f"crec_{alias}_", f"dif_{alias}_"):
            resto = var[len(pref):].replace("_pp", "") if var.startswith(pref) else ""
            if resto.count("_") == 1 and resto.replace("_", "").isdigit():
                a, b = resto.split("_")
                txt = "Crecimiento" if tipo == "crec" else "Variación"
                unidad = "%" if tipo == "crec" else "puntos"
                return f"{txt} {VARIABLES[base]['etiqueta'].lower()} {a}-{b} ({unidad})"
    return var
