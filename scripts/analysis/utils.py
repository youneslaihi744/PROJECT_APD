"""
utils.py — Funciones comunes del pipeline (E/S, redondeo, agregación, crecimientos).
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import config
from variables import VARIABLES

# La consola de Windows usa cp1252: forzar UTF-8 para poder imprimir tildes y "€".
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


# ---------------------------------------------------------------------------
# E/S
# ---------------------------------------------------------------------------
def asegurar_directorios() -> None:
    for d in (config.RAW, config.CLEAN, config.DERIVED, config.RESULTS,
              config.EXTERNAL, config.REPORTS, config.WEB_DATA):
        d.mkdir(parents=True, exist_ok=True)


def guardar_parquet(df: pd.DataFrame, capa: Path, nombre: str) -> Path:
    capa.mkdir(parents=True, exist_ok=True)
    ruta = capa / f"{nombre}.parquet"
    df.to_parquet(ruta, index=False)
    return ruta


def leer_parquet(capa: Path, nombre: str) -> pd.DataFrame:
    return pd.read_parquet(capa / f"{nombre}.parquet")


def a_json(obj, compacto: bool = True) -> str:
    """Serializa a JSON estricto (falla si queda algún NaN / Infinity)."""
    limpio = limpiar(obj)
    if compacto:
        return json.dumps(limpio, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return json.dumps(limpio, ensure_ascii=False, allow_nan=False, indent=2)


def guardar_resultado(nombre: str, obj) -> Path:
    """Resultado intermedio de un módulo (data/results/<nombre>.json)."""
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    ruta = config.RESULTS / f"{nombre}.json"
    ruta.write_text(a_json(obj, compacto=False), encoding="utf-8")
    return ruta


def leer_resultado(nombre: str):
    return json.loads((config.RESULTS / f"{nombre}.json").read_text(encoding="utf-8"))


def escribir_informe(nombre: str, lineas: list[str]) -> Path:
    config.REPORTS.mkdir(parents=True, exist_ok=True)
    ruta = config.REPORTS / f"{nombre}.md"
    cabecera = [f"<!-- generado {date.today().isoformat()} por el pipeline de análisis -->", ""]
    ruta.write_text("\n".join(cabecera + lineas) + "\n", encoding="utf-8")
    return ruta


# ---------------------------------------------------------------------------
# Limpieza y redondeo
# ---------------------------------------------------------------------------
def es_nulo(x) -> bool:
    if x is None:
        return True
    try:
        return bool(pd.isna(x)) or (isinstance(x, float) and math.isinf(x))
    except (TypeError, ValueError):
        return False


def limpiar(obj):
    """Convierte tipos numpy a nativos y NaN/inf a None, recursivamente."""
    if isinstance(obj, dict):
        return {str(k): limpiar(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [limpiar(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if (math.isnan(obj) or math.isinf(obj)) else float(obj)
    if obj is pd.NA or obj is pd.NaT:
        return None
    return obj


def r(x, dec: int):
    """Redondea; devuelve None si es nulo. dec=0 -> int."""
    if es_nulo(x):
        return None
    v = round(float(x), dec)
    if dec == 0:
        return int(v)
    return v


def dec_var(var: str, por_defecto: int = 2) -> int:
    return VARIABLES.get(var, {}).get("decimales", por_defecto)


def serie(valores: dict | pd.Series, dec: int, anios=None) -> dict:
    """{anio: valor} -> {"2017": valor redondeado}. Incluye los años pedidos (null si falta)."""
    if isinstance(valores, pd.Series):
        valores = valores.to_dict()
    anios = anios if anios is not None else sorted(valores)
    return {str(int(a)): r(valores.get(a, None), dec) for a in anios}


# ---------------------------------------------------------------------------
# Crecimientos (SPECS 6: nomenclatura)
# ---------------------------------------------------------------------------
def crec(a, b):
    """Crecimiento porcentual de a a b: (b / a - 1) * 100."""
    if es_nulo(a) or es_nulo(b) or a == 0:
        return np.nan
    return (b / a - 1.0) * 100.0


def dif(a, b):
    if es_nulo(a) or es_nulo(b):
        return np.nan
    return b - a


def nombre_cambio(alias: str, ventana: str, tipo: str) -> str:
    return f"crec_{alias}_{ventana}" if tipo == "crec" else f"dif_{alias}_{ventana}_pp"


# ---------------------------------------------------------------------------
# Agregación por provincia / CCAA / total (SPECS 5.2)
# Cada variable se agrega como Σnum / Σden sobre el MISMO conjunto de municipios
# (los que tienen numerador y denominador). Para "suma", Σnum.
# ---------------------------------------------------------------------------
def _h(d):
    return d["num_hogares"]


COCIENTES = {
    # var: (numerador(d), denominador(d), factor)
    "esfuerzo": (lambda d: d.alquiler_mensual_medio * 12 * _h(d), lambda d: d.renta_media_anual_hogar * _h(d), 1),
    "esfuerzo_pct": (lambda d: d.alquiler_mensual_medio * 12 * _h(d), lambda d: d.renta_media_anual_hogar * _h(d), 100),
    "esfuerzo_q1": (lambda d: d.alquiler_mensual_q1 * 12 * _h(d),
                    lambda d: d.renta_media_anual_hogar * _h(d), 1),
    "esfuerzo_q1_pct": (lambda d: d.alquiler_mensual_q1 * 12 * _h(d),
                        lambda d: d.renta_media_anual_hogar * _h(d), 100),
    "anios_renta_compra": (lambda d: d.precio_medio_vivienda * _h(d), lambda d: d.renta_media_anual_hogar * _h(d), 1),
    "rentabilidad_bruta_alquiler": (lambda d: d.alquiler_anual_m2_medio * _h(d), lambda d: d.precio_m2_vivienda * _h(d), 100),
    "ratio_precio_alquiler": (lambda d: d.precio_m2_vivienda * _h(d), lambda d: d.alquiler_anual_m2_medio * _h(d), 1),
    "dispersion_mensual": (
        lambda d: (d.alquiler_mensual_q3 - d.alquiler_mensual_q1) * _h(d), lambda d: _h(d), 1),
    "dispersion_mensual_relativa": (
        lambda d: (d.alquiler_mensual_q3 - d.alquiler_mensual_q1) * _h(d),
        lambda d: d.alquiler_mensual_mediana * _h(d), 1),
    "dispersion_mensual_relativa_calc": (
        lambda d: (d.alquiler_mensual_q3 - d.alquiler_mensual_q1) * _h(d),
        lambda d: d.alquiler_mensual_mediana * _h(d), 1),
    "dispersion_anual_m2": (
        lambda d: (d.alquiler_anual_m2_q3 - d.alquiler_anual_m2_q1) * _h(d), lambda d: _h(d), 1),
    "dispersion_anual_m2_relativa": (
        lambda d: (d.alquiler_anual_m2_q3 - d.alquiler_anual_m2_q1) * _h(d),
        lambda d: d.alquiler_anual_m2_mediana * _h(d), 1),
    "dispersion_anual_m2_relativa_calc": (
        lambda d: (d.alquiler_anual_m2_q3 - d.alquiler_anual_m2_q1) * _h(d),
        lambda d: d.alquiler_anual_m2_mediana * _h(d), 1),
    "porcentaje_poblacion_extranjera": (lambda d: d.personas_extranjeras, lambda d: d.poblacion, 100),
    "centros_por_100k_hab": (lambda d: d.num_centros_sanitarios, lambda d: d.poblacion, 100_000),
}


def componentes(d: pd.DataFrame, var: str):
    """Devuelve (num, den | None, factor, validos) para agregar `var` sobre las filas de d."""
    regla = VARIABLES[var]["agregacion"]
    if regla == "hogares":
        num, den, f = d[var] * _h(d), _h(d).astype(float), 1
    elif regla == "poblacion":
        num, den, f = d[var] * d["poblacion"], d["poblacion"].astype(float), 1
    elif regla == "suma":
        num, den, f = d[var].astype(float), None, 1
    elif regla == "cociente":
        fn, fd, f = COCIENTES[var]
        num, den = fn(d).astype(float), fd(d).astype(float)
    else:
        raise ValueError(f"{var}: no se agrega")
    validos = num.notna() if den is None else (num.notna() & den.notna() & (den != 0))
    return num, den, f, validos


def agregar(d: pd.DataFrame, var: str):
    """Agrega `var` sobre las filas de d (un año). Devuelve (valor, n_municipios_usados)."""
    num, den, f, ok = componentes(d, var)
    n = int(ok.sum())
    if n == 0:
        return np.nan, 0
    if den is None:
        return float(num[ok].sum()) * f, n
    return f * float(num[ok].sum()) / float(den[ok].sum()), n


def agregar_composicion_constante(panel_grupo: pd.DataFrame, var: str, a: int, b: int):
    """Agregados de `var` en los años a y b usando solo municipios con dato en ambos años.
    panel_grupo: filas del grupo (todas los años), con columnas cod_municipio y periodo.
    Devuelve (valor_a, valor_b, n)."""
    da = panel_grupo[panel_grupo["periodo"] == a].set_index("cod_municipio")
    db = panel_grupo[panel_grupo["periodo"] == b].set_index("cod_municipio")
    _, _, _, va = componentes(da, var)
    _, _, _, vb = componentes(db, var)
    comunes = va[va].index.intersection(vb[vb].index)
    if len(comunes) == 0:
        return np.nan, np.nan, 0
    xa, _ = agregar(da.loc[comunes], var)
    xb, _ = agregar(db.loc[comunes], var)
    return xa, xb, len(comunes)


# ---------------------------------------------------------------------------
# Hipoteca (M2, M4)
# ---------------------------------------------------------------------------
def cuota_hipoteca(prestamo, tipo_interes_pct, plazo_anios):
    """Cuota mensual del sistema francés. Acepta escalares o Series."""
    i = np.asarray(tipo_interes_pct, dtype=float) / 100.0 / 12.0
    n = plazo_anios * 12
    prestamo = np.asarray(prestamo, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        cuota = np.where(i > 0, prestamo * i / (1 - (1 + i) ** (-n)), prestamo / n)
    return cuota


# ---------------------------------------------------------------------------
# Referencias del SPECS (sección 6) -> data/results/_referencias.json
# ---------------------------------------------------------------------------
def registrar_referencia(clave: str, obtenido, detalle: str = "", definicion_specs: bool = True) -> dict:
    """definicion_specs=False: el valor solo se reproduce con una definición distinta a la del SPECS."""
    ref = config.REFERENCIAS[clave]
    esperado, tol = ref["valor"], ref["tolerancia"]
    ok = (not es_nulo(obtenido)) and abs(float(obtenido) - esperado) <= tol + 1e-9
    entrada = {"clave": clave, "esperado": esperado, "obtenido": limpiar(obtenido),
               "tolerancia": tol, "ok": bool(ok), "definicion_specs": definicion_specs, "detalle": detalle}
    if "n" in ref:
        entrada["n_esperado"] = ref["n"]
    ruta = config.RESULTS / "_referencias.json"
    datos = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    datos[clave] = entrada
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(limpiar(datos), ensure_ascii=False, indent=2), encoding="utf-8")
    return entrada


def linea_referencia(e: dict) -> str:
    marca = "OK" if e["ok"] else "NO COINCIDE"
    if e["ok"] and not e.get("definicion_specs", True):
        marca = "OK SOLO CON OTRA DEFINICIÓN"
    extra = f" — {e['detalle']}" if e.get("detalle") else ""
    return f"- **{e['clave']}**: obtenido {e['obtenido']} · esperado {e['esperado']} (±{e['tolerancia']}) → **{marca}**{extra}"


# ---------------------------------------------------------------------------
# Carga de capas limpias / derivadas
# ---------------------------------------------------------------------------
def municipios() -> pd.DataFrame:
    return leer_parquet(config.CLEAN, "municipios")


def panel() -> pd.DataFrame:
    return leer_parquet(config.DERIVED, "panel")


def cambios() -> pd.DataFrame:
    return leer_parquet(config.DERIVED, "cambios").set_index("cod_municipio")


def corte(anio: int) -> pd.DataFrame:
    p = panel()
    return p[p["periodo"] == anio].set_index("cod_municipio")


def fecha() -> pd.DataFrame:
    return leer_parquet(config.CLEAN, "fecha")


def tabla_md(df: pd.DataFrame, dec: int = 2) -> list[str]:
    """DataFrame -> líneas de tabla markdown (sin dependencia de tabulate)."""
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for fila in df.itertuples(index=False):
        celdas = []
        for v in fila:
            if isinstance(v, (float, np.floating)):
                celdas.append("—" if es_nulo(v) else f"{v:,.{dec}f}")
            else:
                celdas.append("—" if es_nulo(v) else str(v))
        out.append("| " + " | ".join(celdas) + " |")
    return out


def hoy() -> str:
    return date.today().isoformat()


# ---------------------------------------------------------------------------
# Geometrías (TopoJSON de es-atlas): centroides sin dependencias extra
# ---------------------------------------------------------------------------
def _arcos_topojson(topo: dict) -> list:
    """Decodifica los arcos (cuantizados y en deltas) a coordenadas lon/lat."""
    t = topo.get("transform")
    out = []
    for arco in topo["arcs"]:
        if t:
            x = y = 0
            pts = []
            for dx, dy in arco:
                x += dx
                y += dy
                pts.append((x * t["scale"][0] + t["translate"][0], y * t["scale"][1] + t["translate"][1]))
        else:
            pts = [tuple(p) for p in arco]
        out.append(pts)
    return out


def _anillo(arcos, indices):
    pts = []
    for i in indices:
        a = arcos[i] if i >= 0 else arcos[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def _area_centroide(anillo):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(anillo, anillo[1:] + anillo[:1]):
        f = x0 * y1 - x1 * y0
        a += f
        cx += (x0 + x1) * f
        cy += (y0 + y1) * f
    if abs(a) < 1e-15:
        return 0.0, anillo[0][0], anillo[0][1]
    return a / 2, cx / (3 * a), cy / (3 * a)


def centroides_topojson(ruta, objeto="municipalities") -> dict:
    """{id: (lat, lon)}: centroide del polígono (anillo exterior) de mayor área de cada geometría."""
    topo = json.loads(Path(ruta).read_text(encoding="utf-8"))
    arcos = _arcos_topojson(topo)
    out = {}
    for g in topo["objects"][objeto]["geometries"]:
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
        mejor = None
        for poly in polys:
            area, x, y = _area_centroide(_anillo(arcos, poly[0]))
            if mejor is None or abs(area) > mejor[0]:
                mejor = (abs(area), y, x)
        if mejor:
            out[str(g["id"])] = (mejor[1], mejor[2])
    return out
