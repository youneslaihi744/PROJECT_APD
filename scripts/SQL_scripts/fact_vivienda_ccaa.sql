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