-- =====================================================================
-- Dimensión FACT_VIVIENDA
-- =====================================================================

DROP TABLE IF EXISTS fact_vivienda;

CREATE TABLE fact_vivienda (
    -- Claves
    cod_municipio                         INT            NOT NULL,
    periodo                               SMALLINT            NOT NULL,

    -- Hogares y parque de viviendas
    num_total_hogares                     INT,
    porcentaje_hogares_unipersonales      DECIMAL(6,3),
    pct_viviendas_vacias           DECIMAL(6,3),

    -- Precio de compra
    precio_medio_vivienda                 DECIMAL(12,3),
    precio_medio_vivienda_piso            DECIMAL(12,3),
    precio_medio_vivienda_unifamiliar     DECIMAL(12,3),
    precio_m2_vivienda                    DECIMAL(9,3),   -- nueva
    precio_m2_piso                        DECIMAL(9,3),   -- nueva
    precio_m2_unifamiliar                 DECIMAL(9,3),   -- nueva

    -- Alquiler mensual
    alquiler_medio_mensual                DECIMAL(9,3),   -- antes alquiler_medio_anual
    mediana_alquiler_mensual              DECIMAL(9,3),
    primer_cuartil_alquiler_mensual       DECIMAL(9,3),
    tercer_cuartil_alquiler_mensual       DECIMAL(9,3),

    -- Alquiler anual por m²
    alquiler_anual_m2_medio               DECIMAL(9,3),   -- nueva
    mediana_alquiler_anual_m2             DECIMAL(9,3),   -- nueva
    primer_cuartil_alquiler_anual_m2      DECIMAL(9,3),   -- nueva
    tercer_cuartil_alquiler_anual_m2      DECIMAL(9,3),   -- nueva

    -- Seguridad
    tasa_infracciones_penales             DECIMAL(7,3),   -- antes total_infracciones_penales DECIMAL(4,2)

    -- Rentabilidad
    rentabilidad_bruta_alquiler           DECIMAL(6,3),
    ratio_precio_alquiler                 DECIMAL(9,3),

    -- Dispersión del alquiler
    dispersion_alquiler_mensual           DECIMAL(9,3),
    dispersion_relativa_alquiler_mensual  DECIMAL(9,3),   -- antes dispersion_relativa_alquiler
    dispersion_alquiler_anual_m2          DECIMAL(9,3),   -- nueva
    dispersion_relativa_alquiler_anual_m2 DECIMAL(9,3),   -- nueva

    -- Socioeconómicos
    tasa_desempleo                        DECIMAL(6,3),
    tasa_actividad_economica              DECIMAL(6,3),
    renta_media_anual_hogar               DECIMAL(13,3),
    tasa_empleo                           DECIMAL(6,3),

    -- Demografía
    poblacion                             INT,
    poblacion_extranjera                  INT,
    pct_poblacion_extranjera       DECIMAL(6,3),

    -- Índices y vivienda turística
    indice_ipva                           DECIMAL(7,3),
    porcentaje_viviendas_turisticas       DECIMAL(6,3),

    num_centros_sanitarios                INT,
    esfuerzo                              DECIMAL(6,3),
    esfuerzo_q1                           DECIMAL(6,3),   -- nueva: alquiler Q1 anual / renta hogar
    anios_renta_compra                    DECIMAL(9,3),   -- nueva: precio medio vivienda / renta hogar

    CONSTRAINT pk_fact_vivienda PRIMARY KEY (cod_municipio, periodo),

    CONSTRAINT fk_vivienda_region FOREIGN KEY (cod_municipio)
        REFERENCES dim_municipio (cod_municipio),

    CONSTRAINT fk_vivienda_fecha FOREIGN KEY (periodo)
        REFERENCES fecha (periodo)
);