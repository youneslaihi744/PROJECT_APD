"""
99_export.py — Fase 8: escribe todos los JSON en web/public/data y valida su formato.

- Añade "generado" y "version" a cada archivo.
- Construye meta.json (años, marcas, parámetros, tipo de interés, diccionario de variables, metodología)
  y municipios.json (tabla de municipios). De M7 se exportan perfiles.json (si config.EXPORTAR_PERFILES)
  y similares.json.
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
    "correlaciones", "mercado_alquiler", "convergencia", "ccaa", "data_quality",
]
EXPORTADOS = ARCHIVOS_MODULOS + ["similares"] + (["perfiles"] if config.EXPORTAR_PERFILES else [])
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
    "m07": {"titulo": "Perfiles y municipios parecidos", "archivo": "perfiles.json, similares.json",
            "pregunta": "¿Qué tipo de municipio es y a cuáles se parece?"},
    "m09": {"titulo": "Dentro del mercado del alquiler", "archivo": "mercado_alquiler.json",
            "pregunta": "¿Se encarece más el alquiler barato o el caro?"},
    "m10": {"titulo": "Convergencia", "archivo": "convergencia.json",
            "pregunta": "¿Los municipios baratos se han encarecido más rápido que los caros?"},
    "m12": {"titulo": "Comunidades autónomas: construcción y población", "archivo": "ccaa.json",
            "pregunta": "¿Cuántas personas nuevas hay por cada vivienda que se construye?"},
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
    "similares": esquema(["variables", "municipios"], {
        "municipios": POR_MUN({"type": "array", "items": {"type": "object", "required": ["cod_municipio", "distancia"],
                                                          "properties": {"cod_municipio": COD_MUN}}})}),
    "perfiles": esquema(["k", "centroides", "asignacion", "silueta"], {
        "centroides": {"type": "array", "minItems": 2, "items": {"type": "object",
                                                                 "required": ["perfil", "nombre", "n", "valores_z"]}},
        "asignacion": POR_MUN({"type": "object", "required": ["perfil", "z"]})}),
    "mercado_alquiler": esquema(["resumen", "municipios"], {"municipios": POR_MUN(OBJ)}),
    "convergencia": esquema(["alquiler", "precio_m2"]),
    "ccaa": esquema(["anios", "ccaa", "referencia_personas_hogar"], {
        "ccaa": {"type": "object", "propertyNames": {"pattern": r"^\d{2}$"}, "minProperties": 19},
        "referencia_personas_hogar": SERIE}),
    "data_quality": esquema(["resumen", "comprobaciones", "municipios"]),
}


# --------------------------------------------------------------------------------------------
def construir_similares(perfiles):
    return {
        "anio": perfiles["anio"], "n": config.N_SIMILARES, "variables": perfiles["variables"],
        "etiquetas": perfiles["etiquetas"],
        "metodo": f"Los {config.N_SIMILARES} municipios más cercanos (distancia euclídea) en el espacio de las "
                  f"{len(perfiles['variables'])} variables estandarizadas (z) de {perfiles['anio']}. Los nulos se "
                  "imputan con la mediana de la CCAA (la nacional si la CCAA no tiene otro dato).",
        "imputados": {c: a["variables_imputadas"] for c, a in perfiles["asignacion"].items() if a["imputado"]},
        "municipios": perfiles["similares"],
    }


def nombres_perfiles(perfiles):
    """{perfil: nombre}; si falta un nombre en config.NOMBRES_PERFILES se usa "Perfil N" y se avisa."""
    out = {}
    for c in perfiles["centroides"]:
        nombre = config.NOMBRES_PERFILES.get(c["perfil"])
        if not nombre:
            print(f"  AVISO: el perfil {c['perfil']} no tiene nombre en config.NOMBRES_PERFILES")
        out[str(c["perfil"])] = nombre or f"Perfil {c['perfil']}"
    sobran = set(config.NOMBRES_PERFILES) - {c["perfil"] for c in perfiles["centroides"]}
    if sobran:
        print(f"  AVISO: config.NOMBRES_PERFILES tiene nombres para perfiles que ya no existen: {sorted(sobran)}")
    return out


def construir_perfiles(perfiles):
    """Versión para la web: sin la matriz del dendrograma ni los similares (van en similares.json)."""
    nombres = nombres_perfiles(perfiles)
    elegido = next(x for x in perfiles["seleccion_k"] if x["k"] == perfiles["k"])
    return {
        "anio": perfiles["anio"], "k": perfiles["k"], "variables": perfiles["variables"],
        "etiquetas": perfiles["etiquetas"], "estandarizacion": perfiles["estandarizacion"],
        "seleccion_k": perfiles["seleccion_k"], "criterio_k": perfiles["criterio_k"],
        "silueta": elegido["silueta"], "estabilidad_ari": elegido["estabilidad_ari"],
        "ari_kmeans_jerarquico": perfiles["ari_kmeans_jerarquico"],
        # los miembros de cada perfil salen de la asignación; z con 2 decimales (basta para el gráfico)
        "centroides": [{**{k: v for k, v in c.items() if k != "municipios"}, "nombre": nombres[str(c["perfil"])]}
                       for c in perfiles["centroides"]],
        "asignacion": {cod: {"perfil": a["perfil"], "z": {v: utils.r(z, 2) for v, z in a["z"].items()},
                             **({"variables_imputadas": a["variables_imputadas"]} if a["imputado"] else {})}
                       for cod, a in perfiles["asignacion"].items()},
        "metodo": f"k-means con k = {perfiles['k']} sobre {len(perfiles['variables'])} variables de {perfiles['anio']} "
                  f"estandarizadas (z: desviaciones típicas respecto a la media de los 102 municipios). "
                  f"k elegido por {perfiles['criterio_k']}. Perfiles numerados por precio por m² medio (1 = el más caro).",
    }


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


def construir_meta(fecha, calidad, perfiles):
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
            "n_similares": config.N_SIMILARES,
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
        "perfiles": nombres_perfiles(perfiles) if config.EXPORTAR_PERFILES else {},
    }


def construir_municipios(perfiles=None):
    mun = utils.municipios()
    dim_prov = utils.leer_parquet(config.CLEAN, "dim_provincia").set_index("cod_provincia")
    dim_ccaa = utils.leer_parquet(config.CLEAN, "dim_ccaa").set_index("cod_ccaa")
    out = {}
    for f in mun.to_dict("records"):
        out[f["cod_municipio"]] = {
            **{k: f[k] for k in ("cod_municipio", "municipio", "cod_provincia", "provincia", "cod_ccaa", "ccaa")},
            "regimen_foral": bool(f["regimen_foral"]), "lat": utils.r(f["lat"], 5), "lon": utils.r(f["lon"], 5),
        }
        if perfiles is not None:
            out[f["cod_municipio"]]["perfil"] = perfiles["asignacion"][f["cod_municipio"]]["perfil"]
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
    resultados = {n: utils.leer_resultado(n) for n in ARCHIVOS_MODULOS + ["perfiles"]}
    fecha = utils.fecha()
    resultados["meta"] = construir_meta(fecha, resultados["data_quality"], resultados["perfiles"])
    resultados["municipios"] = construir_municipios(resultados["perfiles"] if config.EXPORTAR_PERFILES else None)
    resultados["similares"] = construir_similares(resultados["perfiles"])
    if config.EXPORTAR_PERFILES:
        resultados["perfiles"] = construir_perfiles(resultados["perfiles"])
    escribir_memoria(resultados["meta"], resultados["data_quality"])
    obsoleto = config.WEB_DATA / "perfiles.json"
    if not config.EXPORTAR_PERFILES and obsoleto.exists():
        obsoleto.unlink()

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
