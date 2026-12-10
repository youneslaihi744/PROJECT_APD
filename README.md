# Análisis de la Vivienda


# Nulos

1. - [X] Usar años a partir de 2017 hasta 2024, menor cantidad de nulos.
2. - [ ] Los municipios que no son del régimen común, tienen la mayor cantidad de nulos.
3. - [ ] No está el índice IPVA ni los cuartiles del País Vasco.
4. - [ ]  No usar columnas censo para el análisis. 
5.  - [X] 7026 interpolar precio medio metro cuadrado y precio medio unifamiliar
6. - [X] Borrar estos municipios : 22125 4102 8102 18021 8172 38028 41059 28113 28013 28014 , nulos  tasa_empleo, actividad_economica, desempleo y infracciones penales
7. - [ ] Investigar nulos de la fila 6 para la memoria 
8. -  [X] Sacar diseño lógico. 

# Estructura del repositorio

Este repositorio contiene el trabajo completo del proyecto: los datos originales, las transformaciones de Pentaho que los limpian, el almacén de datos, el análisis en Python y la web con los resultados (publicada en [project-apd-two.vercel.app](https://project-apd-two.vercel.app)).

El flujo del trabajo sigue este orden: los datos originales (`src_csv`) se limpian con Pentaho (`pentaho`), se guardan como CSV procesados y se cargan en el almacén de datos (`scripts/SQL_scripts`). Después se analizan con Python (`scripts/analysis`) y los resultados se muestran en la web (`web`).

```
PROJECT_APD-main/
├── README.md
├── diseños/                          # esquemas del almacén de datos
│   ├── conceptual.png
│   └── logico.PNG
├── src_csv/                          # todos los datos
│   ├── (CSV y Excel originales)      #   ficheros descargados de INE, Banco de España, Nastat, EMAL...
│   ├── Hospital_csv/                 #   Catálogo Nacional de Hospitales (un fichero por año)
│   ├── tablas-referencia/            #   tablas propias de códigos y nombres (municipios, provincias, CCAA)
│   ├── processed_csv/                #   resultado de las transformaciones de Pentaho
│   └── tablas-final/                 #   tablas de hechos que se cargan en el almacén
├── pentaho/
│   ├── transformaciones/             # un .ktr por cada bloque de datos
│   │   ├── aspectos_economicos/
│   │   ├── aspectos_sociales/
│   │   ├── demografia/
│   │   ├── turismo/
│   │   ├── centro_sanitarios/
│   │   ├── viviendas_ccaa/
│   │   ├── fact_vivienda/            #   tabla de hechos de municipios
│   │   ├── fact_vivienda_ccaa/       #   tabla de hechos de comunidades
│   │   └── cargar_dimensiones/       #   dimensiones de región y fecha
│   └── jobs/                         # flujos que encadenan transformaciones (subir_db.kjb, demografía)
├── scripts/
│   ├── SQL_scripts/                  # creación de las tablas del almacén en MySQL
│   ├── deteccion_outliers/           # detección de valores atípicos (Python)
│   ├── transformacion-datos-enriquecimiento/  # tripletas schema.org y enlace con Wikidata
│   └── analysis/                     # pipeline de análisis en Python (run_all.py)
│       ├── modules/                  #   un script por pregunta del análisis
│       ├── reports/                  #   informes en markdown
│       └── data/                     #   geometrías de apoyo
├── outliers/                         # CSV con los valores atípicos marcados
├── web/                              # web con mapa y gráficos (Vite + TypeScript + D3)
│   ├── src/                          #   código de la web
│   └── public/data/                  #   JSON generados por el análisis
└── img/                              # capturas de las transformaciones usadas en este README
```

| Carpeta | Qué contiene |
|---|---|
| `diseños` | Diseño conceptual y lógico del almacén de datos. |
| `src_csv` | Datos originales, tablas de referencia, CSV ya procesados y las tablas de hechos finales. |
| `pentaho` | Transformaciones (`.ktr`) y jobs (`.kjb`) para limpiar, unir y cargar los datos. Se explican más abajo. |
| `scripts/SQL_scripts` | Scripts SQL que crean las dimensiones y las tablas de hechos. |
| `scripts/deteccion_outliers` | Script que busca valores atípicos con IQR, Isolation Forest, LOF y DBSCAN. |
| `scripts/transformacion-datos-enriquecimiento` | Cuaderno que transforma la tabla de comunidades a tripletas con schema.org (`.ttl`) y las enlaza con Wikidata. |
| `scripts/analysis` | Cálculo de los indicadores (esfuerzo, comprar o alquilar, zona tensionada...) y exportación a JSON para la web. |
| `outliers` | Resultado de la detección de atípicos sobre las tablas de hechos. |
| `web` | Aplicación web con el mapa de España y los gráficos. |
| `img` | Imágenes de los flujos de Pentaho que se enseñan en este README. |

---

# Diseño del almacén de datos

## Diseño conceptual

El diseño conceptual implementa un esquema de **constelación de hechos**, para mantener el mismo nivel de granularidad en cada tabla, ya que hay datos del análisis que solo están disponibles a nivel de comunidad autónoma. El esquema tiene **dos tablas de hechos** a nivel de año: una para municipios y otra para comunidades autónomas.

![Diseño conceptual del almacén de datos](dise%C3%B1os/conceptual.png)

## Diseño lógico

El principal cambio respecto al conceptual es que la dimensión región se divide en **tres tablas jerarquizadas** (municipio, provincia y comunidad autónoma). Así, tanto el código de municipio como el de comunidad son clave primaria de su propia tabla y las tablas de hechos pueden referenciarlos.

![Esquema lógico del almacén de datos](dise%C3%B1os/logico.PNG)

---

# Transformaciones de Pentaho (PDI / Kettle)

En este proyecto usamos **Pentaho Data Integration** para limpiar y preparar los datos que descargamos de las fuentes oficiales (INE y otras) antes de cargarlos en las tablas finales. Cada bloque de datos tiene su propia transformación (`.ktr`), y aquí se explica qué hace cada una, con una captura del flujo y los pasos debajo.

## Índice

1. [Cómo funcionan las transformaciones](#1-cómo-funcionan-las-transformaciones)
2. [Aspectos económicos](#2-aspectos-económicos)
3. [Aspectos sociales](#3-aspectos-sociales)
4. [Demografía](#4-demografía)
5. [Turismo](#5-turismo)
6. [Centros sanitarios](#6-centros-sanitarios)
7. [Viviendas por CCAA](#7-viviendas-por-ccaa)
8. [Tabla de hechos de vivienda (municipios)](#8-tabla-de-hechos-de-vivienda-municipios)
9. [Carga de dimensiones](#9-carga-de-dimensiones)

---

## 1. Cómo funcionan las transformaciones

Todas siguen más o menos la misma receta:

```
CSV original  →  filtrar  →  quedarse con las columnas útiles  →  ordenar  →  pivotar  →  poner el código INE  →  CSV limpio
```

- **Entrada:** CSV descargados tal cual de la fuente.
- **Salida:** CSV limpios en `csv transformados/`, con separador `;` y codificación UTF-8.
- **Clave común:** todos los territorios se identifican con su `Codigo_INE` (5 dígitos para municipios y 2 para comunidades autónomas), lo que permite cruzar después unas tablas con otras.
- **Datos que faltan:** el INE los marca con `..`, y siempre se filtran antes de seguir.
- **Pivotar (des-normalizar):** los CSV del INE traen una fila por indicador. Nosotros lo pasamos a una fila por territorio y año con una columna por indicador.

---

## 2. Aspectos económicos

Este apartado tiene dos transformaciones. La primera prepara cuatro ficheros a partir de los datos del INE, y la segunda los une con otros datos de vivienda a nivel de comunidad autónoma.

```
aspectos_economicos.ktr   →   ipv.csv, ipva.csv, salario_medio.csv, aspectos_economicos.csv
vivienda_ccaa.ktr         →   vivienda_caa.csv
```

### 2.1 `aspectos_economicos.ktr`

Contiene **cuatro flujos independientes**.

#### Aspectos económicos (municipios)

![Flujo aspectos económicos](img/aspectos_economicos.png)

1. **Filtrar:** se quedan tres indicadores (tasa de desempleo, tasa de actividad y renta neta media anual de los hogares). Se descartan las filas sin municipio y los valores `..`.
2. **Seleccionar y ordenar:** se conservan municipio, indicador, periodo y valor. El valor pasa a número (coma decimal y punto de miles) y se ordena por municipio y año.
3. **Des-normalizar:** los indicadores pasan de filas a columnas. Queda una fila por municipio y año.
4. **Calcular `Tasa_empleo`:** no viene en los datos. Se calcula como `actividad × (1 − desempleo/100)` y se redondea a 2 decimales.
5. **Buscar el código:** se cruza el nombre del municipio con `referencia_municipios.csv` para obtener su `Codigo_INE`.
6. **Guardar** `Codigo_INE`, `Periodo`, `Tasa_desempleo`, `Tasa_actividad_economica`, `Renta_medio_anual_por_hogar` y `Tasa_empleo`.

#### Salario medio (CCAA)

![Flujo salario medio](img/salario_medio.png)

1. **Filtrar:** ambos sexos, todas las edades, sin la fila "Total Nacional" y sin valores `..`.
2. **Seleccionar y ordenar** por comunidad y año.
3. **Des-normalizar:** queda una columna `Salario_medio` por comunidad y año.
4. **Buscar el código** por nombre en `referencia_ccaa.csv`.
5. **Guardar** `Codigo_INE`, `Periodo` y `Salario_medio`.

#### IPVA, índice de precios de vivienda en alquiler (municipios)

![Flujo IPVA](img/ipva.png)

1. **Filtrar:** solo el tipo de dato "Índice" y sin el total nacional.
2. **Seleccionar, ordenar y des-normalizar:** una fila por municipio y año con la columna `Indice`.
3. **Sacar el código con un script:** el municipio viene como `"02003 Albacete"`, así que se cogen los 5 primeros dígitos. Aquí no se busca por nombre porque el cruce fallaba.
4. **Quitar los "Resto de...":** no tienen código y se eliminan.
5. **Guardar** `Codigo_INE`, `Periodo` e `Indice`.

#### IPV, índice de precios de vivienda (CCAA)

![Flujo IPV](img/ipv.png)

1. **Filtrar:** vivienda "General" (nueva y de segunda mano), dato **media anual** y sin "Nacional".
2. **Seleccionar y ordenar** por comunidad y año. No hace falta pivotar porque solo queda un dato.
3. **Sacar el código con un script:** el nombre viene como `"01 Andalucía"` y se cogen los 2 primeros dígitos.
4. **Guardar** `Codigo_INE`, `Periodo` e `Indice_IPV`.

### 2.2 `vivienda_ccaa.ktr`

![Flujo vivienda CCAA](img/vivienda_ccaa.png)

Junta en **una sola tabla por CCAA y año** cuatro fuentes ya preparadas: `ipv.csv`, `salario_medio.csv`, `viviendas_terminadas.csv` y `saldo.csv`.

1. **Leer** los cuatro CSV de `csv transformados/`.
2. **Ordenar** cada fuente por comunidad y año. Es obligatorio para poder unirlas.
3. **Unir las cuatro** (*Multiway merge join*, `FULL OUTER`) por comunidad y año. Con la unión completa no se pierde ninguna fila aunque una fuente no tenga ese año.
4. **Seleccionar columnas:** `Codigo_INE`, `Periodo`, `Indice_IPV`, `Salario_medio`, `viviendas_terminadas` y `Saldo_total`.
5. **Calcular `ratio_viviendas_saldo`:** viviendas terminadas dividido entre el saldo migratorio, con 3 decimales. Solo se calcula si ambos datos existen y el saldo no es 0.
6. **Filtrar años:** nos quedamos con los años 2017 al 2024
7. **Guardar** en `vivienda_caa.csv`.

---

## 3. Aspectos sociales

Este apartado tiene tres transformaciones que se ejecutan en cadena. La primera completa los huecos de alquiler del INE con fuentes forales, la segunda pasa los indicadores a columnas y la tercera pone el código INE y calcula indicadores nuevos.

```
complementar_alquiler_aspectos_sociales.ktr        →   aspectos_sociales_completo.csv
aspectos_sociales_a_columnas.ktr                   →   aspectos_sociales_columnas.csv
aspectos_sociales_extraccion_caracteristicas.ktr   →   aspectos_sociales.csv
```

### 3.1 `complementar_alquiler_aspectos_sociales.ktr`

![Flujo complementar alquiler](img/complementar_alquiler.png)

El INE no publica el alquiler de los municipios de régimen foral (Navarra y País Vasco), así que esos datos se toman de **Nastat** (Navarra) y de la **EMAL** (Gobierno Vasco).

1. **Leer** cinco entradas: el CSV del INE `aspectos_sociales.csv`, los dos Excel de Nastat (alquiler mensual y por m², 2021-2024) y las hojas `T2.2` (renta mensual) y `T2.3` (renta por m²) del Excel de la EMAL (2016-2025).
2. **Filtrar:** de Nastat solo Pamplona y de la EMAL solo Vitoria-Gasteiz, Irun, Donostia/San Sebastián y Bilbao.
3. **Pivotar años a filas** (*Normalizar*): cada Excel trae una columna por año y pasa a una fila por año. En Nastat la columna se llama `Media_2021`, `P25_2021`… y se separa en `Periodo` y `Medida`.
4. **Traducir al indicador del INE:** `Media`, `Mediana`, `P25` y `P75` pasan al nombre exacto del indicador del INE (por ejemplo, `Alquiler mensual medio (Euros)`). De la EMAL solo se usa la media.
5. **Añadir constantes:** factor, decimales y fuente. Las fuentes dan el alquiler por m² **mensual** y el INE lo da **anual**, así que se multiplica por 12 y se deja con 1 decimal. El alquiler mensual se deja igual y sin decimales.
6. **Unificar nombres:** `Pamplona` pasa a `Pamplona/Iruña` y `Donostia / San Sebastian` a `Donostia/San Sebastián`, como en el INE.
7. **Convertir y dar formato:** se descartan los nulos, se aplica el factor, se redondea y el número se escribe con punto de miles, igual que en el CSV del INE. Los valores añadidos se guardan además en `aspectos_sociales_alquiler_complementos.csv` como registro.
8. **Rellenar huecos:** se cruza el CSV del INE por municipio, indicador y año, y **solo se sustituyen las celdas `..`**. Las celdas vacías de 2010 y 2025 están vacías para todos los municipios y no se tocan.
9. **Guardar** con las mismas columnas que el original en `aspectos_sociales_completo.csv`.

### 3.2 `aspectos_sociales_a_columnas.ktr`

![Flujo aspectos sociales a columnas](img/aspectos_sociales_a_columnas.png)

1. **Leer** `aspectos_sociales_completo.csv`.
2. **Limpiar con un script:** las filas sin municipio pasan a `Total Nacional`. El valor pasa a número (punto de miles y coma decimal), y `..` o vacío quedan como nulo.
3. **Ordenar** por municipio y año.
4. **Des-normalizar:** los 23 indicadores pasan a columnas. Incluyen hogares, viviendas, precios de venta, alquiler mensual y por m² (media, mediana y cuartiles) y delitos.
5. **Interpolar Eivissa (07026) con una clase Java:** faltan `precio_medio_unifamiliar` y `precio_m2_unifamiliar` en 2019, 2022 y 2023. Se rellenan con interpolación lineal entre el año anterior y el siguiente con dato (2018-2020 y 2021-2024), redondeando a euros enteros.
6. **Guardar** en `aspectos_sociales_columnas.csv`.

### 3.3 `aspectos_sociales_extraccion_caracteristicas.ktr`

![Flujo extracción características](img/aspectos_sociales_extraccion.png)

1. **Leer** `aspectos_sociales_columnas.csv`.
2. **Borrar columnas** que no se usan: viviendas según Catastro y según Censo, tamaño medio del hogar, delitos contra la libertad sexual y robos y hurtos.
3. **Quitar** la fila `Total Nacional`.
4. **Buscar el código** por nombre en `referencia_territorial.csv`.
5. **Resolver excepciones:** los municipios que no encuentran código porque su nombre está escrito de otra forma se buscan en `equivalencias_manuales.csv`. Después se vuelven a juntar los dos flujos.
6. **Calcular indicadores inmobiliarios:**
   - `rentabilidad_bruta_alquiler` = alquiler anual por m² / precio por m² × 100
   - `ratio_precio_alquiler` = precio por m² / alquiler anual por m² (años de alquiler para pagar la vivienda)
   - `dispersion_mensual` = Q3 − Q1 del alquiler mensual, y `dispersion_mensual_relativa` = dispersión / mediana
   - `dispersion_anual_m2` y `dispersion_anual_m2_relativa`: lo mismo con el alquiler anual por m²
7. **Guardar** `cod_municipio`, `Periodo`, los indicadores y los nuevos cálculos en `aspectos_sociales.csv`.

---

## 4. Demografía

Este apartado tiene tres transformaciones y un job que repite la segunda.

```
Transformacion-Demografia-Enriquecimiento-1.ktr   →   población INE + Kaggle cruzadas
Transformacion-Demografia-Resolver-Nulos-2.ktr    →   nulos imputados (se ejecuta en bucle)
Job-Resolver-Nulos-Demografia-3.kjb               →   repite la transformación 2 hasta 10 veces
Trasnformaciones-Normalizarcion-Final-4.ktr       →   demografia.csv
```

### 4.1 `Transformacion-Demografia-Enriquecimiento-1.ktr`

![Flujo demografia](img/Transformacion-Demografia-Enriquecimiento-1.PNG)

1. **Leer** los dos CSV de distinta procedencia: uno del **INE** (nivel municipal) y otro de **Kaggle** (nivel provincial).
2. **Limpiar y filtrar el CSV del INE:** mediante **Selecciona/Renombra valores** se eliminan la columna `Total Nacional` y `sexo`; con **Filtrar filas** se descartan los valores nacionales (deducibles desde los municipios) y el desglose por género.
3. **Ingeniería de características (INE):** se aplica **Des-Normalización de fila** sobre `Indicadores` para obtener `Poblacion` y `Porcenaje_Poblacion_extranjera`, y se calcula `Personas_extranjeras` por año y municipio. Con **Valor JavaScript modificado** se crea además la columna `Provincia` según el municipio para el cruce posterior.
4. **Limpiar y filtrar el CSV de Kaggle:** con **Selecciona/Renombra valores** se quitan `Sex` y `Age_(five_year_groups)`; mediante **Filtrar filas** se eliminan totales nacionales, desgloses no totales de edad/sexo y filas de nacionalidad española (calculables restando la población extranjera al total).
5. **Ingeniería de características (Kaggle):** se desnormaliza `Spaniards/Foreigners` para extraer `Personas_extranjeras_provincia` y `Poblacion_provincia`, y se deriva `Porcentaje_poblacion_extranjera_provincia`.
6. **Cruzar y enriquecer datos:** mediante **Búsqueda en flujo de datos** por `Provincia` y `Periodo` se enlazan ambos flujos para que una transformación posterior pueda imputar faltantes del INE con datos provinciales de Kaggle.
7. **Normalizar códigos:** se usa otra **Búsqueda en flujo de datos** para mapear los nombres de municipios a su código de referencia y **Valor JavaScript modificado** para asignar el código de provincia.

### 4.2 `Transformacion-Demografia-Resolver-Nulos-2.ktr`

![Flujo demografia](img/Transformacion-Demografia-Resolver-Nulos-2.PNG)

1. **Leer** el CSV de entrada y calcular valores de filas anteriores y siguientes mediante **Analytic query**.
2. **Estimar valores provinciales faltantes:** si **Poblacion_provincia** o **Personas_extranjeras_provincia** son nulos, se calculan a partir del crecimiento logarítmico entre el año anterior y el de cinco periodos atrás.
3. **Imputar valores municipales faltantes:** si **Poblacion** o **Personas_extranjeras** son nulos, primero se aplica interpolación lineal entre el año anterior y el siguiente; si no es posible, se estima usando la proporción del municipio respecto a la provincia en el año anterior multiplicada por el valor provincial.
4. **Recalcular proporciones:** cuando falta **Porcentaje_Poblacion_extranjera** o **Porcentaje_poblacion_extranjera_provincia** y existen los datos base con denominador distinto de cero, se recalculan sus porcentajes.
5. **Limpiar y guardar:** mediante **Selecciona/Renombra valores** (**Eliminamos valores siguientes y anteriores**) se eliminan las columnas auxiliares de apoyo y se guarda el resultado con **Salida Fichero de Texto**.

### 4.3 `Job-Resolver-Nulos-Demografia-3.kjb`

![Flujo demografia](img/Job-Resolver-Nulos-Demografia.PNG)

1. **Ejecutar en bucle** la transformación de eliminación de nulos sobre el mismo archivo hasta **10 veces** en secuencia, cubriendo el máximo de nulos encadenados en **Poblacion** y **Personas_extranjeras**.

### 4.4 `Trasnformaciones-Normalizarcion-Final-4.ktr`

![Flujo demografia](img/transformacion-Demografia-Normalizacion.PNG)

1. **Eliminar columnas provinciales** y dejar únicamente los campos necesarios para cargar los datos en el almacén de datos.

---

## 5. Turismo

Una sola transformación que pasa el porcentaje mensual de viviendas turísticas del INE a una media anual por municipio.

```
Transformacion-Turismo.ktr   →   turismo-final.csv
```

### 5.1 `Transformacion-Turismo.ktr`

![Transformacion turismo](img/transformacion-turismo.PNG)

1. **Leer** los datos de entrada desde **Entrada Fichero de Texto** y filtrar para eliminar registros de comunidades y provincias mediante **ELIMINAR valones de comunidades y provincias**.
2. **Transformar campos con JavaScript:** en **Valor JavaScript modificado** se extrae el año de **Periodo** (por ejemplo, `"2021M02"` pasa a `2021`) y se limpia el código numérico inicial de **Municipios** (por ejemplo, `"04001 Abla"` queda como `"Abla"`), todo mediante expresiones regulares.
3. **Ordenar y agrupar:** mediante **Ordenar filas 2** se ordena de forma ascendente por **Municipios** y **Periodo**, y con **Agrupar por** se calcula la **Media** de **Total** para cada combinación de **Municipios** y **Periodo**.
4. **Preparar y ordenar para el cruce:** con **Selecciona/Renombra valores** se renombra **Municipios** a **cod_municipio** (manteniendo **Periodo** y **Total**), y se ordena de nuevo con **Ordenar filas**.
5. **Cruzar con tabla de referencia:** se lee **referencia_municipios.csv** desde **Entrada Fichero de Texto 2** y mediante **Búsqueda en flujo de datos** se asocia el código de municipio correspondiente.
6. **Seleccionar columnas y guardar:** con **Selecciona/Renombra valores 2** se dejan **Periodo**, **Total** y el código de municipio (**Municipio** renombrado a **cod_municipio**) y se exporta el resultado mediante **Salida Fichero de Texto 2 2**.

---

## 6. Centros sanitarios

Cuenta los hospitales de cada municipio y año a partir del **Catálogo Nacional de Hospitales** (un fichero `CNH_AAAA` por año). Unos años vienen en Excel (`.xlsx`) y otros en Access (`.mdb`), así que hay una transformación para cada formato y dos jobs que deciden cuál usar.

```
procesar_hospitales.kjb
 ├─ listar_ficheros_hospital.ktr               →   lista de ficheros CNH_AAAA
 ├─ procesar_fichero_hospital.kjb              (se ejecuta una vez por fichero)
 │    ├─ centros_sanitarios_municipio.ktr      (.xlsx)  →  centros_sanitarios_AAAA.csv
 │    └─ centros_sanitarios_municipio_mdb.ktr  (.mdb)   →  centros_sanitarios_AAAA.csv
 └─ unir_centros_sanitarios.ktr                →   centros_sanitarios_todos.csv
```

### 6.1 `procesar_hospitales.kjb`

![Job procesar hospitales](img/procesar_hospitales.png)

1. **Listar ficheros:** ejecuta `listar_ficheros_hospital.ktr`.
2. **Procesar cada fichero:** lanza `procesar_fichero_hospital.kjb` una vez por cada fila de la lista y le pasa `ANIO`, `EXTENSION` y `FICHERO`.
3. **Unir:** al terminar ejecuta `unir_centros_sanitarios.ktr`.

### 6.2 `listar_ficheros_hospital.ktr`

1. **Buscar ficheros** en `Hospital_csv/` que cumplan el patrón `CNH_AAAA.xlsx` o `CNH_AAAA.mdb`.
2. **Sacar el año** de los caracteres 5 a 8 del nombre.
3. **Ordenar** por año y **pasar las filas al job** con `ANIO`, `EXTENSION` y `FICHERO`.

### 6.3 `procesar_fichero_hospital.kjb`

1. **Escribir en el log** qué fichero se procesa.
2. **Comprobar la extensión:** si es `xlsx` ejecuta `centros_sanitarios_municipio.ktr`, si es `mdb` ejecuta `centros_sanitarios_municipio_mdb.ktr`, y si es otra cosa lo indica en el log y lo ignora.

### 6.4 `centros_sanitarios_municipio.ktr` (Excel)

![Flujo centros sanitarios xlsx](img/centros_sanitarios_xlsx.png)

1. **Leer** dos hojas del Excel del año: `MUNICIPIOS` (todos los códigos de municipio) y `DIRECTORIO DE HOSPITALES` (columnas F a H).
2. **Localizar el código del municipio:** según el año está en la columna H o en la F. Si H tiene 6 dígitos se usa H y, si no, F.
3. **Contar hospitales** por municipio (*Agrupar por*, contar filas).
4. **Cruzar** el recuento con la lista completa de municipios.
5. **Quitar el último dígito:** el código del catálogo tiene 6 cifras (5 del INE y 1 de control) y se deja en las 5 del `Codigo_INE`.
6. **Añadir `Periodo`** a partir de la variable `ANIO`, ordenar por municipio y **guardar** `centros_sanitarios_AAAA.csv`.

### 6.5 `centros_sanitarios_municipio_mdb.ktr` (Access)

![Flujo centros sanitarios mdb](img/centros_sanitarios_mdb.png)

Hace lo mismo que la anterior, con tres diferencias:

1. **Leer** las tablas `CH_CATALOGO` (hospitales) y `CH_MUNICIPIOS` de la base de datos Access.
2. **Descartar hospitales cerrados** (`CERRADO = N`).
3. **Rellenar con ceros a la izquierda** hasta 6 cifras, porque Access pierde el cero inicial de los códigos (por ejemplo, `1001` pasa a `001001`).

### 6.6 `unir_centros_sanitarios.ktr`

1. **Leer** todos los `centros_sanitarios_AAAA.csv` de `Results/`.
2. **Ordenar** por municipio y año.
3. **Guardar** `CodMun`, `Periodo` y `num_centros_sanitarios` en `centros_sanitarios_todos.csv`.

---

## 7. Viviendas por CCAA

Dos transformaciones con el mismo flujo: una para el parque de viviendas y otra para las viviendas terminadas. La segunda la usa `vivienda_ccaa.ktr` ([apartado 2.2](#22-vivienda_ccaaktr)).

```
numero_vivienda_ccaa.ktr   →   numero_viviendas_ccaa.csv
viviendas_terminadas.ktr   →   viviendas_terminadas.csv
```

### 7.1 `numero_vivienda_ccaa.ktr` y `viviendas_terminadas.ktr`

![Flujo viviendas CCAA](img/viviendas_ccaa.png)

1. **Leer el Excel:** hoja `Tabla 1` para el número de viviendas (2001-2025) y hoja `Tabla 3.2.` para las viviendas terminadas (1991-2025). Hay una fila por comunidad y una columna por año.
2. **Corregir el nombre:** `Comunidad Valenciana` pasa a `Comunitat Valenciana`, como en la tabla de referencia.
3. **Crear una clave de cruce:** en el Excel y en `referencia_ccaa.csv` se quitan todos los caracteres que no son letras (espacios, comas, barras…) y se pasa a minúsculas. Así el cruce no falla por cómo esté escrito el nombre.
4. **Buscar el código** `CodCCAA` con esa clave.
5. **Pivotar años a filas** (*Normalizar*): queda una fila por comunidad y año.
6. **Guardar** `CodCCAA`, `Periodo` y `numero_viviendas` o `viviendas_terminadas`. El filtro de años 2017-2024 se aplica después, en `vivienda_ccaa.ktr`.

---

## 8. Tabla de hechos de vivienda (municipios)

Junta todos los CSV municipales ya limpios en la tabla de hechos final y la carga en la base de datos.

```
unificar_fact_vivienda_municipio.ktr   →   fact_vivienda_municipio.csv  +  tabla fact_vivienda
```

### 8.1 `unificar_fact_vivienda_municipio.ktr`

![Flujo fact vivienda](img/fact_vivienda.png)

1. **Leer** los seis CSV de `processed_csv/`: `aspectos_sociales`, `aspectos_economicos`, `demografia`, `ipva`, `turismo-final` y `centros_sanitarios`.
2. **Unir:** se parte de `aspectos_sociales` y se van añadiendo las demás fuentes con *Búsqueda en flujo de datos* por `cod_municipio` y `Periodo`. Algunas columnas se renombran por el camino, por ejemplo `Renta_medio_anual_por_hogar` → `renta_media_anual_hogar`, `Indice` → `indice_ipva` y `Total` → `pct_vivienda_turistica`.
3. **Ordenar** por municipio y año.
4. **Calcular indicadores de asequibilidad:**
   - `esfuerzo` = alquiler mensual medio × 12 / renta media anual del hogar
   - `esfuerzo_q1` = primer cuartil del alquiler × 12 / renta media anual del hogar
   - `anios_renta_compra` = precio medio de la vivienda / renta media anual del hogar
5. **Filtrar:** solo años 2017-2024, y se excluyen los 10 municipios con nulos en empleo, actividad, desempleo e infracciones (`22125`, `4102`, `8102`, `18021`, `8172`, `38028`, `41059`, `28113`, `28013` y `28014`).
6. **Guardar** en `tablas-final/fact_vivienda_municipio.csv` y **cargar** en la tabla `fact_vivienda` (conexión `aiven-universidad`). En la carga algunas columnas cambian de nombre, por ejemplo `num_hogares` → `num_total_hogares`.

---

## 9. Carga de dimensiones

Cuatro transformaciones que crean las tablas de dimensión del almacén de datos. Las tres territoriales salen de `referencia_territorial.csv`, que tiene una fila por municipio con su provincia y su comunidad.

```
cargar_dim_ccaa.ktr        →   tabla dim_ccaa
cargar_dim_provincia.ktr   →   tabla dim_provincia
cargar_dim_municipio.ktr   →   tabla dim_municipio
cargar_fecha.ktr           →   tabla fecha
```

### 9.1 `cargar_dim_ccaa.ktr`

![Flujo dim_ccaa](img/dim_ccaa.png)

1. **Leer** `referencia_territorial.csv` y quedarse con `cod_ccaa` y `ccaa`.
2. **Añadir el régimen fiscal con un script:** `regimen_foral` es verdadero para Navarra y País Vasco, y `regimen_comun` lo es para el resto.
3. **Ordenar y quitar duplicados:** el fichero repite la comunidad en cada municipio y aquí queda una fila por comunidad.
4. **Cargar** en `dim_ccaa`.

### 9.2 `cargar_dim_provincia.ktr`

1. **Leer** `referencia_territorial.csv` y quedarse con `cod_provincia`, `provincia` y `cod_ccaa` (clave hacia `dim_ccaa`).
2. **Ordenar y quitar duplicados:** queda una fila por provincia.
3. **Cargar** en `dim_provincia`.

### 9.3 `cargar_dim_municipio.ktr`

1. **Leer** `referencia_territorial.csv` y quedarse con `cod_municipio`, `municipio` y `cod_provincia` (clave hacia `dim_provincia`).
2. **Cargar** en `dim_municipio`. No hace falta quitar duplicados porque ya hay una fila por municipio.

### 9.4 `cargar_fecha.ktr`

![Flujo fecha](img/fecha.png)

1. **Generar los años:** 17 filas con una secuencia de 2010 a 2026 en el campo `periodo`.
2. **Añadir indicadores con un script:** `covid` para 2019-2022 y `ley_vivienda` desde 2023.
3. **Leer el tipo de interés** de `be1901.csv` (Banco de España). Un script saca el año de fechas como `ENE 2017` y el tipo medio de los préstamos hipotecarios para vivienda libre. El valor `_` significa sin dato.
4. **Filtrar 2017-2024**, calcular la **media anual** (*Agrupar por* año) y **redondear** a 3 decimales.
5. **Unir** los años con el interés (*Merge join*, `LEFT OUTER`). Los años fuera de 2017-2024 se quedan con `tipo_interes` vacío.
6. **Cargar** `periodo`, `covid`, `ley_vivienda` y `tipo_interes` en `fecha`.
