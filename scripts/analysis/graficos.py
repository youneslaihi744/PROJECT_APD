"""
graficos.py — Gráficos y mapas de calor de los módulos de análisis.

Se ejecuta DESPUÉS de run_all.py: lee los JSON que deja en web/public/data (o, si no están,
en data/results) y guarda las figuras en analysis/figuras/.

    python graficos.py lista                                   # variables y gráficos disponibles
    python graficos.py mapa --variable esfuerzo_pct --nivel provincia --anio 2024
    python graficos.py serie --variable alquiler_mensual_medio --municipios Madrid Barcelona --total
    python graficos.py todo                                    # un juego de figuras para la memoria

La guía completa está en GRAFICOS.md.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import textwrap
import unicodedata
from functools import lru_cache
from pathlib import Path

import matplotlib

if "--mostrar" not in sys.argv:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.cm import ScalarMappable  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.colors import Normalize, TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Patch, PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from matplotlib.ticker import FuncFormatter, LogLocator  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from matplotlib.transforms import Bbox, offset_copy  # noqa: E402
from scipy import stats  # noqa: E402

import config  # noqa: E402
from variables import VARIABLES  # noqa: E402
from variables import etiqueta as etiqueta_var  # noqa: E402

# =========================================================================================
# Parámetros
# =========================================================================================
DIRS_DATOS = [Path(config.WEB_DATA), Path(config.RESULTS)]
SALIDA = Path(config.BASE) / "figuras"
GEO_ESPANA = [Path(config.GEO) / "municipios.json", Path(config.GEO) / "municipalities.json"]
GEO_PAISES = Path(config.GEO) / "countries-50m.json"
FUENTE = "Fuente: elaboración propia con datos de INE, Ministerio de Vivienda, Banco de España, EMAL y Nastat."

NIVELES = ["municipio", "provincia", "ccaa"]
PLURAL = {"provincia": "provincias", "ccaa": "ccaa"}
LAT0 = 40.0                         # latitud de referencia para la proporción del mapa
DESPL_CANARIAS = (5.0, 7.0)         # Canarias se dibuja desplazada (recuadro abajo a la izquierda)
VECINOS = {"620", "250", "020", "504", "012"}   # Portugal, Francia, Andorra, Marruecos, Argelia

PALETA = ["#2166ac", "#d6604d", "#1b7837", "#762a83", "#e08214", "#35978f", "#8c510a", "#c51b7d",
          "#4d4d4d", "#9970ab"]
COLOR_PERFIL = {1: "#2166ac", 2: "#e08214", 3: "#1b7837", 4: "#762a83", 5: "#c51b7d", 6: "#35978f", 7: "#8c510a"}
GRIS_SIN_DATO = "#e3e3e3"
MAR = "#f4f8fb"
TIERRA_VECINA = "#ececec"

plt.rcParams.update({
    "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e6e6e6",
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False, "axes.edgecolor": "#888888",
    "xtick.color": "#444444", "ytick.color": "#444444", "axes.labelcolor": "#333333",
})

# Variables propias de la tabla de CCAA (ccaa.json) y del módulo comprar/alquilar (comprar_alquilar.json)
#   clave: (etiqueta, unidad, decimales, mayor_es_peor, tipo)
CCAA_VARS = {
    "indice_ipv": ("Índice de precios de vivienda (IPV)", "índice", 1, True, "serie"),
    "salario_medio": ("Salario medio anual", "€", 0, False, "serie"),
    "viviendas_terminadas": ("Viviendas libres terminadas", "viviendas", 0, False, "serie"),
    "saldo_total": ("Saldo migratorio", "personas", 0, None, "serie"),
    "ratio_saldo_viviendas": ("Personas nuevas por vivienda terminada", "personas/vivienda", 2, True, "serie"),
    "ipv_base": ("IPV (año base = 100)", "índice", 1, True, "indice"),
    "salario_base": ("Salario medio (año base = 100)", "índice", 1, False, "indice"),
    "brecha_ipv_salario_pp": ("Brecha IPV − salario (año base = 100)", "puntos", 1, True, "brecha"),
    "acumulado": ("Personas nuevas por vivienda terminada (acumulado 2021-2024)", "personas/vivienda", 2, True,
                  "acumulado"),
}
CA_VARS = {
    "precio_vivienda_tipo": ("Precio de una vivienda de 80 m²", "€", 0, True),
    "alquiler_mes": ("Alquiler mensual de una vivienda de 80 m²", "€/mes", 0, True),
    "prestamo": ("Préstamo hipotecario", "€", 0, True),
    "cuota": ("Cuota mensual de la hipoteca", "€/mes", 0, True),
    "entrada": ("Entrada y gastos de compra", "€", 0, True),
    "anios_ahorro_entrada": ("Años de ahorro para la entrada", "años", 1, True),
    "dif_cuota_alquiler": ("Cuota de la hipoteca − alquiler", "€/mes", 0, None),
    "esfuerzo_compra_pct": ("Esfuerzo de compra (cuota ÷ renta)", "% de la renta", 1, True),
}
CATEGORIAS_ZONA = {True: ("Cumple el criterio de esfuerzo (≥ 30 %)", "#c0392b"),
                   False: ("No lo cumple", "#9ecae1")}


# =========================================================================================
# Utilidades
# =========================================================================================
def salir(msg: str):
    sys.exit(f"ERROR: {msg}")


@lru_cache(maxsize=None)
def J(nombre: str) -> dict:
    for d in DIRS_DATOS:
        ruta = d / f"{nombre}.json"
        if ruta.exists():
            return json.loads(ruta.read_text(encoding="utf-8"))
    salir(f"no encuentro {nombre}.json en {' ni en '.join(map(str, DIRS_DATOS))}. Ejecuta antes: python run_all.py")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def bonito(nombre: str) -> str:
    """'Madrid, Comunidad de' -> 'Comunidad de Madrid'; 'Palmas de Gran Canaria, Las' -> 'Las Palmas de Gran Canaria'."""
    if nombre and ", " in nombre:
        a, b = nombre.split(", ", 1)
        return f"{b} {a}"
    return nombre


def fmt(v, dec: int = 1) -> str:
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    s = f"{v:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_eje(v) -> str:
    """Número de eje con formato español y sin ceros sobrantes (20 -> '20', 2.5 -> '2,5')."""
    s = f"{v:,.2f}".rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".").replace("-", "−")


def formateador(_dec: int = 0):
    return FuncFormatter(lambda v, _: fmt_eje(v))


def es_num(v) -> bool:
    return v is not None and not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def corto(texto: str, n: int = 30) -> str:
    """Parte el texto en líneas de n caracteres como mucho (respeta los saltos de línea que ya tenga)."""
    return "\n".join("\n".join(textwrap.wrap(linea, n)) if len(linea) > n else linea
                     for linea in texto.split("\n"))


# =========================================================================================
# Territorios
# =========================================================================================
@lru_cache(maxsize=None)
def nombres(nivel: str) -> dict:
    m = J("municipios")
    if nivel == "municipio":
        return {c: v["municipio"] for c, v in m["municipios"].items()}
    if nivel == "provincia":
        return {c: v["nombre"] for c, v in m["provincias"].items()}
    if nivel == "ccaa":
        return {c: v["nombre"] for c, v in m["ccaa"].items()}
    return {"ES": "Total"}


def nombre_unidad(nivel: str, cod: str) -> str:
    if nivel == "total":
        return f"Total ({len(nombres('municipio'))} municipios)"
    return bonito(nombres(nivel).get(cod, cod))


def resolver(q: str, nivel: str) -> str:
    """Código INE o nombre (sin importar tildes ni mayúsculas) -> código."""
    ns = nombres(nivel)
    q = str(q).strip()
    if q.isdigit():
        c = q.zfill(5 if nivel == "municipio" else 2)
        if c in ns:
            return c
        salir(f"el código {c} no es un/a {nivel} del análisis. Mira: python graficos.py lista --nivel {nivel}")
    nq = _norm(q)
    exactos = [c for c, n in ns.items() if nq in (_norm(n), _norm(bonito(n)))]
    if len(exactos) == 1:
        return exactos[0]
    parciales = [c for c, n in ns.items() if nq in _norm(n)]
    if len(parciales) == 1 and not exactos:
        return parciales[0]
    candidatos = exactos or parciales
    if not candidatos:
        salir(f"no encuentro {nivel} '{q}'. Mira: python graficos.py lista --nivel {nivel}")
    salir(f"'{q}' es ambiguo ({nivel}): " + "; ".join(f"{c} {bonito(ns[c])}" for c in candidatos[:10]))


def unidades_de(a, por_defecto=None) -> list[tuple[str, str]]:
    us = []
    for arg, nivel in (("municipios", "municipio"), ("provincias", "provincia"), ("ccaa", "ccaa")):
        for q in getattr(a, arg, None) or []:
            if _norm(q) in ("todos", "todas"):
                us += [(nivel, c) for c in sorted(nombres(nivel))]
            else:
                us.append((nivel, resolver(q, nivel)))
    if getattr(a, "total", False):
        us.append(("total", "ES"))
    return us or list(por_defecto or [])


def sufijo(us, maximo: int = 6) -> str:
    """'_28079_08019' para el nombre del fichero (así dos territorios distintos no se pisan)."""
    cods = [c for _, c in us]
    if not cods:
        return ""
    return "_" + "_".join(cods[:maximo]) + (f"_y{len(cods) - maximo}mas" if len(cods) > maximo else "")


# =========================================================================================
# Variables y valores
# =========================================================================================
def info(var: str) -> dict:
    """Metadatos de una variable: etiqueta, unidad, decimales, de dónde se lee y en qué niveles existe."""
    todos = {"municipio", "provincia", "ccaa", "total"}
    if var.startswith("ccaa:"):
        k = var[5:]
        if k not in CCAA_VARS:
            salir(f"'{var}' no existe. Variables de CCAA: {', '.join('ccaa:' + x for x in CCAA_VARS)}")
        et, u, dec, peor, tipo = CCAA_VARS[k]
        if tipo == "indice" or tipo == "brecha":
            et = et.replace("año base", str(J("ccaa")["anio_base_indices"]))
        return dict(var=var, fuente="ccaa", clave=k, etiqueta=et, unidad=u, dec=dec, peor=peor,
                    anual=tipo != "acumulado", divergente=tipo == "brecha", categorica=False,
                    niveles={"ccaa"}, anios=J("ccaa")["anios"])
    if var.startswith("ca:"):
        k = var[3:]
        if k not in CA_VARS:
            salir(f"'{var}' no existe. Variables de comprar/alquilar: {', '.join('ca:' + x for x in CA_VARS)}")
        et, u, dec, peor = CA_VARS[k]
        return dict(var=var, fuente="ca", clave=k, etiqueta=et, unidad=u, dec=dec, peor=peor, anual=True,
                    divergente=k == "dif_cuota_alquiler", categorica=False, niveles=todos, anios=config.ANIOS)
    if var == "perfil":
        return dict(var=var, fuente="perfil", clave=var, etiqueta="Perfil de municipio (k-means)", unidad="",
                    dec=0, peor=None, anual=False, divergente=False, categorica=True, niveles={"municipio"},
                    anios=config.ANIOS)
    if var == "zona":
        return dict(var=var, fuente="zona", clave=var, etiqueta="Simulación de zona tensionada (criterio de esfuerzo)",
                    unidad="", dec=0, peor=None, anual=True, divergente=False, categorica=True,
                    niveles={"municipio"}, anios=config.ANIOS)
    if var in VARIABLES:
        v = VARIABLES[var]
        return dict(var=var, fuente="serie", clave=var, etiqueta=v["etiqueta"], unidad=v["unidad"],
                    dec=v["decimales"], peor=v["mayor_es_peor"], anual=True, divergente=False, categorica=False,
                    niveles=todos if v["agregacion"] else {"municipio"}, anios=config.ANIOS)
    m = re.match(r"^(crec|dif|brecha)_(.+?)_(\d{4})_(\d{4})(_pp)?$", var)
    if m and var in J("series_municipios")["cambios"][next(iter(J("series_municipios")["cambios"]))]:
        tipo, alias = m.group(1), m.group(2)
        peor = True if tipo == "brecha" else VARIABLES.get(config.CAMBIOS.get(alias, (None,))[0], {}).get("mayor_es_peor")
        et = re.sub(r"\s*\((%|puntos)\)$", "", etiqueta_var(var))
        return dict(var=var, fuente="cambio", clave=var, etiqueta=et,
                    unidad="%" if tipo == "crec" else "puntos", dec=1, peor=peor, anual=False, divergente=True,
                    categorica=False, niveles=todos, anios=config.ANIOS)
    salir(f"variable '{var}' desconocida. Mira las disponibles con: python graficos.py lista")


def comprobar_nivel(i: dict, nivel: str):
    if nivel not in i["niveles"]:
        salir(f"'{i['var']}' no existe a nivel {nivel}; niveles posibles: {', '.join(sorted(i['niveles']))}")


def serie(var: str, nivel: str, cod: str) -> dict[int, float]:
    """{año: valor} de una variable anual para una unidad."""
    i = info(var)
    comprobar_nivel(i, nivel)
    d = {}
    try:
        if i["fuente"] == "serie":
            if nivel == "municipio":
                d = J("series_municipios")["municipios"][cod][var]
            elif nivel == "total":
                d = J("agregados")["total"]["series"][var]
            else:
                d = J("agregados")[PLURAL[nivel]][cod]["series"][var]
        elif i["fuente"] == "ca":
            ca = J("comprar_alquilar")
            if nivel == "municipio":
                d = ca["municipios"][cod][i["clave"]]
            elif nivel == "total":
                d = ca["agregados"]["total"][i["clave"]]
            else:
                d = ca["agregados"][PLURAL[nivel]][cod][i["clave"]]
        elif i["fuente"] == "ccaa":
            u = J("ccaa")["ccaa"][cod]
            base = J("ccaa")["anio_base_indices"]
            k = i["clave"]
            if k in u["series"]:
                d = u["series"][k]
            elif k == "ipv_base":
                d = u[f"indices_base_{base}"]["indice_ipv"]
            elif k == "salario_base":
                d = u[f"indices_base_{base}"]["salario_medio"]
            elif k == "brecha_ipv_salario_pp":
                d = u["brecha_ipv_salario_pp"]
        elif i["fuente"] == "zona":
            d = {a: x["cumple_a"] for a, x in J("zona_tensionada")["por_anio"][cod].items()}
        else:
            salir(f"'{var}' no es una variable anual (no tiene serie por años)")
    except KeyError:
        d = {}
    return {int(a): v for a, v in (d or {}).items()}


def valores(var: str, nivel: str, anio: int | None = None) -> dict[str, object]:
    """{código: valor} de todas las unidades de un nivel (para mapas, rankings y dispersión)."""
    i = info(var)
    comprobar_nivel(i, nivel)
    cods = sorted(nombres(nivel))
    if i["anual"]:
        anio = anio or i["anios"][-1]
        if anio not in i["anios"]:
            salir(f"año {anio} fuera del rango de '{var}' ({i['anios'][0]}-{i['anios'][-1]})")
        return {c: serie(var, nivel, c).get(anio) for c in cods}
    if i["fuente"] == "cambio":
        if nivel == "municipio":
            cam = J("series_municipios")["cambios"]
            return {c: cam.get(c, {}).get(var) for c in cods}
        ag = J("agregados")[PLURAL[nivel]]
        return {c: ag.get(c, {}).get("cambios", {}).get(var) for c in cods}
    if i["fuente"] == "ccaa":                           # acumulado
        out = {}
        for c in cods:
            u = J("ccaa")["ccaa"].get(c, {})
            k = next((x for x in u if x.startswith("acumulado_")), None)
            out[c] = u[k]["ratio"] if k else None
        return out
    if i["fuente"] == "perfil":
        asig = J("perfiles")["asignacion"]
        return {c: asig.get(c, {}).get("perfil") for c in cods}
    salir(f"no sé calcular '{var}' a nivel {nivel}")


def nombres_perfiles() -> dict[int, str]:
    return {c["perfil"]: c.get("nombre") or f"Perfil {c['perfil']}" for c in J("perfiles")["centroides"]}


def texto_anio(i: dict, anio) -> str:
    if i["anual"]:
        return str(anio or i["anios"][-1])
    m = re.search(r"(\d{4})_(\d{4})", i["var"])
    return f"{m.group(1)}-{m.group(2)}" if m else ""


def unidad_txt(i: dict) -> str:
    return f" ({i['unidad']})" if i["unidad"] else ""


# =========================================================================================
# Figuras
# =========================================================================================
def figura(a, ancho: float, alto: float, nrows: int = 1, ncols: int = 1, **kw):
    fig, axes = plt.subplots(nrows, ncols, figsize=(a.ancho or ancho, a.alto or alto), layout="constrained", **kw)
    return fig, axes


def titular(fig, a, titulo: str, subtitulo: str | None = None, nota: str | None = None):
    """Título y subtítulo encima de la figura y notas + fuente debajo (fuera del área de los ejes)."""
    def desplazado(puntos):
        return offset_copy(fig.transFigure, fig=fig, y=puntos, units="points")

    ancho = fig.get_figwidth()          # pulgadas: cuántos caracteres caben por línea según el tamaño de letra
    y = 6
    if subtitulo:
        sub = corto(subtitulo, min(150, int(ancho * 12)))
        fig.text(0.01, 1, sub, ha="left", va="bottom", fontsize=9.5, color="#555555", transform=desplazado(y))
        y += 9.5 * 1.3 * (sub.count("\n") + 1) + 4
    fig.text(0.01, 1, corto(a.titulo or titulo, min(95, int(ancho * 8.3))), ha="left", va="bottom", fontsize=13,
             fontweight="bold", transform=desplazado(y))
    pie = [corto(x, min(170, int(ancho * 15))) for x in (nota, None if a.sin_fuente else FUENTE) if x]
    if pie:
        fig.text(0.01, 0, "\n".join(pie), ha="left", va="top", fontsize=7.8, color="#666666",
                 transform=desplazado(-6))


def etiquetar(ax, items, fontsize: float = 7.6, centrado: bool = False, color="#222222"):
    """Coloca etiquetas [(x, y, texto)] evitando que se pisen: prueba varias posiciones alrededor de cada
    punto y se queda con la primera libre (o con la que menos solapa)."""
    if not items:
        return
    fig = ax.figure
    fig.canvas.draw()
    fig.set_layout_engine("none")      # congela la posición de los ejes: si no, al guardar se mueven y las etiquetas se pisan
    r = fig.canvas.get_renderer()
    pos = [(0, 7, "center", "bottom"), (0, -7, "center", "top"), (7, 0, "left", "center"),
           (-7, 0, "right", "center"), (6, 6, "left", "bottom"), (-6, 6, "right", "bottom"),
           (6, -6, "left", "top"), (-6, -6, "right", "top"), (0, 20, "center", "bottom"),
           (0, -20, "center", "top"), (22, 0, "left", "center"), (-22, 0, "right", "center"),
           (18, 18, "left", "bottom"), (-18, 18, "right", "bottom"), (18, -18, "left", "top"),
           (-18, -18, "right", "top")]
    pos += [(int(36 * math.cos(t)), int(30 * math.sin(t)),
             "left" if math.cos(t) > 0.3 else "right" if math.cos(t) < -0.3 else "center",
             "bottom" if math.sin(t) > 0.3 else "top" if math.sin(t) < -0.3 else "center")
            for t in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
    if centrado:
        pos = [(0, 0, "center", "center")] + pos
    x0, x1 = sorted(ax.get_xlim())
    y0, y1 = sorted(ax.get_ylim())
    # los propios puntos también cuentan como ocupados (cajita de ±4 pt), para no tapar marcadores
    m = 4 * fig.dpi / 72
    ocupadas = []
    for x, y, _ in ([] if centrado else items):
        if es_num(x) and es_num(y) and x0 <= x <= x1 and y0 <= y <= y1:
            px, py = ax.transData.transform((x, y))
            ocupadas.append(Bbox.from_extents(px - m, py - m, px + m, py + m))
    for x, y, texto in sorted(items, key=lambda it: -it[1]):
        if not (es_num(x) and es_num(y) and x0 <= x <= x1 and y0 <= y <= y1):
            continue
        mejor = None
        for dx, dy, ha, va in pos:
            lejos = abs(dx) + abs(dy) > 16
            t = ax.annotate(texto, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va,
                            fontsize=fontsize, color=color, zorder=8,
                            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75),
                            arrowprops=dict(arrowstyle="-", lw=0.5, color="#777777", shrinkA=0, shrinkB=2)
                            if lejos else None)
            t.set_in_layout(False)
            t.update_positions(r)             # sin esto la caja se calcula en una posición que no es la real
            caja = Text.get_window_extent(t, r).expanded(1.04, 1.12)   # solo el texto, sin la línea guía
            fuera = not ax.get_window_extent(r).contains(caja.x0, caja.y0) or \
                not ax.get_window_extent(r).contains(caja.x1, caja.y1)
            choques = sum(caja.overlaps(o) for o in ocupadas) + (5 if fuera else 0)
            if mejor is None or choques < mejor[0]:
                if mejor is not None:
                    mejor[1].remove()
                mejor = (choques, t, caja)
            else:
                t.remove()
            if choques == 0:
                break
        ocupadas.append(mejor[2])


def punto_interior(path: MPath) -> tuple[float, float]:
    """Centroide del polígono más grande (para escribir el valor dentro de la región)."""
    mejor, area_max = None, -1.0
    for p in path.to_polygons():
        if len(p) < 3:
            continue
        x, y = p[:, 0], p[:, 1]
        cruz = x * np.roll(y, -1) - np.roll(x, -1) * y
        area = cruz.sum() / 2
        if abs(area) > area_max and area != 0:
            area_max = abs(area)
            mejor = ((x + np.roll(x, -1)) * cruz).sum() / (6 * area), ((y + np.roll(y, -1)) * cruz).sum() / (6 * area)
    return mejor if mejor else centro(path)


def limpiar_nombre(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s).strip("_")


def guardar(fig, a, nombre: str):
    carpeta = Path(a.salida) if a.salida else SALIDA
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{limpiar_nombre(a.nombre or nombre)}.{a.formato}"
    fig.savefig(ruta, dpi=a.dpi, bbox_inches="tight", facecolor="white")
    print(f"  guardado: {ruta}")
    if a.mostrar:
        plt.show()
    plt.close(fig)


def eje_anios(ax, anios):
    ax.set_xticks(list(anios))
    ax.set_xlim(min(anios) - 0.3, max(anios) + 0.3)
    ax.grid(axis="x", visible=False)


def marcas_temporales(ax):
    ax.axvspan(2019.5, 2022.5, color="#999999", alpha=0.10, lw=0)
    ax.axvline(2023, color="#999999", lw=0.8, ls="--")
    y = ax.get_ylim()[1]
    ax.text(2021, y, "covid", ha="center", va="top", fontsize=8, color="#777777")
    ax.text(2023.05, y, "Ley 12/2023", ha="left", va="top", fontsize=8, color="#777777")


def etiqueta_final(ax, xs, ys, texto, color):
    """Pone el nombre de la serie al final de la línea (en vez de leyenda)."""
    pares = [(x, y) for x, y in zip(xs, ys) if es_num(y)]
    if pares:
        x, y = pares[-1]
        ax.annotate(texto, (x, y), xytext=(5, 0), textcoords="offset points", va="center", fontsize=8.5,
                    color=color)


def grid_ejes(n: int, ncols: int = 3):
    ncols = min(ncols, n)
    return math.ceil(n / ncols), ncols


# =========================================================================================
# Geometría (TopoJSON, sin geopandas)
# =========================================================================================
@lru_cache(maxsize=None)
def _topo(ruta: str) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def _arcos(ruta: str) -> list:
    t = _topo(ruta)
    tr = t.get("transform")
    out = []
    for arco in t["arcs"]:
        a = np.asarray(arco, dtype=float)
        if tr:
            a = np.cumsum(a, axis=0) * tr["scale"] + tr["translate"]
        out.append(a)
    return out


def _anillo(arcos, indices) -> np.ndarray:
    partes = []
    for k, i in enumerate(indices):
        a = arcos[i] if i >= 0 else arcos[~i][::-1]
        partes.append(a if k == 0 else a[1:])
    return np.vstack(partes)


def _path(geom: dict, arcos, despl=None) -> MPath | None:
    if geom["type"] == "Polygon":
        polys = [geom["arcs"]]
    elif geom["type"] == "MultiPolygon":
        polys = geom["arcs"]
    else:
        return None
    verts, codes = [], []
    for poly in polys:
        for ring in poly:
            p = _anillo(arcos, ring)
            if despl is not None:
                p = p + despl
            verts += [p, p[:1]]
            codes += [MPath.MOVETO] + [MPath.LINETO] * (len(p) - 1) + [MPath.CLOSEPOLY]
    return MPath(np.vstack(verts), codes) if verts else None


def ruta_geo() -> Path:
    for r in GEO_ESPANA:
        if r.exists():
            return r
    salir(f"no encuentro las geometrías de España en {GEO_ESPANA[0]}")


def es_canarias(objeto: str, gid: str) -> bool:
    if objeto == "municipalities":
        return gid[:2] in ("35", "38")
    if objeto == "provinces":
        return gid in ("35", "38")
    return gid == "05"


@lru_cache(maxsize=None)
def formas(objeto: str, desplazar_canarias: bool = True) -> dict[str, MPath]:
    """{id INE: Path} de 'municipalities', 'provinces' o 'autonomous_regions'."""
    ruta = str(ruta_geo())
    arcos = _arcos(ruta)
    out = {}
    for g in _topo(ruta)["objects"][objeto]["geometries"]:
        gid = str(g.get("id"))
        d = np.array(DESPL_CANARIAS) if desplazar_canarias and es_canarias(objeto, gid) else None
        p = _path(g, arcos, d)
        if p is not None:
            out[gid] = p
    return out


def paises_vecinos(ax):
    if not GEO_PAISES.exists():
        return
    ruta = str(GEO_PAISES)
    arcos = _arcos(ruta)
    ps = []
    for g in _topo(ruta)["objects"]["countries"]["geometries"]:
        if str(g.get("id")) in VECINOS:
            p = _path(g, arcos)
            if p is not None:
                ps.append(PathPatch(p))
    ax.add_collection(PatchCollection(ps, facecolor=TIERRA_VECINA, edgecolor="#d0d0d0", linewidth=0.4, zorder=0))


def centro(path: MPath) -> tuple[float, float]:
    e = path.get_extents()
    return (e.x0 + e.x1) / 2, (e.y0 + e.y1) / 2


def coords_municipio(cod: str) -> tuple[float, float]:
    m = J("municipios")["municipios"].get(cod, {})
    lat, lon = m.get("lat"), m.get("lon")
    if es_num(lat) and es_num(lon):
        x, y = lon, lat
        if es_canarias("municipalities", cod):
            x, y = x + DESPL_CANARIAS[0], y + DESPL_CANARIAS[1]
        return x, y
    p = formas("municipalities").get(cod)
    return centro(p) if p is not None else (np.nan, np.nan)


def extension_zona(zona: str | None):
    """--zona '13', 'Cataluña', 'ccaa:13' o 'provincia:Barcelona' -> (x0, x1, y0, y1, provincias de la zona)."""
    if not zona:
        return None
    nivel = None
    if ":" in zona:
        nivel, zona = zona.split(":", 1)
        nivel = {"provincia": "provincia", "prov": "provincia", "ccaa": "ccaa"}.get(nivel)
        if nivel is None:
            salir("--zona: usa 'ccaa:<código o nombre>' o 'provincia:<código o nombre>'")
    if nivel is None:
        q = _norm(zona)
        en_ccaa = any(q in _norm(n) for n in nombres("ccaa").values())
        nivel = "ccaa" if en_ccaa else "provincia"
    cod = resolver(zona, nivel)
    if nivel == "ccaa":
        path = formas("autonomous_regions")[cod]
        provs = {c for c, p in J("municipios")["provincias"].items() if p["cod_ccaa"] == cod}
    else:
        path = formas("provinces")[cod]
        provs = {cod}
    e = path.get_extents()
    mx, my = (e.x1 - e.x0) * 0.08 + 0.05, (e.y1 - e.y0) * 0.08 + 0.05
    return e.x0 - mx, e.x1 + mx, e.y0 - my, e.y1 + my, provs, bonito(nombres(nivel)[cod])


def escala_color(vals, i, a):
    arr = np.array([v for v in vals if es_num(v)], dtype=float)
    if not len(arr):
        salir(f"'{i['var']}' no tiene datos para ese nivel/año")
    lo, hi = (np.percentile(arr, [2, 98]) if len(arr) >= 40 else (arr.min(), arr.max()))
    lo = a.vmin if a.vmin is not None else float(lo)
    hi = a.vmax if a.vmax is not None else float(hi)
    if hi <= lo:
        hi = lo + 1
    extend = {(False, False): "neither", (True, False): "min", (False, True): "max", (True, True): "both"}[
        (bool(arr.min() < lo), bool(arr.max() > hi))]
    if i["divergente"] and lo < 0 < hi:
        m = max(-lo, hi)
        norm = TwoSlopeNorm(vcenter=0, vmin=-m, vmax=m)
        cmap = a.cmap or ("RdBu" if i["peor"] is False else "RdBu_r")
    else:
        norm = Normalize(lo, hi)
        cmap = a.cmap or {True: "YlOrRd", False: "YlGnBu", None: "viridis"}[i["peor"]]
    return norm, plt.get_cmap(cmap), extend


# =========================================================================================
# 1. Mapa de calor
# =========================================================================================
def g_mapa(a):
    i = info(a.variable)
    nivel = a.nivel
    comprobar_nivel(i, nivel)
    anio = (a.anio or i["anios"][-1]) if i["anual"] else None
    vals = valores(a.variable, nivel, anio)
    zona = extension_zona(a.zona)

    # Alto de la figura según la forma de lo que se dibuja (así no quedan bandas blancas)
    x0_, x1_, y0_, y1_ = zona[:4] if zona else (-13.8, 4.7, 34.3, 44.1)
    proporcion = (y1_ - y0_) / ((x1_ - x0_) * math.cos(math.radians(LAT0)))
    extra = 0.9 if i["categorica"] else 1.6           # sitio para la barra de color
    fig, ax = figura(a, 10, min(12.0, max(4.5, 9.2 * proporcion + extra)))
    ax.set_facecolor(MAR)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([])
    paises_vecinos(ax)

    # Colores: categóricos (perfil, zona) o continuos
    leyenda = []
    if i["categorica"]:
        if i["var"] == "perfil":
            nps = nombres_perfiles()
            cats = {p: (f"{p} · {n}", COLOR_PERFIL.get(p, "#777777")) for p, n in sorted(nps.items())}
        else:
            cats = CATEGORIAS_ZONA

        def color(v):
            return cats[v][1]

        tiene = lambda v: v in cats  # noqa: E731
        leyenda = [Patch(facecolor=c, edgecolor="#555555", label=t) for _, (t, c) in cats.items()]
        norm = cmap = None
    else:
        norm, cmap, extend = escala_color(vals.values(), i, a)

        def color(v):
            return cmap(norm(v))

        tiene = es_num

    # Capa base y capa de datos
    objeto = {"provincia": "provinces", "ccaa": "autonomous_regions"}.get(nivel)
    if objeto:
        con, sin, cols = [], [], []
        for gid, p in formas(objeto).items():
            v = vals.get(gid)
            if tiene(v):
                con.append(PathPatch(p))
                cols.append(color(v))
            else:
                sin.append(PathPatch(p))
        ax.add_collection(PatchCollection(sin, facecolor=GRIS_SIN_DATO, edgecolor="white", hatch="////",
                                          linewidth=0.4, zorder=1))
        ax.add_collection(PatchCollection(con, facecolor=cols, edgecolor="white", linewidth=0.5, zorder=2))
        if sin:
            leyenda.append(Patch(facecolor=GRIS_SIN_DATO, hatch="////", edgecolor="white", label="Sin datos"))
    else:
        base = [PathPatch(p) for p in formas("provinces").values()]
        ax.add_collection(PatchCollection(base, facecolor="#f7f7f7", edgecolor="#c8c8c8", linewidth=0.4, zorder=1))
        if zona:
            fondo = [PathPatch(p) for c, p in formas("municipalities").items() if c[:2] in zona[4]]
            ax.add_collection(PatchCollection(fondo, facecolor="none", edgecolor="#dddddd", linewidth=0.25, zorder=1.5))
        estilo = a.estilo or "ambos"
        mun = formas("municipalities")
        if estilo in ("poligonos", "ambos"):
            ps, cols = [], []
            for c, v in vals.items():
                if tiene(v) and c in mun:
                    ps.append(PathPatch(mun[c]))
                    cols.append(color(v))
            ax.add_collection(PatchCollection(ps, facecolor=cols, edgecolor="#555555", linewidth=0.3, zorder=3))
        if estilo in ("puntos", "ambos"):
            xs, ys, cs, nulos = [], [], [], []
            for c, v in vals.items():
                x, y = coords_municipio(c)
                if tiene(v):
                    xs.append(x)
                    ys.append(y)
                    cs.append(color(v))
                else:
                    nulos.append((x, y))
            tam = (a.tam_punto or (70 if zona else 34))
            ax.scatter(xs, ys, s=tam, c=cs, edgecolors="#333333", linewidths=0.5, zorder=4)
            if nulos:
                nx, ny = zip(*nulos)
                ax.scatter(nx, ny, s=tam, facecolors="white", edgecolors="#888888", linewidths=0.6, zorder=4)
                leyenda.append(plt.Line2D([], [], marker="o", ls="", markerfacecolor="white",
                                          markeredgecolor="#888888", label="Sin datos"))
    # Límites de CCAA por encima
    lim = [PathPatch(p) for p in formas("autonomous_regions").values()]
    ax.add_collection(PatchCollection(lim, facecolor="none", edgecolor="#6f6f6f", linewidth=0.6, zorder=5))

    # Encuadre
    if zona:
        ax.set_xlim(zona[0], zona[1])
        ax.set_ylim(zona[2], zona[3])
    else:
        ax.set_xlim(-13.8, 4.7)
        ax.set_ylim(34.3, 44.1)
        x0 = -18.3 + DESPL_CANARIAS[0]
        y0 = 27.5 + DESPL_CANARIAS[1]
        ax.add_patch(Rectangle((x0, y0), 5.1, 2.1, fill=False, edgecolor="#888888", lw=0.7, zorder=6))
    ax.set_aspect(1 / math.cos(math.radians(LAT0)))

    # Leyenda / barra de color
    if norm is not None:
        cb = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=ax, orientation="horizontal", fraction=0.035,
                          pad=0.02, shrink=0.55, extend=extend)
        cb.set_label(f"{i['etiqueta']}{unidad_txt(i)}", fontsize=9)
        cb.ax.xaxis.set_major_formatter(formateador())
        cb.outline.set_visible(False)
    if leyenda:
        ax.legend(handles=leyenda, loc="lower right", fontsize=8.5, frameon=True, facecolor="white",
                  edgecolor="#cccccc")

    # Etiquetas de valor (con nombre si hay zoom o --etiquetas todo)
    if a.etiquetas:
        def texto(v):
            if i["var"] == "perfil":
                return str(v)
            if i["var"] == "zona":
                return "sí" if v is True else "no"
            return fmt(v, i["dec"])

        con_nombre = bool(zona) or a.etiquetas == "todo"
        items = []
        if objeto:
            fs = formas(objeto)
            for c, v in vals.items():
                if c in fs and tiene(v):
                    x, y = punto_interior(fs[c])
                    t = texto(v)
                    items.append((x, y, f"{bonito(nombres(nivel)[c])}\n{t}" if con_nombre else t))
        else:
            for c, v in vals.items():
                if tiene(v) and (not zona or c[:2] in zona[4]):
                    x, y = coords_municipio(c)
                    t = texto(v)
                    items.append((x, y, f"{bonito(nombres('municipio')[c])} {t}" if con_nombre else t))
        etiquetar(ax, items, fontsize=7.2 if zona else 6.8, centrado=bool(objeto))

    nivel_txt = {"municipio": f"{len(nombres('municipio'))} municipios", "provincia": "provincias",
                 "ccaa": "comunidades autónomas"}[nivel]
    sub = [nivel_txt, texto_anio(i, anio)]
    if zona:
        sub.append(zona[5])
    nota = None
    if nivel in ("provincia", "ccaa") and i["fuente"] in ("serie", "ca", "cambio"):
        nota = ("Provincias y CCAA: valor agregado de los municipios analizados de cada territorio "
                "(en muchas provincias solo la capital), no de todo el territorio.")
    if not zona:
        nota = (nota + " " if nota else "") + "Canarias, desplazada en el recuadro."
    titular(fig, a, i["etiqueta"], " · ".join(s for s in sub if s), nota)
    guardar(fig, a, f"mapa_{a.variable}_{nivel}_{texto_anio(i, anio)}" + (f"_{_norm(zona[5])}" if zona else ""))


# =========================================================================================
# 2. Evolución temporal
# =========================================================================================
def g_serie(a):
    i = info(a.variable)
    if not i["anual"]:
        salir(f"'{a.variable}' no tiene evolución por años (es un cambio entre dos años): usa 'mapa' o 'ranking'")
    defecto = [("ccaa", c) for c in sorted(nombres("ccaa"))] if i["fuente"] == "ccaa" else [("total", "ES")]
    us = unidades_de(a, defecto)
    fig, ax = figura(a, 9.5, 5.5)
    n = len(us)
    for k, (nivel, cod) in enumerate(us):
        s = serie(a.variable, nivel, cod)
        anios = i["anios"]
        ys = [s.get(x) for x in anios]
        if a.indice:
            base = next((y for y in ys if es_num(y)), None)
            ys = [y / base * 100 if es_num(y) and base else None for y in ys]
        ys = [y if es_num(y) else np.nan for y in ys]
        col = PALETA[k % len(PALETA)] if n <= len(PALETA) else plt.get_cmap("tab20")(k % 20)
        grosor = 2.6 if nivel == "total" else 1.8
        ax.plot(anios, ys, marker="o", ms=3.5, lw=grosor, color=col, label=nombre_unidad(nivel, cod))
        if n <= 12:
            etiqueta_final(ax, anios, ys, nombre_unidad(nivel, cod), col)
    eje_anios(ax, i["anios"])
    ax.set_xlim(i["anios"][0] - 0.3, i["anios"][-1] + (1.8 if n <= 12 else 0.3))
    if a.indice:
        ax.axhline(100, color="#999999", lw=0.8)
        ax.set_ylabel(f"Índice ({i['anios'][0]} = 100)")
    else:
        ax.set_ylabel(i["unidad"])
        ax.yaxis.set_major_formatter(formateador(i["dec"] if i["dec"] <= 1 else 1))
    if a.marcas:
        marcas_temporales(ax)
    if n > 12:
        ax.legend(fontsize=7.5, ncol=2, loc="upper left", bbox_to_anchor=(1.01, 1))
    nota = "Provincias, CCAA y total: agregado de los municipios analizados." if any(
        u[0] in ("provincia", "ccaa", "total") for u in us) and i["fuente"] != "ccaa" else None
    titular(fig, a, i["etiqueta"] + (" (índice)" if a.indice else ""),
            f"{i['anios'][0]}-{i['anios'][-1]}", nota)
    guardar(fig, a, f"serie_{a.variable}" + ("_indice" if a.indice else "") + sufijo(us))


# =========================================================================================
# 3. Ranking
# =========================================================================================
def g_ranking(a):
    i = info(a.variable)
    if i["categorica"]:
        salir("el ranking necesita una variable numérica")
    comprobar_nivel(i, a.nivel)
    anio = (a.anio or i["anios"][-1]) if i["anual"] else None
    vals = {c: v for c, v in valores(a.variable, a.nivel, anio).items() if es_num(v)}
    orden = sorted(vals.items(), key=lambda kv: kv[1], reverse=True)
    n = a.n
    if 2 * n < len(orden):
        filas = orden[:n] + [(None, None)] + orden[-n:]
    else:
        filas = orden
    filas = filas[::-1]
    alto = max(3.5, 0.24 * len(filas) + 1.4)
    fig, ax = figura(a, 8.5, alto)
    ys = np.arange(len(filas))
    mediana = float(np.median(list(vals.values())))
    destacar = {c for _, c in unidades_de(a)}
    for y, (c, v) in zip(ys, filas):
        if c is None:
            ax.text(0, y, "· · ·", ha="left", va="center", color="#999999")
            continue
        col = ("#c0392b" if v > 0 else "#2166ac") if i["divergente"] else "#4c78a8"
        if c in destacar:
            col = "#e08214"
        ax.barh(y, v, color=col, height=0.72)
        ax.text(v, y, f" {fmt(v, i['dec'])}" if v >= 0 else f"{fmt(v, i['dec'])} ", va="center",
                ha="left" if v >= 0 else "right", fontsize=8)
    ax.set_yticks(ys)
    ax.set_yticklabels(["" if c is None else nombre_unidad(a.nivel, c) for c, _ in filas], fontsize=8.5)
    ax.axvline(mediana, color="#555555", lw=0.9, ls="--")
    ax.text(mediana, len(filas) - 0.3, f" mediana {fmt(mediana, i['dec'])}", fontsize=8, color="#555555",
            va="bottom")
    if i["divergente"]:
        ax.axvline(0, color="#333333", lw=0.8)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(formateador(i["dec"] if i["dec"] <= 1 else 1))
    ax.set_xlabel(i["unidad"])
    ax.margins(x=0.12)
    titulo_n = f"{n} más altos y {n} más bajos" if 2 * n < len(orden) else f"{len(orden)} {PLURAL.get(a.nivel, 'municipios')}"
    titular(fig, a, i["etiqueta"], f"{titulo_n} · {texto_anio(i, anio)}")
    guardar(fig, a, f"ranking_{a.variable}_{a.nivel}_{texto_anio(i, anio)}")


# =========================================================================================
# 4. Distribución por año (M1)
# =========================================================================================
def g_distribucion(a):
    i = info(a.variable)
    if not i["anual"] or i["categorica"]:
        salir("la distribución necesita una variable numérica anual")
    nivel = a.nivel
    anios = i["anios"]
    datos = [[v for v in valores(a.variable, nivel, x).values() if es_num(v)] for x in anios]
    fig, ax = figura(a, 9.5, 5.5)
    bp = ax.boxplot(datos, positions=anios, widths=0.55, patch_artist=True, showfliers=True,
                    medianprops=dict(color="#222222", lw=1.6),
                    flierprops=dict(marker="o", ms=3, mfc="#999999", mec="none"))
    for caja in bp["boxes"]:
        caja.set(facecolor="#c6dbef", edgecolor="#4c78a8")
    for k, (nv, cod) in enumerate(unidades_de(a)):
        s = serie(a.variable, nv, cod)
        ys = [s.get(x) if es_num(s.get(x)) else np.nan for x in anios]
        col = PALETA[(k + 1) % len(PALETA)]
        ax.plot(anios, ys, marker="o", ms=4, lw=1.8, color=col)
        etiqueta_final(ax, anios, ys, nombre_unidad(nv, cod), col)
    eje_anios(ax, anios)
    ax.set_xlim(anios[0] - 0.6, anios[-1] + 1.6)
    ax.set_ylabel(i["unidad"])
    ax.yaxis.set_major_formatter(formateador(min(i["dec"], 1)))
    if a.umbral is not None:
        ax.axhline(a.umbral, color="#c0392b", lw=1, ls="--")
        ax.text(anios[0] - 0.5, a.umbral, f" {fmt(a.umbral, 1)}", color="#c0392b", va="bottom", fontsize=8)
    if a.marcas:
        marcas_temporales(ax)
    n = len(datos[-1])
    titular(fig, a, i["etiqueta"], f"Distribución entre {n} {PLURAL.get(nivel, 'municipios')} por año "
                                   "(caja = 50 % central, línea = mediana)")
    guardar(fig, a, f"distribucion_{a.variable}_{nivel}")


# =========================================================================================
# 5. Dispersión entre dos variables (M5)
# =========================================================================================
def g_dispersion(a):
    ix, iy = info(a.x), info(a.y)
    nivel = a.nivel
    vx = valores(a.x, nivel, a.anio)
    vy = valores(a.y, nivel, a.anio)
    cods = [c for c in vx if es_num(vx[c]) and es_num(vy.get(c))]
    if len(cods) < 3:
        salir("menos de 3 unidades con datos en ambas variables")
    X = np.array([vx[c] for c in cods], float)
    Y = np.array([vy[c] for c in cods], float)
    fig, ax = figura(a, 8.5, 6.5)
    if a.color == "perfil" and nivel == "municipio":
        per = valores("perfil", "municipio")
        cols = [COLOR_PERFIL.get(per.get(c), "#777777") for c in cods]
        nps = nombres_perfiles()
        ax.legend(handles=[Patch(color=COLOR_PERFIL[p], label=f"{p} · {n}") for p, n in nps.items()],
                  fontsize=8, loc="best")
    elif a.color == "ccaa" and nivel == "municipio":
        mm = J("municipios")["municipios"]
        lista = sorted({mm[c]["cod_ccaa"] for c in cods})
        cm = plt.get_cmap("tab20")
        mapa = {c: cm(k % 20) for k, c in enumerate(lista)}
        cols = [mapa[mm[c]["cod_ccaa"]] for c in cods]
    else:
        cols = "#4c78a8"
    ax.scatter(X, Y, s=34, c=cols, alpha=0.85, edgecolors="white", linewidths=0.5, zorder=3)
    pend, orden = np.polyfit(X, Y, 1)
    xs = np.linspace(X.min(), X.max(), 50)
    ax.plot(xs, orden + pend * xs, color="#333333", lw=1.2, ls="--", zorder=2)
    r = stats.pearsonr(X, Y)[0]
    rho = stats.spearmanr(X, Y)[0]
    # Etiquetas: unidades pedidas + las más alejadas de la recta
    res = np.abs(Y - (orden + pend * X))
    marcar = {cods[k] for k in np.argsort(res)[::-1][:a.etiquetar]}
    destacar = {c for nv, c in unidades_de(a) if nv == nivel}
    for k, c in enumerate(cods):
        if c in destacar:
            ax.scatter([X[k]], [Y[k]], s=70, facecolors="none", edgecolors="#e08214", lw=1.6, zorder=4)
    for i_, eje in ((ix, ax.xaxis), (iy, ax.yaxis)):
        eje.set_major_formatter(formateador())

    def rotulo(i_):
        anio = f" · {texto_anio(i_, a.anio)}" if i_["anual"] else ""
        return f"{i_['etiqueta']}{unidad_txt(i_)}{anio}"

    ax.set_xlabel(corto(rotulo(ix), 80))
    ax.set_ylabel(corto(rotulo(iy), 55))
    etiquetar(ax, [(X[k], Y[k], nombre_unidad(nivel, c)) for k, c in enumerate(cods) if c in marcar | destacar])
    if ix["divergente"]:
        ax.axvline(0, color="#bbbbbb", lw=0.8)
    if iy["divergente"]:
        ax.axhline(0, color="#bbbbbb", lw=0.8)
    nota = None
    mec = next((p.get("mecanica") for t in ("niveles", "cambios", "parciales") for p in J("correlaciones")["pares"][t]
                if {p["x"], p["y"]} == {a.x, a.y}), False)
    if mec:
        nota = "Relación mecánica: una variable se calcula a partir de la otra (la correlación es en parte automática)."
    titular(fig, a, a.titulo or f"{iy['etiqueta']} frente a {ix['etiqueta'].lower()}",
            f"n = {len(cods)} · Pearson r = {fmt(r, 2)} · Spearman ρ = {fmt(rho, 2)} · recta de mínimos cuadrados", nota)
    guardar(fig, a, f"dispersion_{a.x}_vs_{a.y}_{nivel}")


# =========================================================================================
# 6. Matriz de correlaciones (M5)
# =========================================================================================
def g_correlaciones(a):
    c = J("correlaciones")
    tipo = a.tipo
    vs = c["variables"][tipo]
    idx = {v: k for k, v in enumerate(vs)}
    n = len(vs)
    M = np.full((n, n), np.nan)
    mec = np.zeros((n, n), bool)
    for p in c["pares"][tipo]:
        if p["x"] in idx and p["y"] in idx:
            r = p.get(a.metodo, {}).get("r")
            i_, j_ = idx[p["x"]], idx[p["y"]]
            M[i_, j_] = M[j_, i_] = r if es_num(r) else np.nan
            mec[i_, j_] = mec[j_, i_] = bool(p.get("mecanica"))
    if a.triangulo:
        M[np.triu_indices(n, 1)] = np.nan
    et = {v: c["etiquetas"].get(v) or etiqueta_var(v) for v in vs}
    tam = max(7.5, 0.62 * n + 3)
    fig, ax = figura(a, tam + 1.5, tam)
    im = ax.imshow(M, cmap="RdBu_r", vmin=-1, vmax=1)
    for i_ in range(n):
        for j_ in range(n):
            if i_ != j_ and es_num(M[i_, j_]):
                v = M[i_, j_]
                ax.text(j_, i_, fmt(v, 2) + ("*" if mec[i_, j_] else ""), ha="center", va="center", fontsize=7.4,
                        color="white" if abs(v) > 0.6 else "#222222", style="italic" if mec[i_, j_] else "normal")
    lbl = [corto(et[v], 28) for v in vs]
    ax.set_xticks(range(n))
    ax.set_xticklabels(lbl, rotation=55, ha="right", fontsize=7.8)
    ax.set_yticks(range(n))
    ax.set_yticklabels(lbl, fontsize=7.8)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cb.set_label(f"{a.metodo.capitalize()}", fontsize=9)
    cb.outline.set_visible(False)
    textos = {"niveles": f"niveles de {c['anio']}", "cambios": "cambios 2017-2024",
              "parciales": f"correlaciones parciales controlando por {c.get('control_parciales', 'log(población)')}"}
    titular(fig, a, "Correlaciones entre variables",
            f"{textos[tipo]} · {a.metodo} · {len(J('municipios')['municipios'])} municipios",
            "* relación mecánica: una variable se calcula a partir de la otra.")
    guardar(fig, a, f"correlaciones_{tipo}_{a.metodo}")


# =========================================================================================
# 7. Tijera alquiler-renta (M3)
# =========================================================================================
def nodo_tijera(nivel, cod):
    t = J("tijera")
    if nivel == "municipio":
        return t["municipios"].get(cod)
    if nivel == "total":
        return t["agregados"]["total"]
    return t["agregados"].get(PLURAL[nivel], {}).get(cod)


def g_tijera(a):
    t = J("tijera")
    us = unidades_de(a, [("total", "ES")])
    filas, cols = grid_ejes(len(us), a.columnas)
    fig, axes = figura(a, 4.3 * cols + 1, 3.6 * filas + 0.6, filas, cols, squeeze=False, sharey=True)
    vs = t["variables"]
    colores = {v: PALETA[k] for k, v in enumerate(vs)}
    anios = config.ANIOS
    for ax, (nivel, cod) in zip(axes.flat, us):
        nodo = nodo_tijera(nivel, cod) or {}
        for v in vs:
            s = nodo.get("indices", {}).get(v, {})
            ys = [s.get(str(x)) if es_num(s.get(str(x))) else np.nan for x in anios]
            ax.plot(anios, ys, lw=2 if v in vs[:2] else 1.3, ls="-" if v in vs[:2] else "--", color=colores[v],
                    marker="o", ms=2.8, label=VARIABLES[v]["etiqueta"])
        ax.axhline(100, color="#999999", lw=0.7)
        b = nodo.get(f"brecha_alq_renta_{t['ventanas'][0]}_pp")
        ax.set_title(f"{nombre_unidad(nivel, cod)}\nbrecha alquiler − renta: {fmt(b, 1)} pp", fontsize=9.5)
        eje_anios(ax, anios)
        ax.tick_params(axis="x", labelsize=7.5, rotation=45)
    for ax in list(axes.flat)[len(us):]:
        ax.set_visible(False)
    axes.flat[0].legend(fontsize=7.8, loc="upper left")
    for ax in axes[:, 0]:
        ax.set_ylabel(f"Índice ({t['anio_base']} = 100)")
    titular(fig, a, "Tijera alquiler–renta",
            f"Índices base {t['anio_base']} = 100. Brecha > 0: el alquiler ha subido más que la renta.")
    guardar(fig, a, "tijera_" + "_".join(c for _, c in us[:6]))


# =========================================================================================
# 8. ¿Comprar o alquilar? (M2)
# =========================================================================================
def g_comprar_alquilar(a):
    ca = J("comprar_alquilar")
    anios = config.ANIOS
    tipo = [ca["tipo_interes"].get(str(x)) for x in anios]
    if a.resumen:
        res = ca["resumen"]
        fig, (ax1, ax2) = figura(a, 12, 4.8, 1, 2)
        pct = [res[str(x)]["n_compra_mas_barata"] / res[str(x)]["n"] * 100 for x in anios]
        ax1.bar(anios, pct, color="#4c78a8", width=0.65)
        for x, p in zip(anios, pct):
            ax1.text(x, p, f"{fmt(p, 0)} %", ha="center", va="bottom", fontsize=8)
        ax1.set_ylim(0, 110)
        ax1.set_ylabel("% de municipios")
        ax1.set_title("Municipios donde la cuota es menor que el alquiler")
        eje_anios(ax1, anios)
        tw = ax1.twinx()
        tw.plot(anios, tipo, color="#c0392b", marker="o", lw=1.6)
        tw.set_ylabel("Tipo de interés (%)", color="#c0392b")
        tw.tick_params(axis="y", colors="#c0392b")
        tw.set_ylim(0, max(tipo) * 1.6)
        tw.grid(False)
        tw.spines["right"].set_visible(True)
        cu = [res[str(x)]["mediana_cuota"] for x in anios]
        al = [res[str(x)]["mediana_alquiler_mes"] for x in anios]
        ax2.plot(anios, cu, marker="o", lw=2, color="#2166ac", label="Cuota hipotecaria (mediana)")
        ax2.plot(anios, al, marker="o", lw=2, color="#d6604d", label="Alquiler (mediana)")
        ax2.fill_between(anios, cu, al, color="#d6604d", alpha=0.12)
        ax2.set_ylabel("€/mes")
        ax2.yaxis.set_major_formatter(formateador(0))
        ax2.set_title("Cuota frente a alquiler, mediana de los municipios")
        ax2.legend(fontsize=8.5)
        eje_anios(ax2, anios)
        p = ca["parametros"]
        titular(fig, a, "¿Comprar o alquilar?",
                f"Vivienda de {p['superficie_tipo_m2']} m², préstamo del {fmt(p['financiacion'] * 100, 0)} % "
                f"a {p['plazo_anios']} años con el tipo medio de cada año")
        guardar(fig, a, "comprar_alquilar_resumen")
        return
    us = unidades_de(a, [("total", "ES")])
    filas, cols = grid_ejes(len(us), a.columnas)
    fig, axes = figura(a, 4.4 * cols + 1, 3.6 * filas + 0.6, filas, cols, squeeze=False)
    for ax, (nivel, cod) in zip(axes.flat, us):
        cu = [serie("ca:cuota", nivel, cod).get(x) for x in anios]
        al = [serie("ca:alquiler_mes", nivel, cod).get(x) for x in anios]
        cu = np.array([v if es_num(v) else np.nan for v in cu], float)
        al = np.array([v if es_num(v) else np.nan for v in al], float)
        ax.plot(anios, cu, marker="o", ms=3, lw=2, color="#2166ac", label="Cuota hipotecaria")
        ax.plot(anios, al, marker="o", ms=3, lw=2, color="#d6604d", label="Alquiler")
        ax.fill_between(anios, cu, al, where=cu <= al, color="#1b7837", alpha=0.15, interpolate=True,
                        label="Comprar sale más barato")
        ax.fill_between(anios, cu, al, where=cu > al, color="#c0392b", alpha=0.15, interpolate=True,
                        label="Alquilar sale más barato")
        ax.set_title(nombre_unidad(nivel, cod), fontsize=10)
        ax.yaxis.set_major_formatter(formateador(0))
        eje_anios(ax, anios)
        ax.tick_params(axis="x", labelsize=7.5, rotation=45)
    for ax in list(axes.flat)[len(us):]:
        ax.set_visible(False)
    axes.flat[0].legend(fontsize=7.5, loc="upper left")
    axes.flat[0].set_ylabel("€/mes")
    titular(fig, a, "Cuota de la hipoteca frente al alquiler",
            "Vivienda de 80 m² · cuota con el tipo de interés medio de cada año (sin IBI ni comunidad)")
    guardar(fig, a, "comprar_alquilar_" + "_".join(c for _, c in us[:6]))


# =========================================================================================
# 9. Zona tensionada (M4)
# =========================================================================================
def g_zona_tensionada(a):
    zt = J("zona_tensionada")
    anios = config.ANIOS
    umbral = zt["umbral_esfuerzo_pct"]
    anio = a.anio or anios[-1]
    fig, (ax1, ax2) = figura(a, 13, 5.4, 1, 2, gridspec_kw={"width_ratios": [1, 1.25]})
    res = zt["resumen"]["por_anio"]
    w = 0.38
    alq = [res[str(x)]["cumple_a_alquiler"] for x in anios]
    com = [res[str(x)]["cumple_a_compra"] for x in anios]
    tot = [res[str(x)]["cumple_a"] for x in anios]
    ax1.bar(np.array(anios) - w / 2, alq, w, color="#d6604d", label="por el alquiler")
    ax1.bar(np.array(anios) + w / 2, com, w, color="#2166ac", label="por la compra")
    ax1.plot(anios, tot, color="#222222", marker="o", lw=1.4, label="total (alguno de los dos)")
    for x, v in zip(anios, tot):
        ax1.text(x, v + 0.15, str(v), ha="center", va="bottom", fontsize=8)
    ax1.set_ylabel("Municipios que cumplen")
    ax1.set_title(f"Municipios con esfuerzo ≥ {fmt(umbral, 0)} %")
    ax1.legend(fontsize=8.5, loc="upper left")
    eje_anios(ax1, anios)
    ax1.yaxis.get_major_locator().set_params(integer=True)
    # Dispersión del año elegido
    pa = zt["por_anio"]
    cods = [c for c in pa if es_num(pa[c][str(anio)]["esfuerzo_alquiler_pct"]) and
            es_num(pa[c][str(anio)]["esfuerzo_compra_pct"])]
    X = np.array([pa[c][str(anio)]["esfuerzo_alquiler_pct"] for c in cods])
    Y = np.array([pa[c][str(anio)]["esfuerzo_compra_pct"] for c in cods])
    cumple = np.array([bool(pa[c][str(anio)]["cumple_a"]) for c in cods])
    ax2.axvspan(umbral, max(X.max(), umbral) + 2, color="#c0392b", alpha=0.06, lw=0)
    ax2.axhspan(umbral, max(Y.max(), umbral) + 2, color="#c0392b", alpha=0.06, lw=0)
    ax2.axvline(umbral, color="#c0392b", lw=1, ls="--")
    ax2.axhline(umbral, color="#c0392b", lw=1, ls="--")
    ax2.scatter(X[~cumple], Y[~cumple], s=30, color="#9ecae1", edgecolors="white", lw=0.5, label="No cumple")
    ax2.scatter(X[cumple], Y[cumple], s=46, color="#c0392b", edgecolors="white", lw=0.5, label="Cumple")
    destacar = {c for nv, c in unidades_de(a) if nv == "municipio"}
    resumen_sel = []
    for k, c in enumerate(cods):
        if c in destacar:
            ax2.scatter([X[k]], [Y[k]], s=110, facecolors="none", edgecolors="#e08214", lw=1.8, zorder=4)
            resumen_sel.append(f"{nombre_unidad('municipio', c)}: alquiler {fmt(X[k], 1)} %, compra {fmt(Y[k], 1)} % "
                               f"→ {'cumple' if cumple[k] else 'no cumple'}")
    ax2.set_xlabel("Esfuerzo del alquiler (% de la renta)")
    ax2.set_ylabel("Esfuerzo de la compra: cuota ÷ renta (%)")
    ax2.set_title(f"Esfuerzo por municipio en {anio}")
    ax2.legend(fontsize=8.5, loc="upper left")
    ax2.set_xlim(min(X.min(), Y.min()) - 2, max(X.max(), umbral) + 2)
    ax2.set_ylim(min(X.min(), Y.min()) - 2, max(Y.max(), umbral) + 2)
    etiquetar(ax2, [(X[k], Y[k], nombre_unidad("municipio", c)) for k, c in enumerate(cods)
                    if cumple[k] or c in destacar])
    titular(fig, a, "Simulación de zona tensionada (Ley 12/2023, criterio de esfuerzo)",
            f"Cumple si el coste de la vivienda supera el {fmt(umbral, 0)} % de la renta media del hogar "
            "(sin suministros: cota inferior)" + "".join(f"\n{x}" for x in resumen_sel))
    guardar(fig, a, f"zona_tensionada_{anio}" + sufijo(unidades_de(a)))


# =========================================================================================
# 10. Perfiles de municipio (M7)
# =========================================================================================
def g_perfiles(a):
    pf = J("perfiles")
    if a.vista == "seleccion":
        sel = pf["seleccion_k"]
        ks = [s["k"] for s in sel]
        fig, ax = figura(a, 7.5, 4.6)
        ax.plot(ks, [s["silueta"] for s in sel], marker="o", lw=2, color="#2166ac", label="Silueta media")
        ax.plot(ks, [s["estabilidad_ari"] for s in sel], marker="s", lw=2, color="#e08214",
                label="Estabilidad (ARI medio)")
        ax.axhline(config.UMBRAL_ESTABILIDAD_ARI, color="#e08214", lw=0.8, ls="--")
        ax.axvline(pf["k"], color="#555555", lw=0.8, ls=":")
        ax.text(pf["k"], ax.get_ylim()[1], f" k elegido = {pf['k']}", va="top", fontsize=8.5)
        ax.set_xticks(ks)
        ax.set_xlabel("Número de perfiles (k)")
        ax.legend(fontsize=8.5)
        titular(fig, a, "Elección del número de perfiles", pf["criterio_k"])
        guardar(fig, a, "perfiles_seleccion_k")
        return
    vs = pf["variables"]
    cen = pf["centroides"]
    M = np.array([[c["valores_z"].get(v, np.nan) for v in vs] for c in cen], float)
    fig, ax = figura(a, 12, 1.2 * len(cen) + 3.2)
    lim = max(1.0, float(np.nanmax(np.abs(M))))
    im = ax.imshow(M, cmap="RdBu_r", vmin=-lim, vmax=lim, aspect="auto")
    for i_ in range(M.shape[0]):
        for j_ in range(M.shape[1]):
            ax.text(j_, i_, fmt(M[i_, j_], 2), ha="center", va="center", fontsize=8.5,
                    color="white" if abs(M[i_, j_]) > lim * 0.6 else "#222222")
    ax.set_xticks(range(len(vs)))
    ax.set_xticklabels([corto(pf["etiquetas"].get(v, v), 20) for v in vs], rotation=35, ha="right", fontsize=8.3)
    ax.set_yticks(range(len(cen)))
    ax.set_yticklabels([f"{c['perfil']} · {corto(c.get('nombre') or '', 32)}\n(n = {c['n']})" for c in cen],
                       fontsize=8.8)
    for t, c in zip(ax.get_yticklabels(), cen):
        t.set_color(COLOR_PERFIL.get(c["perfil"], "#333333"))
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01)
    cb.set_label("desviaciones típicas respecto a la media (z)", fontsize=8.5)
    cb.outline.set_visible(False)
    titular(fig, a, "Perfiles de municipio (k-means)",
            f"Centro de cada perfil en {pf['anio']}: rojo = por encima de la media, azul = por debajo · "
            f"silueta {fmt(next(s['silueta'] for s in pf['seleccion_k'] if s['k'] == pf['k']), 2)}",
            "Para verlos en el mapa: python graficos.py mapa --variable perfil --nivel municipio")
    guardar(fig, a, "perfiles_centroides")


# =========================================================================================
# 11. Mercado del alquiler: barato (Q1) frente a caro (Q3) (M9)
# =========================================================================================
def g_mercado_alquiler(a):
    ma = J("mercado_alquiler")
    v = a.ventana
    mun = ma["municipios"]
    cods = [c for c in mun if es_num(mun[c].get(f"crec_q1_{v}")) and es_num(mun[c].get(f"crec_q3_{v}"))]
    X = np.array([mun[c][f"crec_q1_{v}"] for c in cods])
    Y = np.array([mun[c][f"crec_q3_{v}"] for c in cods])
    fig, (ax1, ax2) = figura(a, 13, 5.6, 1, 2, gridspec_kw={"width_ratios": [1.15, 1]})
    q1 = X > Y
    ax1.scatter(X[q1], Y[q1], s=32, color="#d6604d", edgecolors="white", lw=0.5,
                label=f"El barato (Q1) sube más ({q1.sum()})")
    ax1.scatter(X[~q1], Y[~q1], s=32, color="#2166ac", edgecolors="white", lw=0.5,
                label=f"El caro (Q3) sube más ({(~q1).sum()})")
    lo, hi = min(X.min(), Y.min()) - 2, max(X.max(), Y.max()) + 2
    ax1.plot([lo, hi], [lo, hi], color="#555555", lw=0.9, ls="--")
    ax1.set_xlim(lo, hi)
    ax1.set_ylim(lo, hi)
    ax1.set_aspect("equal")
    destacar = {c for nv, c in unidades_de(a) if nv == "municipio"}
    marcar = {cods[k] for k in np.argsort(np.abs(X - Y))[::-1][:a.etiquetar]} | destacar
    a_, b_ = v.split("_")
    ax1.set_xlabel(f"Crecimiento del alquiler barato (Q1) {a_}-{b_} (%)")
    ax1.set_ylabel(f"Crecimiento del alquiler caro (Q3) {a_}-{b_} (%)")
    ax1.set_title("Cada punto es un municipio")
    ax1.legend(fontsize=8.3, loc="upper left")
    anios = config.ANIOS
    med = ma["resumen"]["mediana_ratio_q3_q1"]
    ax2.plot(anios, [med.get(str(x)) for x in anios], lw=2.6, color="#222222", marker="o", label="Mediana")
    for k, c in enumerate(sorted(destacar)):
        s = mun.get(c, {}).get("ratio_q3_q1", {})
        ys = [s.get(str(x)) if es_num(s.get(str(x))) else np.nan for x in anios]
        col = PALETA[k % len(PALETA)]
        ax2.plot(anios, ys, lw=1.6, color=col, marker="o", ms=3)
        etiqueta_final(ax2, anios, ys, nombre_unidad("municipio", c), col)
    eje_anios(ax2, anios)
    ax2.set_xlim(anios[0] - 0.3, anios[-1] + 1.6)
    ax2.set_ylabel("Q3 ÷ Q1")
    ax2.yaxis.set_major_formatter(formateador())
    ax2.set_title("Distancia entre el alquiler caro y el barato")
    ax2.legend(fontsize=8.5, loc="upper left")
    etiquetar(ax1, [(X[k], Y[k], nombre_unidad("municipio", c)) for k, c in enumerate(cods) if c in marcar])
    titular(fig, a, "¿Se encarece más el alquiler barato o el caro?",
            f"{len(cods)} municipios con cuartiles · mediana del crecimiento: Q1 {fmt(np.median(X), 1)} %, "
            f"Q3 {fmt(np.median(Y), 1)} %", ma.get("aviso"))
    guardar(fig, a, f"mercado_alquiler_{v}")


# =========================================================================================
# 12. Convergencia (M10)
# =========================================================================================
def g_convergencia(a):
    cv = J("convergencia")
    claves = ["alquiler", "precio_m2"] if a.variable == "ambas" else [a.variable]
    fig, axes = figura(a, 6.2 * len(claves) + 0.5, 5.4, 1, len(claves), squeeze=False)
    unidades = {"alquiler": "€/mes", "precio_m2": "€/m²"}
    destacar = {c for nv, c in unidades_de(a) if nv == "municipio"}
    pendientes = []
    for ax, k in zip(axes.flat, claves):
        d = cv[k]
        pts = d["puntos"]
        cods = [c for c in pts if es_num(pts[c]["nivel_inicial"]) and es_num(pts[c]["crec"])]
        X = np.array([pts[c]["nivel_inicial"] for c in cods], float)
        Y = np.array([pts[c]["crec"] for c in cods], float)
        ax.scatter(X, Y, s=30, color="#4c78a8", edgecolors="white", lw=0.5, zorder=3)
        xs = np.geomspace(X.min(), X.max(), 60)
        ax.plot(xs, d["ordenada"] + d["pendiente"] * np.log(xs), color="#c0392b", lw=1.4, ls="--", zorder=2)
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 3, 5, 7)))
        ax.xaxis.set_major_formatter(formateador(0))
        ax.xaxis.set_minor_formatter(FuncFormatter(lambda *_: ""))
        res = np.abs(Y - (d["ordenada"] + d["pendiente"] * np.log(X)))
        marcar = {cods[j] for j in np.argsort(res)[::-1][:a.etiquetar]} | destacar
        etq = VARIABLES[d["variable"]]["etiqueta"]
        ax.set_xlabel(f"{etq} en {cv['anios'][0]} ({unidades.get(k, '')}, escala log)")
        ax.set_ylabel(f"Crecimiento {cv['anios'][0]}-{cv['anios'][-1]} (%)")
        ax.set_title(f"{etq}: r = {fmt(d['pearson']['r'], 2)} ({d['lectura']})", fontsize=10)
        pendientes.append((ax, [(X[j], Y[j], nombre_unidad("municipio", c)) for j, c in enumerate(cods) if c in marcar]))
    for ax, items in pendientes:
        etiquetar(ax, items)
    titular(fig, a, "¿Se han encarecido más rápido los municipios baratos?",
            "Pendiente negativa = convergencia (los baratos suben más); positiva = divergencia")
    guardar(fig, a, f"convergencia_{a.variable}")


# =========================================================================================
# 13. Comunidades autónomas (M12)
# =========================================================================================
def g_ccaa(a):
    cc = J("ccaa")
    datos = cc["ccaa"]
    anios = cc["anios"]
    base = cc["anio_base_indices"]
    if a.vista == "acumulado":
        k_ac = next(k for k in next(iter(datos.values())) if k.startswith("acumulado_"))
        filas = sorted(datos.items(), key=lambda kv: (kv[1][k_ac]["ratio"] is None, kv[1][k_ac]["ratio"] or 0))
        fig, ax = figura(a, 9, 6.5)
        ys = np.arange(len(filas))
        ref = cc["referencia_personas_hogar"].get(str(anios[-1]))
        for y, (c, u) in zip(ys, filas):
            r = u[k_ac]["ratio"]
            if r is None:
                ax.text(0.05, y, f"saldo ≤ 0 ({fmt(u[k_ac]['saldo_total'], 0)} personas)", va="center", fontsize=8,
                        color="#777777")
                continue
            ax.barh(y, r, color="#c0392b" if ref and r > ref else "#4c78a8", height=0.7)
            ax.text(r, y, f" {fmt(r, 2)}", va="center", fontsize=8)
        ax.set_yticks(ys)
        ax.set_yticklabels([bonito(u["nombre"]) for _, u in filas], fontsize=8.8)
        if ref:
            ax.axvline(ref, color="#222222", lw=1, ls="--")
            ax.text(ref, len(filas) - 0.4, f" personas por hogar ({fmt(ref, 2)})", fontsize=8.3, va="bottom")
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("Personas nuevas (saldo migratorio) por vivienda terminada")
        ax.margins(x=0.1)
        a0, a1 = k_ac.split("_")[1:3]
        titular(fig, a, "¿Cuántas personas nuevas llegan por cada vivienda que se termina?",
                f"Acumulado {a0}-{a1}: Σ saldo migratorio ÷ Σ viviendas terminadas. Rojo: por encima de las "
                "personas por hogar (llegan más personas de las que caben en lo construido).")
        guardar(fig, a, "ccaa_acumulado")
        return
    if a.vista == "brecha":
        anio = a.anio or anios[-1]
        filas = sorted([(c, u["brecha_ipv_salario_pp"].get(str(anio))) for c, u in datos.items()],
                       key=lambda kv: (kv[1] is None, kv[1] if es_num(kv[1]) else 0))
        fig, ax = figura(a, 9, 6.5)
        ys = np.arange(len(filas))
        for y, (c, v) in zip(ys, filas):
            if not es_num(v):
                ax.text(0.3, y, "sin salario", va="center", fontsize=8, color="#777777")
                continue
            ax.barh(y, v, color="#c0392b" if v > 0 else "#2166ac", height=0.7)
            ax.text(v, y, f" {fmt(v, 1)}" if v >= 0 else f"{fmt(v, 1)} ", va="center",
                    ha="left" if v >= 0 else "right", fontsize=8)
        ax.axvline(0, color="#333333", lw=0.8)
        ax.set_yticks(ys)
        ax.set_yticklabels([nombre_unidad("ccaa", c) for c, _ in filas], fontsize=8.8)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel(f"Índice IPV − índice de salario (puntos, {base} = 100)")
        ax.margins(x=0.12)
        titular(fig, a, "¿Ha subido la vivienda más que los salarios?",
                f"Brecha en {anio} entre el índice de precios de vivienda y el salario medio, ambos con {base} = 100")
        guardar(fig, a, f"ccaa_brecha_{anio}")
        return
    # vista indices: IPV y salario (base 100) por CCAA
    us = [c for nv, c in unidades_de(a) if nv == "ccaa"] or sorted(datos)
    filas, cols = grid_ejes(len(us), a.columnas if a.columnas != 3 else 4)
    fig, axes = figura(a, 3.3 * cols + 0.5, 2.6 * filas + 0.8, filas, cols, squeeze=False, sharey=True)
    for ax, c in zip(axes.flat, us):
        u = datos[c][f"indices_base_{base}"]
        ipv = [u["indice_ipv"].get(str(x)) for x in anios]
        sal = [u["salario_medio"].get(str(x)) for x in anios]
        ipv = np.array([v if es_num(v) else np.nan for v in ipv], float)
        sal = np.array([v if es_num(v) else np.nan for v in sal], float)
        ax.plot(anios, ipv, color="#c0392b", lw=1.9, label="Precio de vivienda (IPV)")
        ax.plot(anios, sal, color="#2166ac", lw=1.9, label="Salario medio")
        ax.fill_between(anios, sal, ipv, where=ipv >= sal, color="#c0392b", alpha=0.12, interpolate=True)
        ax.axhline(100, color="#aaaaaa", lw=0.6)
        ax.set_title(corto(nombre_unidad("ccaa", c), 26), fontsize=9)
        eje_anios(ax, anios)
        ax.set_xticks([anios[0], anios[len(anios) // 2], anios[-1]])
        ax.tick_params(labelsize=7.5)
    for ax in list(axes.flat)[len(us):]:
        ax.set_visible(False)
    axes.flat[0].legend(fontsize=7.5, loc="upper left")
    titular(fig, a, "Precio de la vivienda frente al salario por comunidad autónoma",
            f"Índices {base} = 100. Zona roja: la vivienda ha subido más que el salario.",
            "Ceuta y Melilla no tienen dato de salario.")
    guardar(fig, a, "ccaa_indices" + ("" if len(us) == len(datos) else "_" + "_".join(us)))


# =========================================================================================
# Lista y lote
# =========================================================================================
def g_lista(a):
    if a.nivel:
        print(f"\n{a.nivel.upper()} — código y nombre (puedes usar cualquiera de los dos):")
        ns = nombres(a.nivel)
        extra = J("municipios")["provincias"] if a.nivel == "provincia" else {}
        for c in sorted(ns):
            n_mun = f"  ({extra[c]['n_municipios']} municipios analizados)" if extra else ""
            print(f"  {c}  {bonito(ns[c])}{n_mun}")
        return
    print("\nGRÁFICOS:  mapa · serie · ranking · distribucion · dispersion · correlaciones · tijera ·")
    print("           comprar-alquilar · zona-tensionada · perfiles · mercado-alquiler · convergencia · ccaa · todo")
    print("           (python graficos.py <grafico> -h para ver sus opciones)\n")
    print("VARIABLES ANUALES (--anio), niveles municipio / provincia / ccaa:")
    for v, m in VARIABLES.items():
        solo = "  [solo municipio]" if not m["agregacion"] else ""
        print(f"  {v:36s} {m['etiqueta']} ({m['unidad']}){solo}")
    print("\nCAMBIOS ENTRE DOS AÑOS (sin --anio), niveles municipio / provincia / ccaa:")
    for v in J("series_municipios")["cambios"][next(iter(J("series_municipios")["cambios"]))]:
        print(f"  {v:36s} {etiqueta_var(v)}")
    print("\nCOMPRAR O ALQUILAR (M2, anuales), niveles municipio / provincia / ccaa:")
    for k, (et, u, *_r) in CA_VARS.items():
        print(f"  ca:{k:33s} {et} ({u})")
    print("\nTABLA DE CCAA (M12), solo nivel ccaa:")
    for k, (et, u, *_r) in CCAA_VARS.items():
        print(f"  ccaa:{k:31s} {et} ({u})")
    print("\nCATEGÓRICAS, solo nivel municipio:")
    print(f"  {'perfil':36s} Perfil de municipio (k-means, M7)")
    print(f"  {'zona':36s} Cumple el criterio de esfuerzo de zona tensionada (M4, anual)")
    print("\nCódigos y nombres de territorios:  python graficos.py lista --nivel municipio|provincia|ccaa\n")


LOTE = [
    "mapa --variable esfuerzo_pct --nivel municipio",
    "mapa --variable esfuerzo_pct --nivel provincia",
    "mapa --variable precio_m2_vivienda --nivel provincia",
    "mapa --variable crec_alquiler_2017_2024 --nivel provincia",
    "mapa --variable brecha_alq_renta_2017_2024_pp --nivel municipio",
    "mapa --variable perfil --nivel municipio",
    "mapa --variable zona --nivel municipio",
    "mapa --variable ccaa:brecha_ipv_salario_pp --nivel ccaa --etiquetas",
    "mapa --variable ccaa:acumulado --nivel ccaa --etiquetas",
    "mapa --variable esfuerzo_pct --nivel municipio --zona Andalucia --etiquetas",
    "serie --variable esfuerzo_pct --total --ccaa Madrid Cataluna Andalucia --marcas",
    "serie --variable ccaa:ipv_base --ccaa todas",
    "ranking --variable esfuerzo_pct --nivel municipio --n 12",
    "ranking --variable crec_alquiler_2017_2024 --nivel provincia --n 30",
    "distribucion --variable esfuerzo_pct --municipios Madrid Barcelona Malaga --umbral 30",
    "dispersion --x crec_alquiler_2017_2024 --y crec_poblacion_2017_2024 --color perfil",
    "dispersion --x precio_m2_vivienda --y renta_media_anual_hogar --anio 2024 --color perfil",
    "correlaciones --tipo niveles",
    "correlaciones --tipo cambios",
    "tijera --total --municipios Madrid Barcelona Valencia Malaga Sevilla",
    "comprar-alquilar --resumen",
    "comprar-alquilar --total --municipios Madrid Barcelona Malaga",
    "zona-tensionada",
    "perfiles",
    "perfiles --vista seleccion",
    "mercado-alquiler --municipios Madrid Barcelona",
    "convergencia",
    "ccaa --vista acumulado",
    "ccaa --vista brecha",
    "ccaa --vista indices",
]


def g_todo(a):
    comunes = ["--formato", a.formato, "--dpi", str(a.dpi)] + (["--salida", a.salida] if a.salida else []) + \
              (["--sin-fuente"] if a.sin_fuente else [])
    for linea in LOTE:
        print(f"> {linea}")
        ejecutar(linea.split() + comunes)


# =========================================================================================
# Línea de comandos
# =========================================================================================
def parser() -> argparse.ArgumentParser:
    com = argparse.ArgumentParser(add_help=False)
    g = com.add_argument_group("salida")
    g.add_argument("--salida", help="carpeta de salida (por defecto analysis/figuras)")
    g.add_argument("--nombre", help="nombre del archivo, sin extensión (por defecto, uno automático)")
    g.add_argument("--formato", default="png", choices=["png", "pdf", "svg"], help="formato (png)")
    g.add_argument("--dpi", type=int, default=200, help="resolución (200)")
    g.add_argument("--titulo", help="cambia el título del gráfico")
    g.add_argument("--ancho", type=float, help="ancho en pulgadas")
    g.add_argument("--alto", type=float, help="alto en pulgadas")
    g.add_argument("--sin-fuente", action="store_true", help="no escribe la fuente al pie")
    g.add_argument("--mostrar", action="store_true", help="además de guardarlo, abre una ventana con el gráfico")

    uni = argparse.ArgumentParser(add_help=False)
    gu = uni.add_argument_group("territorios (código INE o nombre; 'todos' para todos)")
    gu.add_argument("--municipios", nargs="+", metavar="M")
    gu.add_argument("--provincias", nargs="+", metavar="P")
    gu.add_argument("--ccaa", nargs="+", metavar="C")
    gu.add_argument("--total", action="store_true", help="total de los municipios analizados")

    p = argparse.ArgumentParser(prog="graficos.py", description="Gráficos y mapas de calor del análisis de vivienda.",
                                epilog="Guía completa: GRAFICOS.md")
    sub = p.add_subparsers(dest="grafico", required=True, metavar="GRAFICO")

    s = sub.add_parser("lista", help="variables, gráficos y territorios disponibles")
    s.add_argument("--nivel", choices=NIVELES, help="lista los códigos y nombres de ese nivel")
    s.set_defaults(func=g_lista)

    s = sub.add_parser("mapa", parents=[com], help="mapa de calor por municipio, provincia o CCAA")
    s.add_argument("--variable", required=True)
    s.add_argument("--nivel", choices=NIVELES, default="provincia")
    s.add_argument("--anio", type=int, help="año (variables anuales; por defecto el último)")
    s.add_argument("--zona", help="encuadra una CCAA o provincia: 'Andalucia', 'ccaa:13', 'provincia:Barcelona'")
    s.add_argument("--estilo", choices=["poligonos", "puntos", "ambos"], help="nivel municipio: cómo se pintan")
    s.add_argument("--etiquetas", nargs="?", const="valor", choices=["valor", "todo"],
                   help="escribe el valor encima (todo = nombre y valor)")
    s.add_argument("--cmap", help="paleta de matplotlib (YlOrRd, viridis, RdBu_r...)")
    s.add_argument("--vmin", type=float, help="mínimo de la escala de color")
    s.add_argument("--vmax", type=float, help="máximo de la escala de color")
    s.add_argument("--tam-punto", type=float, help="tamaño de los puntos (nivel municipio)")
    s.set_defaults(func=g_mapa)

    s = sub.add_parser("serie", parents=[com, uni], help="evolución por años de una variable")
    s.add_argument("--variable", required=True)
    s.add_argument("--indice", action="store_true", help="índice: primer año = 100")
    s.add_argument("--marcas", action="store_true", help="marca el periodo covid y la Ley 12/2023")
    s.set_defaults(func=g_serie)

    s = sub.add_parser("ranking", parents=[com, uni], help="los valores más altos y más bajos")
    s.add_argument("--variable", required=True)
    s.add_argument("--nivel", choices=NIVELES, default="municipio")
    s.add_argument("--anio", type=int)
    s.add_argument("--n", type=int, default=10, help="cuántos de cada extremo (10); grande = todos")
    s.set_defaults(func=g_ranking)

    s = sub.add_parser("distribucion", parents=[com, uni], help="diagrama de cajas por año (M1)")
    s.add_argument("--variable", required=True)
    s.add_argument("--nivel", choices=NIVELES, default="municipio")
    s.add_argument("--umbral", type=float, help="línea horizontal de referencia (p. ej. 30)")
    s.add_argument("--marcas", action="store_true")
    s.set_defaults(func=g_distribucion)

    s = sub.add_parser("dispersion", parents=[com, uni], help="nube de puntos entre dos variables (M5)")
    s.add_argument("--x", required=True)
    s.add_argument("--y", required=True)
    s.add_argument("--nivel", choices=NIVELES, default="municipio")
    s.add_argument("--anio", type=int, help="año de las variables anuales (por defecto el último)")
    s.add_argument("--color", choices=["ninguno", "perfil", "ccaa"], default="ninguno")
    s.add_argument("--etiquetar", type=int, default=6, help="nombra los N puntos más alejados de la recta (6)")
    s.set_defaults(func=g_dispersion)

    s = sub.add_parser("correlaciones", parents=[com], help="matriz de correlaciones (M5)")
    s.add_argument("--tipo", choices=["niveles", "cambios", "parciales"], default="niveles")
    s.add_argument("--metodo", choices=["pearson", "spearman"], default="pearson")
    s.add_argument("--triangulo", action="store_true", help="solo la mitad inferior")
    s.set_defaults(func=g_correlaciones)

    s = sub.add_parser("tijera", parents=[com, uni], help="índices alquiler, renta y precio (M3)")
    s.add_argument("--columnas", type=int, default=3)
    s.set_defaults(func=g_tijera)

    s = sub.add_parser("comprar-alquilar", parents=[com, uni], help="cuota hipotecaria frente a alquiler (M2)")
    s.add_argument("--resumen", action="store_true", help="resumen de todos los municipios")
    s.add_argument("--columnas", type=int, default=3)
    s.set_defaults(func=g_comprar_alquilar)

    s = sub.add_parser("zona-tensionada", parents=[com, uni], help="simulación de zona tensionada (M4)")
    s.add_argument("--anio", type=int)
    s.set_defaults(func=g_zona_tensionada)

    s = sub.add_parser("perfiles", parents=[com], help="perfiles de municipio (M7)")
    s.add_argument("--vista", choices=["centroides", "seleccion"], default="centroides")
    s.set_defaults(func=g_perfiles)

    s = sub.add_parser("mercado-alquiler", parents=[com, uni], help="alquiler barato (Q1) frente a caro (Q3) (M9)")
    s.add_argument("--ventana", choices=["2017_2024", "2021_2024"], default="2017_2024")
    s.add_argument("--etiquetar", type=int, default=6)
    s.set_defaults(func=g_mercado_alquiler)

    s = sub.add_parser("convergencia", parents=[com, uni], help="¿suben más los municipios baratos? (M10)")
    s.add_argument("--variable", choices=["alquiler", "precio_m2", "ambas"], default="ambas")
    s.add_argument("--etiquetar", type=int, default=6)
    s.set_defaults(func=g_convergencia)

    s = sub.add_parser("ccaa", parents=[com, uni], help="comunidades autónomas (M12)")
    s.add_argument("--vista", choices=["indices", "brecha", "acumulado"], default="indices")
    s.add_argument("--anio", type=int, help="año de la brecha (por defecto el último)")
    s.add_argument("--columnas", type=int, default=3)
    s.set_defaults(func=g_ccaa)

    s = sub.add_parser("todo", parents=[com], help="genera un juego de figuras para la memoria")
    s.set_defaults(func=g_todo)
    return p


def ejecutar(argv: list[str]):
    a = parser().parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ejecutar(sys.argv[1:])
