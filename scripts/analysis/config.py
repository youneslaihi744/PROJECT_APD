"""
config.py — Parámetros y supuestos del análisis (SPECS.md, sección 4).

Ningún módulo contiene parámetros "mágicos": todo supuesto vive aquí y se exporta
en meta.json para documentarlo en la página de metodología de la web.
"""
from pathlib import Path

VERSION = "1.0"

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
BASE = Path(__file__).resolve().parent            # analysis/
PROYECTO = BASE.parent                            # raíz del proyecto

# Fuente de datos: CSV procesados (los mismos que carga Pentaho en MySQL).
CSV_FACT_MUNICIPIO = PROYECTO / "processed_csv" / "fact_vivienda_municipio.csv"
CSV_FACT_CCAA = PROYECTO / "processed_csv" / "ccaa" / "fact_vivienda_caa.csv"
CSV_TERRITORIAL = PROYECTO / "tablas_referencia" / "referencia_territorial.csv"
CSV_REF_CCAA = PROYECTO / "tablas_referencia" / "referencia_ccaa.csv"
CSV_REF_PROVINCIAS = PROYECTO / "tablas_referencia" / "referencia_provincias.csv"
CSV_REF_MUNICIPIOS = PROYECTO / "tablas_referencia" / "referencia_municipios.csv"

DATA = BASE / "data"
RAW = DATA / "raw"
CLEAN = DATA / "clean"
DERIVED = DATA / "derived"
RESULTS = DATA / "results"
EXTERNAL = DATA / "external"
REPORTS = BASE / "reports"
WEB_DATA = PROYECTO / "web" / "public" / "data"

# Geometrías (es-atlas 0.6.0, IGN, códigos INE) y países vecinos (world-atlas 2.0.2, Natural Earth)
GEO = DATA / "geo"
GEO_MUNICIPIOS = GEO / "municipalities.json"
GEO_PAISES = GEO / "countries-50m.json"

# ---------------------------------------------------------------------------
# Periodos
# ---------------------------------------------------------------------------
ANIO_INICIO = 2017
ANIO_FIN = 2024
ANIOS = list(range(ANIO_INICIO, ANIO_FIN + 1))
VENTANA_5_ANIOS = (2019, 2024)       # crecimientos "recientes"

ANIO_INICIO_CCAA = 2010
ANIO_FIN_CCAA = 2024
ANIOS_CCAA = list(range(ANIO_INICIO_CCAA, ANIO_FIN_CCAA + 1))

N_MUNICIPIOS_ESPERADO = 102

# ---------------------------------------------------------------------------
# Dimensión fecha (réplica de la tabla `fecha`, transformación cargar_fecha.ktr)
#   covid        = periodo > 2018 AND periodo <= 2022   (tal como está en la BD)
#   ley_vivienda = periodo >= 2023
#   tipo_interes = media anual BdE BE_19_1.11, solo 2017-2024
# ---------------------------------------------------------------------------
FECHA_PERIODOS = list(range(2010, 2027))
TIPO_INTERES = {
    2017: 1.910, 2018: 1.921, 2019: 1.935, 2020: 1.727,
    2021: 1.503, 2022: 2.058, 2023: 3.987, 2024: 3.665,
}


def flag_covid(periodo: int) -> bool:
    return 2018 < periodo <= 2022


def flag_ley_vivienda(periodo: int) -> bool:
    return periodo >= 2023


# ---------------------------------------------------------------------------
# Hipoteca (M2)
# ---------------------------------------------------------------------------
FINANCIACION = 0.80                # % del precio que presta el banco
GASTOS_COMPRA = 0.10               # impuestos y gastos sobre el precio
PLAZO_ANIOS = 25                   # plazo fijo para comparar años entre sí
PLAZOS_WEB = [20, 25, 30]          # la web permite recalcular con estos plazos
SUPERFICIE_TIPO_M2 = 80            # vivienda tipo para comparar compra y alquiler
TASA_AHORRO = 0.20                 # parte de la renta que ahorra un hogar

# ---------------------------------------------------------------------------
# Zona tensionada (Ley 12/2023, art. 18, redacción de 2023) — M4
# ---------------------------------------------------------------------------
UMBRAL_ESFUERZO_LEY = 0.30
INCLUIR_SUMINISTROS = False        # el criterio de esfuerzo se calcula sin suministros (cota inferior)

