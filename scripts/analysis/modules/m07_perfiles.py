"""
M7. Perfiles de municipio (clustering) y municipios parecidos.

- Variables 2024 estandarizadas (config.PERFILES_VARIABLES).
- Nulos: mediana de la CCAA (sin el propio municipio); si la CCAA no tiene otro dato, mediana nacional.
  Se marca `imputado`.
- K-means con k en K_RANGO; se elige k por silueta entre los k estables (ARI medio en remuestreos ≥ umbral).
- Comprobación: clustering jerárquico de Ward (dendrograma en reports/) y ARI con k-means.
- Perfiles numerados por precio/m² medio descendente (perfil 1 = el más caro).
  Los nombres los pone el equipo en config.NOMBRES_PERFILES; aquí quedan null.
- similares: los N_SIMILARES municipios más cercanos en el espacio estandarizado.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.cluster.hierarchy import dendrogram, fcluster, linkage  # noqa: E402
from scipy.spatial.distance import cdist  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.metrics import adjusted_rand_score, silhouette_score  # noqa: E402

import config  # noqa: E402
import utils  # noqa: E402
from variables import etiqueta  # noqa: E402

VARS = config.PERFILES_VARIABLES


def datos():
    c = utils.corte(config.ANIO_CORTE).join(utils.cambios())
    mun = utils.municipios().set_index("cod_municipio")
    X = c[VARS].copy()
    imputado = {}
    for v in VARS:
        for cod in X.index[X[v].isna()]:
            otros = X.loc[(mun["cod_ccaa"] == mun.at[cod, "cod_ccaa"]) & (X.index != cod), v].dropna()
            X.at[cod, v] = otros.median() if len(otros) else X[v].median()
            imputado.setdefault(cod, []).append(
                {"variable": v, "metodo": "mediana CCAA" if len(otros) else "mediana nacional"})
    return X, imputado


def kmeans(Z, k, semilla, n_init=20):
    return KMeans(n_clusters=k, n_init=n_init, random_state=semilla).fit(Z)


def estabilidad(Z, k, ref_labels):
    rng = np.random.default_rng(config.SEMILLA)
    n = len(Z)
    aris = []
    for i in range(config.N_REMUESTREOS_ESTABILIDAD):
        idx = rng.choice(n, int(n * config.FRACCION_REMUESTREO), replace=False)
        km = kmeans(Z[idx], k, config.SEMILLA + i + 1, n_init=10)
        aris.append(adjusted_rand_score(ref_labels, km.predict(Z)))
    return float(np.mean(aris)), float(np.std(aris))


def main():
    print("== M7 perfiles ==")
    X, imputado = datos()
    media, desv = X.mean(), X.std(ddof=0)
    Z = ((X - media) / desv).values

    seleccion = []
    for k in config.K_RANGO:
        km = kmeans(Z, k, config.SEMILLA)
        sil = silhouette_score(Z, km.labels_)
        est, est_sd = estabilidad(Z, k, km.labels_)
        seleccion.append({"k": k, "silueta": round(float(sil), 3), "estabilidad_ari": round(est, 3),
                          "estabilidad_ari_sd": round(est_sd, 3), "inercia": round(float(km.inertia_), 1)})
    estables = [s for s in seleccion if s["estabilidad_ari"] >= config.UMBRAL_ESTABILIDAD_ARI] or seleccion
    k = max(estables, key=lambda s: s["silueta"])["k"]
    km = kmeans(Z, k, config.SEMILLA)

    # Renumerar: perfil 1 = mayor precio/m² medio
    orden = pd.Series(Z[:, VARS.index("log_precio_m2")]).groupby(km.labels_).mean().sort_values(ascending=False)
    mapa = {old: i + 1 for i, old in enumerate(orden.index)}
    perfil = pd.Series([mapa[x] for x in km.labels_], index=X.index)

    # Jerárquico (Ward) como comprobación
    enl = linkage(Z, method="ward")
    ward = fcluster(enl, k, criterion="maxclust")
    ari_ward = adjusted_rand_score(perfil.values, ward)
    fig, ax = plt.subplots(figsize=(18, 6))
    nombres = utils.municipios().set_index("cod_municipio")["municipio"]
    dendrogram(enl, labels=[nombres[c] for c in X.index], leaf_font_size=6, ax=ax, color_threshold=enl[-(k - 1), 2])
    ax.set_title(f"Dendrograma (Ward), corte en k={k}; ARI con k-means = {ari_ward:.2f}")
    fig.tight_layout()
    fig.savefig(config.REPORTS / "m07_dendrograma.png", dpi=130)
    plt.close(fig)

    # Centroides (z y escala original)
    centroides = []
    for pid in sorted(perfil.unique()):
        miembros = perfil.index[perfil == pid]
        zc = pd.DataFrame(Z, index=X.index, columns=VARS).loc[miembros].mean()
        orig = X.loc[miembros].mean()
        legible = {}
        for v in VARS:
            if v.startswith("log_"):
                legible[v.replace("log_", "") + "_media_geom"] = utils.r(np.exp(orig[v]), 1)
            else:
                legible[v] = utils.r(orig[v], 2)
        centroides.append({
            "perfil": int(pid), "nombre": config.NOMBRES_PERFILES.get(int(pid)), "n": int(len(miembros)),
            "valores_z": {v: utils.r(zc[v], 2) for v in VARS}, "valores_medios": legible,
            "municipios": list(miembros),
        })

    D = cdist(Z, Z)
    similares = {}
    for i, cod in enumerate(X.index):
        cerca = np.argsort(D[i])[1:config.N_SIMILARES + 1]
        similares[cod] = [{"cod_municipio": X.index[j], "distancia": utils.r(D[i, j], 3)} for j in cerca]

    utils.guardar_resultado("perfiles", {
        "anio": config.ANIO_CORTE, "k": int(k), "variables": VARS,
        "etiquetas": {v: etiqueta(v) for v in VARS},
        "estandarizacion": {v: {"media": utils.r(media[v], 4), "desv": utils.r(desv[v], 4)} for v in VARS},
        "seleccion_k": seleccion,
        "criterio_k": f"máxima silueta entre los k con ARI medio de estabilidad ≥ {config.UMBRAL_ESTABILIDAD_ARI} "
                      f"({config.N_REMUESTREOS_ESTABILIDAD} remuestreos del {int(config.FRACCION_REMUESTREO * 100)} %)",
        "ari_kmeans_jerarquico": utils.r(ari_ward, 3),
        "centroides": centroides,
        "asignacion": {cod: {"perfil": int(perfil[cod]), "imputado": cod in imputado,
                             "z": {v: utils.r(Z[i, VARS.index(v)], 3) for v in VARS},
                             "variables_imputadas": imputado.get(cod, [])} for i, cod in enumerate(X.index)},
        "similares": similares,
        "dendrograma": {"metodo": "ward", "orden_hojas": [X.index[i] for i in dendrogram(enl, no_plot=True)["leaves"]],
                        "linkage": [[int(a), int(b), utils.r(d, 4), int(n)] for a, b, d, n in enl]},
        "nota_nombres": ("Nombres puestos por el equipo en config.NOMBRES_PERFILES." if config.NOMBRES_PERFILES else
                         "Nombres pendientes: los decide el equipo en config.NOMBRES_PERFILES tras ver los centroides."),
    })

    L = ["# M7 — Perfiles de municipio", "",
         f"- Variables (2024, estandarizadas): {', '.join(VARS)}",
         f"- Imputados: {len(imputado)} municipios — " +
         "; ".join(f"{nombres[c]}: {', '.join(d['variable'] + ' (' + d['metodo'] + ')' for d in v)}"
                   for c, v in imputado.items()),
         "", "## Selección de k", ""]
    L += utils.tabla_md(pd.DataFrame(seleccion), dec=3)
    L += ["", f"- **k elegido = {k}**. ARI k-means vs. Ward = {ari_ward:.2f} (dendrograma: `m07_dendrograma.png`).",
          "", "## Centroides (z-scores)" + ("" if config.NOMBRES_PERFILES else " — PONED NOMBRE A CADA PERFIL en config.NOMBRES_PERFILES"), ""]
    cz = pd.DataFrame([{"perfil": c["perfil"], "n": c["n"], **c["valores_z"]} for c in centroides])
    L += utils.tabla_md(cz, dec=2)
    L += ["", "## Centroides (escala original; log → media geométrica)", ""]
    co = pd.DataFrame([{"perfil": c["perfil"], **c["valores_medios"]} for c in centroides])
    L += utils.tabla_md(co, dec=1)
    L += ["", "## Miembros", ""]
    for c in centroides:
        L.append(f"- **Perfil {c['perfil']}{' — ' + c['nombre'] if c['nombre'] else ''}** ({c['n']}): "
                 + ", ".join(nombres[m] for m in c["municipios"]))
    utils.escribir_informe("m07_perfiles", L)
    print(f"  k={k}; tamaños {[c['n'] for c in centroides]}; ARI Ward={ari_ward:.2f}; "
          f"silueta/estabilidad: " + ", ".join(f"k{s['k']}={s['silueta']}/{s['estabilidad_ari']}" for s in seleccion))


if __name__ == "__main__":
    main()
