"""
99_export.py — Fase 8: escribe todos los JSON en web/public/data y valida su formato.

- Añade "generado" y "version" a cada archivo.
- Construye meta.json (años, marcas, parámetros, tipo de interés, diccionario de variables, metodología)
  y municipios.json (tabla de municipios).
- Escribe reports/memoria_metodologia.md con lo que la página de metodología no muestra
  (comprobaciones de los datos, huecos conocidos y notas), para la memoria del trabajo.
- Valida cada archivo con un esquema (jsonschema), comprueba que no hay NaN/Infinity ni códigos de
  municipio de 4 dígitos, y controla el tamaño total (~2 MB).
"""
import gzip
import json

import jsonschema

import config
import utils
from variables import VARIABLES

ARCHIVOS_MODULOS = [
    "series_municipios", "agregados", "asequibilidad", "comprar_alquilar", "tijera", "zona_tensionada",
    "correlaciones", "data_quality",
]
EXPORTADOS = ARCHIVOS_MODULOS
LIMITE_BYTES = 2 * 1024 * 1024

METODOLOGIA = {
    "m01": {"titulo": "Asequibilidad", "archivo": "asequibilidad.json",
            "pregunta": "¿Cuánto cuesta vivir aquí en relación con lo que se gana?"},
    "m02": {"titulo": "¿Comprar o alquilar?", "archivo": "comprar_alquilar.json",
            "pregunta": "¿Salía más barato al mes pagar una hipoteca o un alquiler, y cuántos ahorros hacían falta?"},
    "m03": {"titulo": "Tijera alquiler–renta", "archivo": "tijera.json",
            "pregunta": "¿Ha subido el alquiler más que los ingresos?"},
    "m04": {"titulo": "Simulador de zona tensionada", "archivo": "zona_tensionada.json",
            "pregunta": "Con el criterio de esfuerzo de la Ley 12/2023 (la vivienda cuesta más del 30 % de la renta "
                        "del hogar), ¿qué municipios lo habrían cumplido entre 2017 y 2024?"},
    "m05": {"titulo": "Relaciones entre variables", "archivo": "correlaciones.json",
            "pregunta": "¿Qué variables se mueven junto con el precio y el alquiler?"},
}

# --------------------------------------------------------------------------------------------
# Esquemas
# --------------------------------------------------------------------------------------------
COD_MUN = {"type": "string", "pattern": r"^\d{5}$"}
COD_2 = {"type": "string", "pattern": r"^\d{2}$"}
NUM = {"type": ["number", "null"]}
SERIE = {"type": "object", "propertyNames": {"pattern": r"^\d{4}$"}, "additionalProperties": NUM}
POR_MUN = lambda item: {"type": "object", "propertyNames": {"pattern": r"^\d{5}$"},  # noqa: E731
                        "additionalProperties": item, "minProperties": config.N_MUNICIPIOS_ESPERADO}
POR_COD2 = lambda item: {"type": "object", "propertyNames": {"pattern": r"^\d{2}$"},  # noqa: E731
                         "additionalProperties": item}
OBJ = {"type": "object"}


def esquema(requeridos: list, props: dict | None = None):
    return {"type": "object", "required": ["generado", "version"] + requeridos,
            "properties": {"generado": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
                           "version": {"type": "string"}, **(props or {})}}


UNIDAD_AGG = {"type": "object", "required": ["nombre", "n_municipios", "municipios", "series"],
              "properties": {"n_municipios": {"type": "integer"}, "municipios": {"type": "array", "items": COD_MUN},
                             "series": {"type": "object", "additionalProperties": SERIE}}}
