<!-- generado 2026-12-05 por el pipeline de análisis -->

# M5 — Correlaciones

- Pares: niveles 66, cambios 45, parciales 78; mecánicos: 23.

## Referencias

- **m05_cambios_poblacion**: obtenido 0.615 · esperado 0.62 (±0.01) → **OK** — crec_alquiler_2017_2024 vs crec_poblacion_2017_2024
- **m05_cambios_renta**: obtenido 0.39 · esperado 0.39 (±0.01) → **OK** — crec_alquiler_2017_2024 vs crec_renta_2017_2024
- **m05_turisticas_nivel**: obtenido 0.329 · esperado 0.33 (±0.01) → **OK** — crec_alquiler_2017_2024 vs pct_vivienda_turistica (nivel 2024)
- **m05_turisticas_variacion**: obtenido 0.133 · esperado 0.13 (±0.01) → **OK** — crec_alquiler_2017_2024 vs dif_turisticas_2020_2024_pp
- **m05_parcial_alquiler_centros_hab**: obtenido -0.217 · esperado -0.22 (±0.01) → **OK** — alquiler_mensual_medio vs centros_por_100k_hab, parcial | log(población); sin controlar r = -0.231

## Niveles 2024: pares no mecánicos más fuertes (Pearson)

| x | y | r | spearman | n |
|---|---|---|---|---|
| alquiler_mensual_medio | alquiler_anual_m2_medio | 0.946 | 0.948 | 102 |
| precio_m2_vivienda | alquiler_anual_m2_medio | 0.914 | 0.925 | 102 |
| precio_m2_vivienda | alquiler_mensual_medio | 0.888 | 0.898 | 102 |
| alquiler_mensual_medio | anios_renta_compra | 0.855 | 0.862 | 102 |
| alquiler_anual_m2_medio | anios_renta_compra | 0.845 | 0.837 | 102 |
| alquiler_mensual_medio | renta_media_anual_hogar | 0.816 | 0.712 | 102 |
| alquiler_anual_m2_medio | renta_media_anual_hogar | 0.724 | 0.717 | 102 |
| precio_m2_vivienda | renta_media_anual_hogar | 0.661 | 0.684 | 102 |
| precio_m2_vivienda | esfuerzo_pct | 0.641 | 0.720 | 102 |
| alquiler_mensual_medio | rentabilidad_bruta_alquiler | -0.618 | -0.609 | 102 |

## Cambios: pares no mecánicos más fuertes (Pearson)

| x | y | r | spearman | n |
|---|---|---|---|---|
| crec_alquiler_2017_2024 | crec_alquiler_m2_2017_2024 | 0.949 | 0.934 | 101 |
| crec_poblacion_2017_2024 | dif_unipersonales_2017_2024_pp | -0.742 | -0.806 | 102 |
| crec_alquiler_m2_2017_2024 | dif_esfuerzo_2017_2024_pp | 0.627 | 0.577 | 101 |
| crec_alquiler_2017_2024 | crec_poblacion_2017_2024 | 0.615 | 0.752 | 101 |
| crec_precio_m2_2017_2024 | crec_alquiler_2017_2024 | 0.600 | 0.549 | 101 |
| crec_precio_m2_2017_2024 | crec_alquiler_m2_2017_2024 | 0.581 | 0.540 | 101 |
| crec_alquiler_m2_2017_2024 | crec_poblacion_2017_2024 | 0.579 | 0.684 | 101 |
| dif_extranjeros_2017_2024_pp | dif_esfuerzo_2017_2024_pp | 0.577 | 0.530 | 101 |
| crec_alquiler_2017_2024 | dif_extranjeros_2017_2024_pp | 0.557 | 0.437 | 101 |
| crec_alquiler_2017_2024 | dif_unipersonales_2017_2024_pp | -0.555 | -0.641 | 101 |

## Parciales (| log población): pares no mecánicos más fuertes (Pearson)

| x | y | r | spearman | n |
|---|---|---|---|---|
| alquiler_mensual_medio | alquiler_anual_m2_medio | 0.943 | 0.940 | 102 |
| precio_m2_vivienda | alquiler_anual_m2_medio | 0.905 | 0.921 | 102 |
| precio_m2_vivienda | alquiler_mensual_medio | 0.880 | 0.893 | 102 |
| alquiler_mensual_medio | anios_renta_compra | 0.846 | 0.865 | 102 |
| alquiler_anual_m2_medio | anios_renta_compra | 0.836 | 0.836 | 102 |
| alquiler_mensual_medio | renta_media_anual_hogar | 0.812 | 0.663 | 102 |
| alquiler_anual_m2_medio | renta_media_anual_hogar | 0.718 | 0.658 | 102 |
| precio_m2_vivienda | renta_media_anual_hogar | 0.649 | 0.649 | 102 |
| precio_m2_vivienda | esfuerzo_pct | 0.621 | 0.695 | 102 |
| alquiler_mensual_medio | rentabilidad_bruta_alquiler | -0.587 | -0.581 | 102 |
