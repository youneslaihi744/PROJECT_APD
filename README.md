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

<!-- Siguientes apartados: copiar la estructura de arriba (título, captura, pasos numerados) -->