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
