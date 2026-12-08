# graficos.py — guía de uso

`graficos.py` dibuja las figuras del análisis a partir de los JSON que genera `run_all.py`. No calcula nada nuevo: solo lee los resultados.

Con argumentos le dices **qué gráfico** quieres, de **qué variable**, a **qué nivel** (municipio, provincia o CCAA) y de **qué territorios**.

## 1. Antes de empezar

Todo se ejecuta desde `scripts/analysis` y con el Python del venv.

1. Genera los datos, una sola vez o cada vez que cambien los CSV:

   ```powershell
   .\.venv\Scripts\python.exe run_all.py
   ```

2. Lanza un gráfico:

   ```powershell
   .\.venv\Scripts\python.exe graficos.py mapa --variable esfuerzo_pct --nivel provincia
   ```

Si has activado el venv (`.\.venv\Scripts\Activate.ps1`), basta con escribir `python graficos.py ...`.

Los ficheros se guardan en `analysis/figuras/` con un nombre automático, por ejemplo `mapa_esfuerzo_pct_provincia_2024.png`.

Para ver la ayuda:

| Comando | Qué muestra |
|---|---|
| `python graficos.py lista` | Todas las variables disponibles |
| `python graficos.py lista --nivel provincia` | Códigos y nombres de las provincias (también `municipio` o `ccaa`) |
| `python graficos.py <grafico> -h` | Las opciones de un gráfico |

## 2. Estructura de un comando

```
python graficos.py <grafico> [opciones del gráfico] [territorios] [opciones de salida]
```

### Territorios

Lo aceptan `serie`, `ranking`, `distribucion`, `dispersion`, `tijera`, `comprar-alquilar`, `zona-tensionada`, `mercado-alquiler`, `convergencia` y `ccaa`.

| Opción | Qué hace |
|---|---|
| `--municipios M [M ...]` | Código INE (`28079`) o nombre (`Madrid`, `malaga`) |
| `--provincias P [P ...]` | Código (`08`) o nombre (`Barcelona`) |
| `--ccaa C [C ...]` | Código (`13`) o nombre (`Andalucia`, `Comunidad de Madrid`) |
| `--total` | Total de los 102 municipios analizados |

- Los nombres no distinguen tildes ni mayúsculas.
- Si un nombre tiene espacios, va entre comillas: `"Santa Cruz de Tenerife"`.
- `todos` / `todas` selecciona todos los territorios del nivel: `--ccaa todas`.

### Salida (todos los gráficos)

| Opción | Por defecto | Qué hace |
|---|---|---|
| `--salida CARPETA` | `figuras/` | Carpeta de destino |
| `--nombre NOMBRE` | automático | Nombre del fichero, sin extensión |
| `--formato png\|pdf\|svg` | `png` | Para LaTeX conviene `pdf` |
| `--dpi N` | 200 | Resolución |
| `--titulo "..."` | automático | Cambia el título |
| `--ancho`, `--alto` | automático | Tamaño en pulgadas |
| `--sin-fuente` | — | Quita la línea de fuente del pie |
| `--mostrar` | — | Además de guardarlo, abre una ventana |

## 3. Variables

`python graficos.py lista` da la lista completa. Hay cinco familias:

| Familia | Ejemplos | Notas |
|---|---|---|
| **Anuales** | `esfuerzo_pct`, `precio_m2_vivienda`, `alquiler_mensual_medio`, `renta_media_anual_hogar`, `tasa_desempleo`, `poblacion`, `pct_vivienda_turistica` | Un valor por año. Se elige con `--anio`; por defecto, 2024 |
| **Cambios entre dos años** | `crec_alquiler_2017_2024`, `crec_precio_m2_2021_2024`, `dif_esfuerzo_2017_2024_pp`, `brecha_alq_renta_2017_2024_pp` | `crec_` = crecimiento en %. `dif_` y `brecha_` = diferencia en puntos. No llevan `--anio`. En los mapas usan una escala divergente centrada en 0 |
| **Comprar o alquilar (M2)** | `ca:cuota`, `ca:dif_cuota_alquiler`, `ca:esfuerzo_compra_pct`, `ca:anios_ahorro_entrada` | Anuales; llevan el prefijo `ca:` |
| **Tabla de CCAA (M12)** | `ccaa:brecha_ipv_salario_pp`, `ccaa:ipv_base`, `ccaa:salario_medio`, `ccaa:acumulado` | Solo a nivel `ccaa`; llevan el prefijo `ccaa:` |
| **Categóricas** | `perfil` (k-means, M7), `zona` (criterio de esfuerzo de zona tensionada, M4) | Solo a nivel municipio y solo en `mapa` |

> **Ojo con provincias y CCAA:** los valores de provincia y de comunidad salen de agregar **solo los municipios analizados** de esa provincia o CCAA, no la provincia entera. Los mapas lo indican en el pie.
>
> La excepción son las variables `ccaa:`, que vienen de la tabla de hechos por CCAA y sí son de toda la comunidad.

## 4. Gráficos

### `mapa` — mapa de calor (municipio, provincia o CCAA)

Usa las geometrías de `data/geo/municipios.json`; los países vecinos salen de `countries-50m.json`. Canarias aparece desplazada en un recuadro.

| Opción | Qué hace |
|---|---|
| `--variable V` | **Obligatoria** |
| `--nivel municipio\|provincia\|ccaa` | Por defecto, `provincia` |
| `--anio N` | Año, solo en variables anuales |
| `--zona Z` | Encuadra una CCAA o provincia: `Andalucia`, `ccaa:13`, `provincia:Barcelona` |
| `--estilo poligonos\|puntos\|ambos` | Nivel municipio: polígonos del término municipal, puntos o ambos (por defecto, `ambos`) |
| `--etiquetas [valor\|todo]` | Escribe el valor en cada región; con `todo`, también el nombre |
| `--cmap NOMBRE` | Paleta de matplotlib: `YlOrRd`, `viridis`, `RdBu_r`… |
| `--vmin`, `--vmax` | Límites de la escala de color |
| `--tam-punto N` | Tamaño de los puntos a nivel municipio |

