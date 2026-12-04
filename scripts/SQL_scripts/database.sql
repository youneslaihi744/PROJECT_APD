-- =====================================================================
-- Dimensión FECHA del Data Warehouse
-- =====================================================================

DROP TABLE IF EXISTS fecha;

CREATE TABLE fecha(
    periodo         SMALLINT    NOT NULL,
    covid           BOOLEAN     NOT NULL,
    ley_vivienda    BOOLEAN     NOT NULL,
    tipo_interes    DECIMAL(6,3),           -- media anual tipo medio adquisición vivienda libre >3 años, EC España (BdE be1901 BE_19_1.11), solo 2017-2024
    
    CONSTRAINT pk_fecha PRIMARY KEY (periodo),
    CONSTRAINT is_a_year CHECK (periodo BETWEEN 2010 AND 2026)
);

-- =====================================================================
-- Dimensión REGION del Data Warehouse
-- Jerarquía geográfica: municipio -> provincia -> comunidad autónoma
-- =====================================================================

DROP TABLE IF EXISTS dim_ccaa;
DROP TABLE IF EXISTS dim_provincia;
DROP TABLE IF EXISTS dim_municipio;

-- 1. Nivel Superior: CCAA (Aquí residen los flags fiscales)
CREATE TABLE dim_ccaa (
    cod_ccaa        SMALLINT     NOT NULL,
    ccaa            VARCHAR(30)  NOT NULL,
    regimen_comun   BOOLEAN      NOT NULL,
    regimen_foral   BOOLEAN      NOT NULL,

    CONSTRAINT pk_dim_ccaa PRIMARY KEY (cod_ccaa),
    CONSTRAINT ck_ccaa_regimen CHECK (regimen_comun <> regimen_foral)
);

-- 2. Nivel Intermedio: Provincia (Apunta a CCAA)
CREATE TABLE dim_provincia (
    cod_provincia   SMALLINT     NOT NULL,
    provincia       VARCHAR(25)  NOT NULL,
    cod_ccaa        SMALLINT     NOT NULL,

    CONSTRAINT pk_dim_provincia PRIMARY KEY (cod_provincia),
    CONSTRAINT fk_provincia_ccaa FOREIGN KEY (cod_ccaa) 
        REFERENCES dim_ccaa(cod_ccaa)
);

-- 3. Nivel Base / Grano: Municipio (Apunta a Provincia)
CREATE TABLE dim_municipio (
    cod_municipio   INT     NOT NULL,
    municipio       VARCHAR(50)  NOT NULL,
    cod_provincia   SMALLINT     NOT NULL,

    CONSTRAINT pk_dim_municipio PRIMARY KEY (cod_municipio),
    CONSTRAINT fk_municipio_provincia FOREIGN KEY (cod_provincia) 
        REFERENCES dim_provincia(cod_provincia),
    CONSTRAINT ck_municipio_id CHECK (cod_municipio BETWEEN 0 AND 99999)
);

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

-- =====================================================================
-- Dimensión FACT_VIVIENDA
-- =====================================================================

DROP TABLE IF EXISTS fact_vivienda_ccaa;

CREATE TABLE fact_vivienda_ccaa (
    cod_ccaa SMALLINT NOT NULL,
    periodo SMALLINT   NOT NULL,
    indice_ipv DECIMAL(6,3),
    Salario_medio DECIMAL(9,3) ,
    viviendas_terminadas INT , 
    saldo_total INT , 
    ratio_saldo_viviendas DECIMAL(9,3) ,   -- saldo_total / viviendas_terminadas

  
    CONSTRAINT pk_region PRIMARY KEY (cod_ccaa, periodo),
    -- Declaración de claves ajenas
    CONSTRAINT fk_vivienda_comunidad_autonoma FOREIGN KEY (cod_ccaa) 
        REFERENCES dim_ccaa (cod_ccaa)
        ON DELETE CASCADE,
    CONSTRAINT fk_vivienda_fecha_ccaa FOREIGN KEY (periodo) 
        REFERENCES fecha (periodo)
	ON DELETE CASCADE
);