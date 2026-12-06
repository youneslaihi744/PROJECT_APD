<!-- generado 2026-12-05 por el pipeline de análisis -->

# M7 — Perfiles de municipio

- Variables (2024, estandarizadas): log_precio_m2, log_alquiler_m2, log_renta, crec_alquiler_2017_2024, crec_poblacion_2017_2024, pct_vivienda_turistica, porcentaje_poblacion_extranjera, tasa_desempleo, pct_hogares_unipersonales
- Imputados: 1 municipios — Pamplona/Iruña: crec_alquiler_2017_2024 (mediana nacional)

## Selección de k

| k | silueta | estabilidad_ari | estabilidad_ari_sd | inercia |
|---|---|---|---|---|
| 3 | 0.261 | 0.848 | 0.116 | 547.300 |
| 4 | 0.232 | 0.735 | 0.189 | 475.100 |
| 5 | 0.223 | 0.757 | 0.178 | 412.600 |
| 6 | 0.226 | 0.689 | 0.142 | 368.100 |
| 7 | 0.204 | 0.536 | 0.142 | 343.300 |

- **k elegido = 3**. ARI k-means vs. Ward = 0.54 (dendrograma: `m07_dendrograma.png`).

## Centroides (z-scores)

| perfil | n | log_precio_m2 | log_alquiler_m2 | log_renta | crec_alquiler_2017_2024 | crec_poblacion_2017_2024 | pct_vivienda_turistica | porcentaje_poblacion_extranjera | tasa_desempleo | pct_hogares_unipersonales |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 38 | 0.82 | 0.85 | 0.86 | 0.18 | 0.36 | -0.34 | 0.36 | -0.79 | -0.41 |
| 2 | 10 | 0.30 | 0.19 | -0.82 | 1.69 | 1.29 | 2.14 | 1.64 | -0.04 | 0.65 |
| 3 | 54 | -0.63 | -0.63 | -0.45 | -0.44 | -0.49 | -0.15 | -0.55 | 0.56 | 0.17 |

## Centroides (escala original; log → media geométrica)

| perfil | precio_m2_media_geom | alquiler_m2_media_geom | renta_media_geom | crec_alquiler_2017_2024 | crec_poblacion_2017_2024 | pct_vivienda_turistica | porcentaje_poblacion_extranjera | tasa_desempleo | pct_hogares_unipersonales |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2,330.5 | 118.6 | 46,392.4 | 36.1 | 5.1 | 0.6 | 15.2 | 9.1 | 26.3 |
| 2 | 1,873.6 | 99.2 | 34,999.3 | 47.9 | 9.5 | 3.4 | 25.1 | 13.0 | 31.7 |
| 3 | 1,261.4 | 79.3 | 37,209.7 | 31.3 | 1.1 | 0.8 | 8.2 | 16.1 | 29.3 |

## Miembros

- **Perfil 1 — Grandes áreas metropolitanas ricas** (38): Vitoria-Gasteiz, Eivissa, Palma, Barcelona, Castelldefels, Granollers, Mataró, Mollet del Vallès, Prat de Llobregat, El, Sabadell, Sant Boi de Llobregat, Sant Cugat del Vallès, Terrassa, Viladecans, Vilanova i la Geltrú, Coruña, A, Santiago de Compostela, Girona, Guadalajara, Irun, Donostia/San Sebastián, Lleida, Alcalá de Henares, Collado Villalba, Coslada, Fuenlabrada, Madrid, Parla, Rivas-Vaciamadrid, Rozas de Madrid, Las, Torrejón de Ardoz, Valdemoro, Pamplona/Iruña, Santander, Tarragona, Toledo, Bilbao, Zaragoza
- **Perfil 2 — Costa mediterránea y turística en ebullición** (10): Alacant/Alicante, Benidorm, Torrevieja, Fuengirola, Málaga, Torremolinos, Arrecife, Gandia, Sagunt/Sagunto, València
- **Perfil 3 — Ciudades medias del interior, sur y noroeste** (54): Albacete, Alcoi/Alcoy, Elx/Elche, Elda, Almería, Badajoz, Mérida, Manresa, Burgos, Cáceres, Algeciras, Cádiz, Chiclana de la Frontera, Jerez de la Frontera, Línea de la Concepción, La, Puerto de Santa María, El, San Fernando, Sanlúcar de Barrameda, Castelló de la Plana/Castellón de la Plana, Ciudad Real, Córdoba, Ferrol, Granada, Huelva, Jaén, Linares, León, Ponferrada, Logroño, Lugo, Cartagena, Lorca, Murcia, Ourense, Avilés, Gijón, Oviedo, Palencia, Palmas de Gran Canaria, Las, Santa Lucía de Tirajana, Telde, Pontevedra, Vigo, Salamanca, Santa Cruz de Tenerife, Alcalá de Guadaíra, Dos Hermanas, Sevilla, Reus, Talavera de la Reina, Valladolid, Zamora, Ceuta, Melilla