# ---------------------------------------------------------------------------
# Clustering (M7)
# ---------------------------------------------------------------------------
K_RANGO = range(3, 8)
SEMILLA = 42
N_REMUESTREOS_ESTABILIDAD = 30     # remuestreos (80 %) para medir estabilidad
FRACCION_REMUESTREO = 0.80
UMBRAL_ESTABILIDAD_ARI = 0.75      # k candidato solo si su ARI medio supera esto
N_SIMILARES = 5
# Los perfiles se numeran por precio/m² medio (1 = el más caro). Si al volver a ejecutar cambia k o el
# contenido de los grupos, revisad los nombres con reports/m07_perfiles.md (99_export avisa si faltan).
NOMBRES_PERFILES: dict[int, str] = {
    1 : "Grandes áreas metropolitanas ricas",
    2 : "Costa mediterránea y turística en ebullición",
    3 : "Ciudades medias del interior, sur y noroeste"
}
EXPORTAR_PERFILES = True       # perfiles.json y perfil en municipios.json

# ---------------------------------------------------------------------------
# Fuentes de los datos (se muestran en la página de metodología)
# ---------------------------------------------------------------------------
FUENTES = [
    {"nombre": "Índice de Precios de Vivienda (IPV)", "organismo": "INE",
     "url": "https://www.ine.es/dyngs/INEbase/operacion.htm?c=Estadistica_C&cid=1254736152838&menu=ultiDatos&idp=1254735576757"},
    {"nombre": "Vivienda turística (estadística experimental)", "organismo": "INE",
     "url": "https://www.ine.es/experimental/viv_turistica/exp_viv_turistica_tablas.htm"},
    {"nombre": "Índice de Precios de Vivienda en Alquiler (IPVA, experimental)", "organismo": "INE",
     "url": "https://www.ine.es/experimental/ipva/experimental_precios_vivienda_alquiler.htm"},
    {"nombre": "Indicadores urbanos", "organismo": "INE",
     "url": "https://www.ine.es/dynt3/inebase/index.htm?padre=11586&capsel=11632"},
    {"nombre": "Saldos migratorios", "organismo": "INE",
     "url": "https://www.ine.es/dyngs/INEbase/operacion.htm?c=Estadistica_C&cid=1254736177098&menu=resultados&idp=1254735573002#_tabs-1254736195825"},
    {"nombre": "Encuesta de salarios", "organismo": "INE",
     "url": "https://www.ine.es/dyngs/INEbase/operacion.htm?c=Estadistica_C&cid=1254736177025&menu=resultados&idp=1254735976596"},
    {"nombre": "Estadística del mercado de alquiler (País Vasco)", "organismo": "Eustat / Gobierno Vasco",
     "url": "https://www.euskadi.eus/estadistica/tablas-estadisticas-de-la-estadistica-del-mercado-de-alquiler-emal-2016-2020-hasta-el-2-trimestre-de-2020/web01-s2ing/es/"},
    {"nombre": "Precios de la vivienda en alquiler (Navarra)", "organismo": "Nastat",
     "url": "https://nastat.navarra.es/es/tablas_powerbi/-/tag/precios-vivienda-alquiler"},
    {"nombre": "Vivienda libre: viviendas terminadas", "organismo": "Ministerio de Transportes",
     "url": "https://boletinestadistico.transportes.gob.es/2?nivel=2&orden=32000000"},
    {"nombre": "Parque de viviendas", "organismo": "Ministerio de Transportes",
     "url": "https://boletinestadistico.transportes.gob.es/2?nivel=2&orden=33000000"},
    {"nombre": "Hipotecas (tipo de interés)", "organismo": "Banco de España",
     "url": "https://www.bde.es/webbe/es/estadisticas/recursos/descargas-completas.html"},
]

# ---------------------------------------------------------------------------
# Calidad de datos (01_clean)
# ---------------------------------------------------------------------------
# Los valores atípicos se tratan fuera de este pipeline (en los CSV de entrada).
TOLERANCIAS = {
    "esfuerzo": 0.005,
    "esfuerzo_q1": 0.005,
    "anios_renta_compra": 0.05,
    "ratio_precio_alquiler": 0.05,
    "ratio_saldo_viviendas": 0.005,
}