ESQUEMAS = {
    "meta": esquema(["anios", "marcas", "parametros", "tipo_interes", "variables", "metodologia"],
                    {"tipo_interes": SERIE, "anios": {"type": "array", "items": {"type": "integer"}}}),
    "municipios": esquema(["municipios", "provincias", "ccaa"], {
        "municipios": POR_MUN({"type": "object", "required": ["municipio", "cod_provincia", "cod_ccaa"],
                               "properties": {"cod_municipio": COD_MUN, "cod_provincia": COD_2, "cod_ccaa": COD_2,
                                              "lat": NUM, "lon": NUM}}),
        "provincias": POR_COD2(OBJ), "ccaa": POR_COD2(OBJ)}),
    "series_municipios": esquema(["anios", "variables", "municipios", "cambios"], {
        "municipios": POR_MUN({"type": "object", "additionalProperties": SERIE}),
        "cambios": POR_MUN({"type": "object", "additionalProperties": NUM})}),
    "agregados": esquema(["total", "ccaa", "provincias"], {
        "total": UNIDAD_AGG, "ccaa": POR_COD2(UNIDAD_AGG), "provincias": POR_COD2(UNIDAD_AGG)}),
    "asequibilidad": esquema(["variables", "municipios"], {"municipios": POR_MUN(OBJ)}),
    "comprar_alquilar": esquema(["parametros", "tipo_interes", "resumen", "municipios", "agregados"], {
        "tipo_interes": SERIE,
        "municipios": POR_MUN({"type": "object", "properties": {"cuota": SERIE, "alquiler_mes": SERIE}})}),
    "tijera": esquema(["anio_base", "resumen", "municipios", "agregados"], {"municipios": POR_MUN(OBJ)}),
    "zona_tensionada": esquema(["umbral_esfuerzo_pct", "avisos", "por_anio", "resumen"], {
        "por_anio": POR_MUN(OBJ)}),
    "correlaciones": esquema(["variables", "pares", "puntos"], {
        "pares": {"type": "object", "required": ["niveles", "cambios", "parciales"],
                  "additionalProperties": {"type": "array", "items": {
                      "type": "object", "required": ["x", "y", "n", "pearson", "mecanica"]}}}}),
    "data_quality": esquema(["resumen", "comprobaciones", "municipios"]),
}


# --------------------------------------------------------------------------------------------
def escribir_memoria(meta, calidad):
    """Lo que la página de metodología ya no muestra, para la memoria del trabajo."""
    r = calidad["resumen"]
    L = ["# Metodología: comprobaciones, huecos conocidos y notas", "",
         "Texto retirado de la página de metodología de la web, para la memoria del trabajo. "
         "Se regenera en cada ejecución de `run_all.py`.", "",
         f"Datos generados el {utils.hoy()} · versión {config.VERSION}.", "",
         "## Comprobaciones de los datos", "",
         f"{r['filas']} filas, {r['variables']} variables; {r['celdas_nulas']} celdas vacías "
         f"({str(r['pct_celdas_nulas']).replace('.', ',')} %), todas en huecos conocidos de las fuentes.", "",
         "| | Comprobación | Detalle |", "|---|---|---|"]
    L += [f"| {'✓' if c['ok'] else '✗'} | {c['nombre']} | {c['detalle']} |" for c in calidad["comprobaciones"]]
    L += ["", "## Huecos conocidos", ""]
    L += [f"- {h['motivo']}" for h in calidad["huecos_conocidos"]]
    L += ["", "## Notas", ""]
    L += [f"- {n}" for n in calidad["notas"]]
    utils.escribir_informe("memoria_metodologia", L)