```powershell
python graficos.py mapa --variable esfuerzo_pct --nivel municipio
python graficos.py mapa --variable esfuerzo_pct --nivel provincia --anio 2019
python graficos.py mapa --variable crec_alquiler_2017_2024 --nivel ccaa --etiquetas
python graficos.py mapa --variable esfuerzo_pct --nivel municipio --zona Andalucia --etiquetas
python graficos.py mapa --variable perfil --nivel municipio
python graficos.py mapa --variable ccaa:brecha_ipv_salario_pp --nivel ccaa --etiquetas --cmap RdBu_r
```

### `serie` — evolución por años

| Opción | Qué hace |
|---|---|
| `--variable V` | **Obligatoria**; debe ser anual |
| `--indice` | Pasa la serie a índice (primer año = 100) |
| `--marcas` | Sombrea el periodo covid y marca la Ley 12/2023 |

```powershell
python graficos.py serie --variable esfuerzo_pct --total --ccaa Madrid Cataluna Andalucia --marcas
python graficos.py serie --variable alquiler_mensual_medio --municipios Madrid Barcelona Valencia --indice
python graficos.py serie --variable ccaa:ipv_base --ccaa todas
```

### `ranking` — barras con los valores más altos y más bajos

- `--variable` (obligatoria), `--nivel` (por defecto `municipio`), `--anio`.
- `--n N`: cuántos de cada extremo (10). Con un número grande salen todos.
- Los territorios que indiques (`--municipios ...`) se pintan en naranja si aparecen en el ranking.

```powershell
python graficos.py ranking --variable esfuerzo_pct --nivel municipio --n 12
python graficos.py ranking --variable crec_alquiler_2017_2024 --nivel provincia --n 30
```

### `distribucion` — cajas por año (M1)

- `--variable` (obligatoria), `--nivel`.
- `--umbral X`: dibuja una línea de referencia.
- `--marcas`: marca el periodo covid y la Ley 12/2023.
- Los territorios que indiques se dibujan como líneas encima de las cajas.

```powershell
python graficos.py distribucion --variable esfuerzo_pct --municipios Madrid Barcelona Malaga --umbral 30
```

### `dispersion` — nube de puntos entre dos variables (M5)

| Opción | Qué hace |
|---|---|
| `--x V`, `--y V` | **Obligatorias** |
| `--nivel` | Por defecto, `municipio` |
| `--anio` | Año de las variables anuales |
| `--color ninguno\|perfil\|ccaa` | Cómo se colorean los puntos |
| `--etiquetar N` | Nombra los N puntos más alejados de la recta de regresión (6) |

Los territorios que indiques se nombran siempre.

```powershell
python graficos.py dispersion --x crec_alquiler_2017_2024 --y crec_poblacion_2017_2024 --color perfil
python graficos.py dispersion --x precio_m2_vivienda --y renta_media_anual_hogar --anio 2024 --municipios Madrid
```

### `correlaciones` — matriz de correlaciones (M5)

- `--tipo niveles|cambios|parciales`
- `--metodo pearson|spearman`
- `--triangulo`: solo la mitad inferior

```powershell
python graficos.py correlaciones --tipo cambios --metodo spearman --triangulo
```

### `tijera` — índices de alquiler, renta y precio (M3)

Hay un panel por territorio; `--columnas N` fija cuántos paneles van por fila (3).

```powershell
python graficos.py tijera --total --municipios Madrid Barcelona Valencia Malaga Sevilla
```

### `comprar-alquilar` — cuota hipotecaria frente a alquiler (M2)

- Hay un panel por territorio.
- `--resumen`: en lugar de los paneles, un resumen de todos los municipios.

```powershell
python graficos.py comprar-alquilar --resumen
python graficos.py comprar-alquilar --total --municipios Madrid Barcelona Malaga
```

### `zona-tensionada` — simulación del criterio de esfuerzo (M4)

`--anio N` (por defecto, el último).

```powershell
python graficos.py zona-tensionada --anio 2024
```

### `perfiles` — perfiles de municipio (M7)

`--vista centroides|seleccion`.

```powershell
python graficos.py perfiles --vista seleccion
```

### `mercado-alquiler` — alquiler barato (Q1) frente a caro (Q3) (M9)

- `--ventana 2017_2024|2021_2024`
- `--etiquetar N`
- Los municipios que indiques aparecen como líneas en el panel derecho.

```powershell
python graficos.py mercado-alquiler --ventana 2021_2024 --municipios Madrid Barcelona
```

### `convergencia` — ¿suben más los municipios baratos? (M10)

- `--variable alquiler|precio_m2|ambas`
- `--etiquetar N`

```powershell
python graficos.py convergencia --variable alquiler
```

### `ccaa` — comunidades autónomas (M12)

- `--vista indices|brecha|acumulado`
- `--anio`: año de la brecha
- `--columnas N`

```powershell
python graficos.py ccaa --vista indices --ccaa Madrid Cataluna Andalucia
python graficos.py ccaa --vista brecha --anio 2024
python graficos.py ccaa --vista acumulado
```

### `todo` — juego completo para la memoria

Genera unas 30 figuras representativas (mapas, series, rankings y una por módulo):

```powershell
python graficos.py todo
python graficos.py todo --formato pdf --salida ..\..\memoria\figuras
```