# Huecos conocidos (SPECS 5.1.4). Se comprueba que los nulos observados coinciden.
# OJO: el SPECS cita "Palma (07026)", pero 07026 es Eivissa; Palma es 07040.
HUECOS_CONOCIDOS = [
    {
        "id": "pais_vasco_alquiler",
        "municipios": ["01059", "20045", "20069", "48020"],
        "variables": [
            "alquiler_mensual_mediana", "alquiler_mensual_q1", "alquiler_mensual_q3",
            "alquiler_anual_m2_mediana", "alquiler_anual_m2_q1", "alquiler_anual_m2_q3",
            "dispersion_mensual", "dispersion_mensual_relativa",
            "dispersion_anual_m2", "dispersion_anual_m2_relativa",
            "esfuerzo_q1", "indice_ipva",
        ],
        "anios": list(range(2017, 2025)),
        "motivo": "País Vasco (régimen foral): la fuente de alquiler no publica cuartiles, medianas ni IPVA.",
    },
    {
        "id": "pamplona_alquiler",
        "municipios": ["31201"],
        "variables": [
            "alquiler_mensual_medio", "alquiler_mensual_mediana", "alquiler_mensual_q1",
            "alquiler_mensual_q3", "alquiler_anual_m2_medio", "alquiler_anual_m2_mediana",
            "alquiler_anual_m2_q1", "alquiler_anual_m2_q3",
            "rentabilidad_bruta_alquiler", "ratio_precio_alquiler",
            "dispersion_mensual", "dispersion_mensual_relativa",
            "dispersion_anual_m2", "dispersion_anual_m2_relativa",
            "esfuerzo", "esfuerzo_q1",
        ],
        "anios": [2017, 2018, 2019, 2020],
        "motivo": "Navarra (régimen foral): sin datos de alquiler en 2017-2020.",
    },
    {
        "id": "pamplona_ipva",
        "municipios": ["31201"],
        "variables": ["indice_ipva"],
        "anios": list(range(2017, 2025)),
        "motivo": "Navarra (régimen foral): sin índice de precios de alquiler (IPVA).",
    },
    {
        "id": "pamplona_unifamiliar",
        "municipios": ["31201"],
        "variables": ["precio_medio_unifamiliar", "precio_m2_unifamiliar"],
        "anios": list(range(2017, 2024)),
        "motivo": "Sin precio de unifamiliares en 2017-2023.",
    },
    {
        "id": "cadiz_unifamiliar",
        "municipios": ["11012"],
        "variables": ["precio_medio_unifamiliar", "precio_m2_unifamiliar"],
        "anios": [2017],
        "motivo": "Sin precio de unifamiliares en 2017.",
    },
    {
        "id": "eivissa_mercado_laboral",
        "municipios": ["07026"],
        "variables": ["tasa_desempleo", "tasa_actividad_economica", "tasa_empleo"],
        "anios": list(range(2017, 2024)),
        "motivo": "Eivissa (07026): sin desempleo, actividad ni empleo en 2017-2023. "
                  "(El SPECS lo atribuye a Palma, pero el código 07026 es Eivissa.)",
    },
    {
        "id": "castello_infracciones",
        "municipios": ["12040"],
        "variables": ["tasa_infracciones_penales"],
        "anios": list(range(2017, 2023)),
        "motivo": "Castelló de la Plana: sin infracciones penales en 2017-2022.",
    },
    {
        "id": "vacias_solo_2021",
        "municipios": "todos",
        "variables": ["pct_viviendas_vacias"],
        "anios": [2017, 2018, 2019, 2020, 2022, 2023, 2024],
        "motivo": "Dato censal: solo existe en 2021.",
    },
    {
        "id": "turisticas_desde_2020",
        "municipios": "todos",
        "variables": ["pct_vivienda_turistica"],
        "anios": [2017, 2018, 2019],
        "motivo": "La estadística de vivienda turística empieza en 2020.",
    },
]

