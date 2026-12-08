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

# Transformaciones de Pentaho (PDI / Kettle)

En este proyecto usamos **Pentaho Data Integration** para limpiar y preparar los datos que descargamos de las fuentes oficiales (INE y otras) antes de cargarlos en las tablas finales. Cada bloque de datos tiene su propia transformación (`.ktr`), y aquí se explica qué hace cada una, con una captura del flujo y los pasos debajo.

## Índice

1. [Cómo funcionan las transformaciones](#1-cómo-funcionan-las-transformaciones)
2. [Aspectos económicos](#2-aspectos-económicos)
<!-- 3. [Siguiente apartado] -->
<!-- 4. [Siguiente apartado] -->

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

## Transformaciones Demografía
### 1 Transformacion Demografía Enriquecimiento

![Flujo demografia](img/Transformacion-Demografia-Enriquecimiento-1.PNG)

1. **Leer** los dos CSV de distinta procedencia: uno del **INE** (nivel municipal) y otro de **Kaggle** (nivel provincial).
2. **Limpiar y filtrar el CSV del INE:** mediante **Selecciona/Renombra valores** se eliminan la columna `Total Nacional` y `sexo`; con **Filtrar filas** se descartan los valores nacionales (deducibles desde los municipios) y el desglose por género.
3. **Ingeniería de características (INE):** se aplica **Des-Normalización de fila** sobre `Indicadores` para obtener `Poblacion` y `Porcenaje_Poblacion_extranjera`, y se calcula `Personas_extranjeras` por año y municipio. Con **Valor JavaScript modificado** se crea además la columna `Provincia` según el municipio para el cruce posterior.
4. **Limpiar y filtrar el CSV de Kaggle:** con **Selecciona/Renombra valores** se quitan `Sex` y `Age_(five_year_groups)`; mediante **Filtrar filas** se eliminan totales nacionales, desgloses no totales de edad/sexo y filas de nacionalidad española (calculables restando la población extranjera al total).
5. **Ingeniería de características (Kaggle):** se desnormaliza `Spaniards/Foreigners` para extraer `Personas_extranjeras_provincia` y `Poblacion_provincia`, y se deriva `Porcentaje_poblacion_extranjera_provincia`.
6. **Cruzar y enriquecer datos:** mediante **Búsqueda en flujo de datos** por `Provincia` y `Periodo` se enlazan ambos flujos para que una transformación posterior pueda imputar faltantes del INE con datos provinciales de Kaggle.
7. **Normalizar códigos:** se usa otra **Búsqueda en flujo de datos** para mapear los nombres de municipios a su código de referencia y **Valor JavaScript modificado** para asignar el código de provincia.

### 2 Transformación demografía eliminar nulos
![Flujo demografia](img/Transformacion-Demografia-Resolver-Nulos-2.PNG)
1. **Leer** el CSV de entrada y calcular valores de filas anteriores y siguientes mediante **Analytic query**.
2. **Estimar valores provinciales faltantes:** si **Poblacion_provincia** o **Personas_extranjeras_provincia** son nulos, se calculan a partir del crecimiento logarítmico entre el año anterior y el de cinco periodos atrás.
3. **Imputar valores municipales faltantes:** si **Poblacion** o **Personas_extranjeras** son nulos, primero se aplica interpolación lineal entre el año anterior y el siguiente; si no es posible, se estima usando la proporción del municipio respecto a la provincia en el año anterior multiplicada por el valor provincial.
4. **Recalcular proporciones:** cuando falta **Porcentaje_Poblacion_extranjera** o **Porcentaje_poblacion_extranjera_provincia** y existen los datos base con denominador distinto de cero, se recalculan sus porcentajes.
5. **Limpiar y guardar:** mediante **Selecciona/Renombra valores** (**Eliminamos valores siguientes y anteriores**) se eliminan las columnas auxiliares de apoyo y se guarda el resultado con **Salida Fichero de Texto**.

### 3 Job Bucle Demografía resolver nulos

![Flujo demografia](img/Job-Resolver-Nulos-Demografia.PNG)
1. **Ejecutar en bucle** la transformación de eliminación de nulos sobre el mismo archivo hasta **10 veces** en secuencia, cubriendo el máximo de nulos encadenados en **Poblacion** y **Personas_extranjeras**.

### 4 Transformación-Final-Normalización-Demografía
![Flujo demografia](img/transformacion-Demografia-Normalizacion.PNG)
1. **Eliminar columnas provinciales** y dejar únicamente los campos necesarios para cargar los datos en el almacén de datos.

### Transformación Turismo
![Transformacion turismo](img/transformacion-turismo.PNG)
1. **Leer** los datos de entrada desde **Entrada Fichero de Texto** y filtrar para eliminar registros de comunidades y provincias mediante **ELIMINAR valones de comunidades y provincias**.
2. **Transformar campos con JavaScript:** en **Valor JavaScript modificado** se extrae el año de **Periodo** (por ejemplo, `"2021M02"` pasa a `2021`) y se limpia el código numérico inicial de **Municipios** (por ejemplo, `"04001 Abla"` queda como `"Abla"`), todo mediante expresiones regulares.
3. **Ordenar y agrupar:** mediante **Ordenar filas 2** se ordena de forma ascendente por **Municipios** y **Periodo**, y con **Agrupar por** se calcula la **Media** de **Total** para cada combinación de **Municipios** y **Periodo**.
4. **Preparar y ordenar para el cruce:** con **Selecciona/Renombra valores** se renombra **Municipios** a **cod_municipio** (manteniendo **Periodo** y **Total**), y se ordena de nuevo con **Ordenar filas**.
5. **Cruzar con tabla de referencia:** se lee **referencia_municipios.csv** desde **Entrada Fichero de Texto 2** y mediante **Búsqueda en flujo de datos** se asocia el código de municipio correspondiente.
6. **Seleccionar columnas y guardar:** con **Selecciona/Renombra valores 2** se dejan **Periodo**, **Total** y el código de municipio (**Municipio** renombrado a **cod_municipio**) y se exporta el resultado mediante **Salida Fichero de Texto 2 2**.
<!-- Siguientes apartados: copiar la estructura de arriba (título, captura, pasos numerados) -->
