-- =====================================================================
-- 00_prerequisitos_integracion.sql - Tablas externas con las que se integra
-- Autor: Diego (INFERNUSRT23) - 182735
-- ---------------------------------------------------------------------
-- El componente se integra con dos tablas del esquema public que existen
-- en el proyecto ERP:
--   * public.materials            -> misma estructura que sql/init.sql
--   * public.mrp_recommendations  -> misma estructura que
--                                    Business-Partners/sql/mrp_recommendations.sql
-- Se crean aquí con CREATE TABLE IF NOT EXISTS para que el componente sea
-- AUTÓNOMO: no lee archivos de otras carpetas y, si las tablas ya existen
-- en la base compartida, las respeta tal como están.
-- =====================================================================
CREATE TABLE IF NOT EXISTS public.materials (
    id   SERIAL PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS public.mrp_recommendations (
    id                   SERIAL PRIMARY KEY,
    material_id          INTEGER NOT NULL REFERENCES public.materials (id),
    supplier_code        VARCHAR(20) NOT NULL,
    suggested_quantity   INTEGER NOT NULL CHECK (suggested_quantity > 0),
    planned_release_date DATE NOT NULL,
    status               VARCHAR(12) NOT NULL DEFAULT 'pending'
                         CHECK (status IN ('pending', 'approved', 'rejected')),
    unit_price           NUMERIC(12,2) CHECK (unit_price >= 0),
    agreement_ref        VARCHAR(50)
);