# ---------------------------------------------------------------------------
# Crecimientos que se precalculan (02_base_metrics)
#   crec_<alias>_<A>_<B>     = (X_B / X_A - 1) * 100          (en %)
#   dif_<alias>_<A>_<B>_pp   = X_B - X_A                       (en puntos)
# ---------------------------------------------------------------------------
VENTANAS = {
    "2017_2024": (2017, 2024),
    "2019_2024": (2019, 2024),
    "2021_2024": (2021, 2024),
}
CAMBIOS = {
    # alias: (variable, tipo, ventanas)
    "alquiler": ("alquiler_mensual_medio", "crec", ["2017_2024", "2019_2024", "2021_2024"]),
    "alquiler_m2": ("alquiler_anual_m2_medio", "crec", ["2017_2024", "2019_2024", "2021_2024"]),
    "precio_m2": ("precio_m2_vivienda", "crec", ["2017_2024", "2019_2024", "2021_2024"]),
    "precio": ("precio_medio_vivienda", "crec", ["2017_2024", "2019_2024", "2021_2024"]),
    "renta": ("renta_media_anual_hogar", "crec", ["2017_2024", "2019_2024", "2021_2024"]),
    "poblacion": ("poblacion", "crec", ["2017_2024", "2019_2024", "2021_2024"]),
    "hogares": ("num_hogares", "crec", ["2017_2024"]),
    "q1": ("alquiler_mensual_q1", "crec", ["2017_2024", "2021_2024"]),
    "q3": ("alquiler_mensual_q3", "crec", ["2017_2024", "2021_2024"]),
    "desempleo": ("tasa_desempleo", "dif", ["2017_2024", "2019_2024"]),
    "extranjeros": ("porcentaje_poblacion_extranjera", "dif", ["2017_2024"]),
    "unipersonales": ("pct_hogares_unipersonales", "dif", ["2017_2024"]),
    "esfuerzo": ("esfuerzo_pct", "dif", ["2017_2024", "2019_2024", "2021_2024"]),
    "turisticas": ("pct_vivienda_turistica", "dif", ["2020_2024"]),
}
VENTANAS_EXTRA = {"2020_2024": (2020, 2024)}   # turismo empieza en 2020
VENTANAS_BRECHA = ["2017_2024", "2019_2024", "2021_2024"]   # brecha alquiler-renta (M3, M8)

# ---------------------------------------------------------------------------
# M1. Asequibilidad
# ---------------------------------------------------------------------------
VARIABLES_ASEQUIBILIDAD = ["esfuerzo_pct", "esfuerzo_q1_pct", "anios_renta_compra"]

# ---------------------------------------------------------------------------
# M3. Tijera
# ---------------------------------------------------------------------------
ANIO_BASE_TIJERA = 2017
VARIABLES_TIJERA = [
    "alquiler_mensual_medio", "renta_media_anual_hogar",
    "precio_m2_vivienda", "alquiler_mensual_q1",
]

# ---------------------------------------------------------------------------
# M5. Correlaciones
# ---------------------------------------------------------------------------
ANIO_CORTE = 2024
CORR_NIVELES = [
    "precio_m2_vivienda", "alquiler_mensual_medio", "alquiler_anual_m2_medio",
    "renta_media_anual_hogar", "esfuerzo_pct", "anios_renta_compra",
    "rentabilidad_bruta_alquiler", "tasa_desempleo", "porcentaje_poblacion_extranjera",
    "pct_vivienda_turistica", "pct_hogares_unipersonales", "log_poblacion",
]
CORR_CAMBIOS = [
    "crec_precio_m2_2017_2024", "crec_alquiler_2017_2024", "crec_alquiler_m2_2017_2024",
    "crec_renta_2017_2024", "crec_poblacion_2017_2024", "dif_desempleo_2017_2024_pp",
    "dif_extranjeros_2017_2024_pp", "dif_unipersonales_2017_2024_pp",
    "dif_turisticas_2020_2024_pp", "dif_esfuerzo_2017_2024_pp",
]
# Parciales: niveles controlando por log(poblacion). Delitos y centros solo aquí y por habitante.
CORR_PARCIALES = [v for v in CORR_NIVELES if v != "log_poblacion"] + [
    "tasa_infracciones_penales", "centros_por_100k_hab",
]
CORR_CONTROL = "log_poblacion"

