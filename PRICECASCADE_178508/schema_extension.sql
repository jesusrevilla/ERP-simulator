
-- =====================================================
-- PRICECASCADE & VALUATION OPTIMIZER
-- Autor: Bryhan Eduardo Guzman Martinez
-- Matricula: 178508
-- Extension propuesta para Item Master
-- =====================================================

ALTER TABLE Item_Master
ADD COLUMN IF NOT EXISTS "MinMarginPercentage"
NUMERIC(5,2) DEFAULT 20.00;

ALTER TABLE Item_Master
ADD COLUMN IF NOT EXISTS "ValuationMethod"
VARCHAR(20) DEFAULT 'STANDARD';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'item_master_margin_check'
    ) THEN
        ALTER TABLE Item_Master
        ADD CONSTRAINT item_master_margin_check
        CHECK (
            "MinMarginPercentage" >= 0
            AND "MinMarginPercentage" < 100
        );
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'item_master_valuation_check'
    ) THEN
        ALTER TABLE Item_Master
        ADD CONSTRAINT item_master_valuation_check
        CHECK (
            "ValuationMethod" IN (
                'FIFO',
                'MOVING_AVERAGE',
                'STANDARD'
            )
        );
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS Item_Price_List (
    PriceListID BIGSERIAL PRIMARY KEY,
    ItemSKU VARCHAR(100) NOT NULL,
    PriceListCode VARCHAR(50) NOT NULL,
    ListPrice NUMERIC(12,2) NOT NULL,
    DiscountPct NUMERIC(5,2) DEFAULT 0,
    ValidFrom DATE NOT NULL DEFAULT CURRENT_DATE,
    ValidTo DATE,

    CHECK (ListPrice >= 0),
    CHECK (DiscountPct >= 0 AND DiscountPct <= 100),
    CHECK (ValidTo IS NULL OR ValidTo >= ValidFrom),

    UNIQUE (ItemSKU, PriceListCode, ValidFrom)
);