def construir_meta(fecha, calidad):
    refs_ruta = config.RESULTS / "_referencias.json"
    refs = json.loads(refs_ruta.read_text(encoding="utf-8")) if refs_ruta.exists() else {}
    return {
        "anios": config.ANIOS,
        "anios_ccaa": config.ANIOS_CCAA,
        "marcas": {
            "covid": [int(a) for a in fecha.loc[fecha["covid"], "periodo"] if a in config.ANIOS_CCAA],
            "ley_vivienda": [int(a) for a in fecha.loc[fecha["ley_vivienda"], "periodo"] if a in config.ANIOS_CCAA],
        },
        "textos_marcas": {
            "covid": "Periodo covid: 2019-2022.",
            "ley_vivienda": "Ley 12/2023 de vivienda: desde 2023.",
        },
        "parametros": {
            "financiacion": config.FINANCIACION, "gastos_compra": config.GASTOS_COMPRA,
            "plazo_anios": config.PLAZO_ANIOS, "plazos_web": config.PLAZOS_WEB,
            "superficie_tipo_m2": config.SUPERFICIE_TIPO_M2, "tasa_ahorro": config.TASA_AHORRO,
            "umbral_esfuerzo_ley": config.UMBRAL_ESFUERZO_LEY,
            "incluir_suministros": config.INCLUIR_SUMINISTROS, "ventana_5_anios": list(config.VENTANA_5_ANIOS),
        },
        "tipo_interes": {str(int(a)): utils.r(t, 3) for a, t in zip(fecha["periodo"], fecha["tipo_interes"])
                         if a in config.ANIOS},
        "variables": VARIABLES,
        "nomenclatura": {
            "crec_<x>_<A>_<B>": "crecimiento porcentual de x entre A y B: (x_B ÷ x_A − 1) × 100",
            "dif_<x>_<A>_<B>_pp": "diferencia en puntos: x_B − x_A",
            "brecha_alq_renta_<A>_<B>_pp": "crecimiento del alquiler − crecimiento de la renta (puntos)",
        },
        "agregacion": {
            "descripcion": "Los agregados de provincia, CCAA y total son la media de los municipios disponibles, "
                           "no de todo el territorio. Importes y precios por m²: ponderados por hogares; tasas "
                           "de población: ponderadas por población; cocientes: cociente de agregados; conteos: suma. "
                           "Crecimientos con composición constante.",
        },
        "metodologia": METODOLOGIA,
        "referencias": refs,
        "notas": calidad["notas"],
        "fuentes": config.FUENTES,
    }


def construir_municipios():
    mun = utils.municipios()
    dim_prov = utils.leer_parquet(config.CLEAN, "dim_provincia").set_index("cod_provincia")
    dim_ccaa = utils.leer_parquet(config.CLEAN, "dim_ccaa").set_index("cod_ccaa")
    out = {}
    for f in mun.to_dict("records"):
        out[f["cod_municipio"]] = {
            **{k: f[k] for k in ("cod_municipio", "municipio", "cod_provincia", "provincia", "cod_ccaa", "ccaa")},
            "regimen_foral": bool(f["regimen_foral"]), "lat": utils.r(f["lat"], 5), "lon": utils.r(f["lon"], 5),
        }
    n_prov = mun.groupby("cod_provincia").size()
    n_ccaa = mun.groupby("cod_ccaa").size()
    # Todas las provincias (también las que no tienen ningún municipio analizado: n_municipios = 0)
    provincias = {c: {"nombre": f["provincia"], "cod_ccaa": f["cod_ccaa"],
                      "n_municipios": int(n_prov.get(c, 0))} for c, f in dim_prov.sort_index().iterrows()}
    ccaa = {c: {"nombre": f["ccaa"], "regimen_foral": bool(f["regimen_foral"]),
                "n_municipios": int(n_ccaa.get(c, 0))} for c, f in dim_ccaa.iterrows()}
    return {"municipios": out, "provincias": provincias, "ccaa": ccaa}