# Variables calculadas a partir de otras -> pares "mecánicos" (la web los atenúa).
# Regla: un par es mecánico si una variable es entrada de la otra, o si ambas son derivadas y
# comparten una entrada (p. ej. dos cocientes con la renta como denominador).
# precio_m2 y alquiler_m2 se cuentan como entradas porque el precio medio y el alquiler mensual
# son (aprox.) el valor por m² × superficie.
DERIVADAS_DE = {
    "esfuerzo_pct": ["alquiler_mensual_medio", "alquiler_anual_m2_medio", "renta_media_anual_hogar"],
    "esfuerzo_q1_pct": ["alquiler_mensual_q1", "renta_media_anual_hogar"],
    "anios_renta_compra": ["precio_medio_vivienda", "precio_m2_vivienda", "renta_media_anual_hogar"],
    "rentabilidad_bruta_alquiler": ["alquiler_anual_m2_medio", "precio_m2_vivienda", "ratio_precio_alquiler"],
    "ratio_precio_alquiler": ["precio_m2_vivienda", "alquiler_anual_m2_medio", "rentabilidad_bruta_alquiler"],
    "porcentaje_poblacion_extranjera": ["personas_extranjeras", "poblacion"],
    "centros_por_100k_hab": ["num_centros_sanitarios", "poblacion"],
    "tasa_empleo": ["tasa_desempleo", "tasa_actividad_economica"],
    "dif_esfuerzo_2017_2024_pp": ["crec_alquiler_2017_2024", "crec_renta_2017_2024"],
}

# ---------------------------------------------------------------------------
# M7. Variables de perfiles
# ---------------------------------------------------------------------------
PERFILES_VARIABLES = [
    "log_precio_m2", "log_alquiler_m2", "log_renta", "crec_alquiler_2017_2024",
    "crec_poblacion_2017_2024", "pct_vivienda_turistica",
    "porcentaje_poblacion_extranjera", "tasa_desempleo", "pct_hogares_unipersonales",
]

# ---------------------------------------------------------------------------
# M9-M10
# ---------------------------------------------------------------------------
CONVERGENCIA_VARIABLES = {"alquiler": "alquiler_mensual_medio", "precio_m2": "precio_m2_vivienda"}

# ---------------------------------------------------------------------------
# M12. CCAA
# ---------------------------------------------------------------------------
VENTANA_SALDO = (2021, 2024)
ANIO_BASE_CCAA = 2010

# ---------------------------------------------------------------------------
# Referencias ya observadas (SPECS sección 6) — se comprueban automáticamente
# ---------------------------------------------------------------------------
REFERENCIAS = {
    "m03_brecha_positiva_2017_2024": {"valor": 67, "n": 101, "tolerancia": 0},
    "m05_cambios_poblacion": {"valor": 0.62, "tolerancia": 0.01},
    "m05_cambios_renta": {"valor": 0.39, "tolerancia": 0.01},
    # Turismo: principal = NIVEL 2024 de vivienda turística frente al crecimiento del alquiler 2017-2024;
    # secundaria = su variación 2020-2024. Centros sanitarios: por 100.000 hab., parcial | log(población).
    "m05_turisticas_nivel": {"valor": 0.33, "tolerancia": 0.01},
    "m05_turisticas_variacion": {"valor": 0.13, "tolerancia": 0.01},
    "m05_parcial_alquiler_centros_hab": {"valor": -0.22, "tolerancia": 0.01},
    "m09_mediana_crec_q1": {"valor": 34, "tolerancia": 0.5},
    "m09_mediana_crec_q3": {"valor": 33, "tolerancia": 0.5},
    "m09_q1_crece_mas": {"valor": 54, "n": 97, "tolerancia": 0},
    "m10_convergencia_alquiler": {"valor": 0.02, "tolerancia": 0.01},
    "m12_personas_hogar_2024": {"valor": 2.54, "tolerancia": 0.005},
    "m12_acumulado_madrid": {"valor": 6.2, "tolerancia": 0.05},
    "m12_acumulado_asturias": {"valor": 5.3, "tolerancia": 0.05},
    "m12_acumulado_andalucia": {"valor": 3.7, "tolerancia": 0.05},
}
MUNICIPIOS_REVISION = ["28079", "49275", "46250"]   # Madrid, Zamora, Valencia

# Régimen foral (misma regla que cargar_dim_ccaa.ktr)
CCAA_FORALES = ["Navarra, Comunidad Foral de", "País Vasco"]
