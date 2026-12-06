# Análisis de la vivienda en España — pipeline Python

Implementa `SPECS.md` (secciones 4–8). Todo se reproduce con:

```bash
pip install -r requirements.txt
python run_all.py          # ~85 s
```

Salida: 15 JSON en `web/public/data/`

## Orden de ejecución

| Paso | Script | Qué hace |
|---|---|---|
| 0 | `00_extract.py` | Lee los CSV procesados (mismos datos que carga Pentaho en MySQL) con sus nombres de columna, en minúsculas. Dimensiones desde `referencia_territorial.csv`; `fecha` replicada de `cargar_fecha.ktr`. → `data/raw` |
| 1 | `01_clean.py` | Códigos con ceros, tabla de municipios, comprobaciones de SPECS 5.1, nulos frente a huecos conocidos. → `data/clean`, `reports/data_quality.md` |
| 2 | `02_base_metrics.py` | Panel derivado, crecimientos (`crec_*`, `dif_*_pp`, `brecha_*`) y agregados por provincia, CCAA y total (5.2). → `data/derived` |
| M1–M5, M7, M9, M10, M12 | `modules/mXX_*.py` | Un script por módulo de la sección 6 (M6, M8, M11 y M13 se retiraron en dic. 2026). Cada uno escribe su resultado en `data/results/` y un informe en `reports/`. |
| 8 | `99_export.py` | `meta.json`, `municipios.json`, `generado`/`version`, validación con jsonschema, control de NaN y de códigos de 4 dígitos, tamaños. |

Todos los parámetros y supuestos están en `config.py`; el diccionario de variables (etiquetas, unidades, redondeo, regla de agregación) en `variables.py`.
