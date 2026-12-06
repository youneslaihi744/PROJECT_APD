"""
00_extract.py — Fase 0: extracción -> data/raw/*.parquet

Fuente: los CSV procesados que Pentaho carga en MySQL (mismos datos que la BD).
  - processed_csv/fact_vivienda_municipio.csv   -> fact_vivienda
  - processed_csv/ccaa/fact_vivienda_caa.csv    -> fact_vivienda_ccaa
  - tablas_referencia/referencia_territorial.csv -> dim_municipio, dim_provincia, dim_ccaa
    (la única con la jerarquía municipio -> provincia -> CCAA; es la que usa Pentaho)
  - dimensión fecha: réplica de cargar_fecha.ktr (config.py)

Las columnas conservan el nombre del CSV (en minúsculas); los nombres para mostrar están en variables.py.
"""
import pandas as pd

import config
import utils


def a_numero(s: pd.Series) -> pd.Series:
    """Texto -> número. Los CSV mezclan coma y punto decimal según la columna (sin separador de miles)."""
    s = s.astype("string").str.strip()
    if s.str.contains(r"\d\.\d{3},", regex=True).any():
        raise ValueError(f"{s.name}: parece tener separador de miles")
    return pd.to_numeric(s.str.replace(",", ".", regex=False), errors="raise").astype("float64")


def leer_fact(ruta, clave):
    """CSV de hechos con los nombres de columna del propio CSV, en minúsculas."""
    df = pd.read_csv(ruta, sep=";", dtype=str, encoding="utf-8-sig")
    df.columns = df.columns.str.strip().str.lower()
    for c in df.columns:
        df[c] = a_numero(df[c].rename(c))
    for c in clave:
        df[c] = df[c].astype("int64")
    return df


def main():
    utils.asegurar_directorios()
    print("== 00_extract ==")

    # --- Hechos ------------------------------------------------------------
    fact = leer_fact(config.CSV_FACT_MUNICIPIO, ["cod_municipio", "periodo"])
    fact_ccaa = leer_fact(config.CSV_FACT_CCAA, ["cod_ccaa", "periodo"])
    # Todo numérico como float64 (NaN = nulo); las claves como enteros.

    # --- Dimensiones (desde referencia_territorial, como Pentaho) ------------
    ter = pd.read_csv(config.CSV_TERRITORIAL, sep=";", dtype=str, encoding="utf-8-sig")
    dim_municipio = pd.DataFrame({
        "cod_municipio": ter["cod_municipio"].astype(int),
        "municipio": ter["municipio"],
        "cod_provincia": ter["cod_provincia"].astype(int),
    }).drop_duplicates()
    dim_provincia = (ter[["cod_provincia", "provincia", "cod_ccaa"]].drop_duplicates()
                     .astype({"cod_provincia": int, "cod_ccaa": int}).sort_values("cod_provincia"))
    dim_ccaa = (ter[["cod_ccaa", "ccaa"]].drop_duplicates().astype({"cod_ccaa": int})
                .sort_values("cod_ccaa").reset_index(drop=True))
    dim_ccaa["regimen_foral"] = dim_ccaa["ccaa"].isin(config.CCAA_FORALES)
    dim_ccaa["regimen_comun"] = ~dim_ccaa["regimen_foral"]

    # Coherencia con las tablas de referencia individuales (ccaa, provincias, municipios)
    ref_ccaa = pd.read_csv(config.CSV_REF_CCAA, sep=";", dtype=str, encoding="utf-8-sig")
    ref_prov = pd.read_csv(config.CSV_REF_PROVINCIAS, sep=";", dtype=str, encoding="utf-8-sig")
    ref_mun = pd.read_csv(config.CSV_REF_MUNICIPIOS, sep=";", dtype=str, encoding="utf-8-sig")
    assert set(ref_ccaa["Codigo_INE"].astype(int)) == set(dim_ccaa["cod_ccaa"]), "CCAA no coinciden"
    assert set(ref_prov["Codigo_INE"].astype(int)) == set(dim_provincia["cod_provincia"]), "provincias no coinciden"
    sin_ref = set(fact["cod_municipio"]) - set(ref_mun["Codigo_INE"].astype(int))
    assert not sin_ref, f"municipios del hecho sin referencia: {sin_ref}"

    # --- Fecha (réplica de la tabla `fecha`) ---------------------------------
    fecha = pd.DataFrame({"periodo": config.FECHA_PERIODOS})
    fecha["covid"] = fecha["periodo"].map(config.flag_covid)
    fecha["ley_vivienda"] = fecha["periodo"].map(config.flag_ley_vivienda)
    fecha["tipo_interes"] = fecha["periodo"].map(config.TIPO_INTERES)

    tablas = {
        "fact_vivienda": fact, "fact_vivienda_ccaa": fact_ccaa, "dim_municipio": dim_municipio,
        "dim_provincia": dim_provincia, "dim_ccaa": dim_ccaa, "fecha": fecha,
    }
    for nombre, df in tablas.items():
        utils.guardar_parquet(df, config.RAW, nombre)
        print(f"  {nombre:20s} {len(df):6d} filas × {df.shape[1]:2d} columnas")

    assert len(fact) == config.N_MUNICIPIOS_ESPERADO * len(config.ANIOS), "filas de fact_vivienda"
    assert len(dim_ccaa) == 19 and len(dim_provincia) == 52
    print("  OK: 6 tablas extraídas en data/raw")


if __name__ == "__main__":
    main()