def codigos_mal_formados(obj, prohibidos, ruta="$"):
    """Busca claves o cadenas iguales a un código de municipio sin ceros (p. ej. '1059')."""
    hallados = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in prohibidos:
                hallados.append(f"{ruta}.{k} (clave)")
            hallados += codigos_mal_formados(v, prohibidos, f"{ruta}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hallados += codigos_mal_formados(v, prohibidos, f"{ruta}[{i}]")
    elif isinstance(obj, str) and obj in prohibidos:
        hallados.append(ruta)
    return hallados


def main():
    print("== 99_export ==")
    config.WEB_DATA.mkdir(parents=True, exist_ok=True)
    resultados = {n: utils.leer_resultado(n) for n in ARCHIVOS_MODULOS}
    fecha = utils.fecha()
    resultados["meta"] = construir_meta(fecha, resultados["data_quality"])
    resultados["municipios"] = construir_municipios()
    escribir_memoria(resultados["meta"], resultados["data_quality"])
    for obsoleto in ("perfiles", "similares", "mercado_alquiler", "convergencia", "ccaa"):
        (config.WEB_DATA / f"{obsoleto}.json").unlink(missing_ok=True)   # de los módulos retirados

    cods = utils.municipios()["cod_municipio"]
    prohibidos = {str(int(c)) for c in cods if c.startswith("0")}
    assert not prohibidos & {str(a) for a in config.FECHA_PERIODOS}, "un código sin ceros coincide con un año"

    errores, tamanos, tamanos_gz = [], {}, {}
    for nombre in ["meta", "municipios"] + EXPORTADOS:
        doc = {"generado": utils.hoy(), "version": config.VERSION, **resultados[nombre]}
        try:
            texto = utils.a_json(doc)                      # allow_nan=False: falla con NaN / Infinity
        except ValueError as e:
            errores.append(f"{nombre}: {e}")
            continue
        doc = json.loads(texto)
        try:
            jsonschema.validate(doc, ESQUEMAS[nombre])
        except jsonschema.ValidationError as e:
            errores.append(f"{nombre}: esquema — {e.message} en {list(e.absolute_path)[:6]}")
        malos = codigos_mal_formados(doc, prohibidos)
        if malos:
            errores.append(f"{nombre}: códigos de municipio de 4 dígitos en {malos[:5]}")
        ruta = config.WEB_DATA / f"{nombre}.json"
        ruta.write_text(texto, encoding="utf-8")
        tamanos[nombre] = len(texto.encode("utf-8"))
        tamanos_gz[nombre] = len(gzip.compress(texto.encode("utf-8"), 9))

    total = sum(tamanos.values())
    total_gz = sum(tamanos_gz.values())
    L = ["# Exportación (fase 8)", "", f"- Destino: `{config.WEB_DATA}`",
         f"- Tamaño total: **{total / 1024:.0f} KB** (límite orientativo {LIMITE_BYTES / 1024:.0f} KB); "
         f"comprimido (gzip, como lo sirve Vercel): **{total_gz / 1024:.0f} KB**", "",
         "| archivo | KB | KB gzip |", "|---|---|---|"]
    L += [f"| {n}.json | {b / 1024:.1f} | {tamanos_gz[n] / 1024:.1f} |" for n, b in sorted(tamanos.items(), key=lambda x: -x[1])]
    L += ["", "## Validación", ""] + ([f"- ERROR {e}" for e in errores] or
                                     ["- Todos los JSON pasan su esquema; sin NaN/Infinity; sin códigos de 4 dígitos."])
    refs = resultados["meta"]["referencias"]
    L += ["", "## Referencias del SPECS", ""] + [utils.linea_referencia(e) for e in refs.values()]
    utils.escribir_informe("export", L)

    for n, b in sorted(tamanos.items(), key=lambda x: -x[1]):
        print(f"  {n + '.json':26s} {b / 1024:8.1f} KB")
    print(f"  TOTAL {total / 1024:.0f} KB ({total_gz / 1024:.0f} KB gzip); referencias OK: {sum(e['ok'] for e in refs.values())}/{len(refs)} "
          f"(con otra definición: {sum(e['ok'] and not e.get('definicion_specs', True) for e in refs.values())})")
    if total > LIMITE_BYTES:
        print(f"  AVISO: se supera el tamaño orientativo de {LIMITE_BYTES / 1024:.0f} KB")
    if errores:
        raise SystemExit("Errores de validación:\n  " + "\n  ".join(errores))
    print("  OK: exportación validada")


if __name__ == "__main__":
    main()
