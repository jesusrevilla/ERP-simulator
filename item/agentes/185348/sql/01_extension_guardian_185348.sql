-- =====================================================================
-- Agente ItemMaster Guardian & Inventory Optimizer - 185348
-- Extensión del esquema item/schema/schema.sql
-- Propuesta de mejora del Agente 2: EarlyWarningThreshold, ciclo de vida
-- controlado, BOM recursiva, proveedores con lead time y catálogo de almacenes.
-- Requiere: item/schema/schema.sql
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Item_Master: ciclo de vida, abastecimiento y umbrales de stock
-- ---------------------------------------------------------------------
ALTER TABLE Item_Master
    ADD COLUMN IF NOT EXISTS ItemName              VARCHAR(150),
    ADD COLUMN IF NOT EXISTS ProcurementType       VARCHAR(12) NOT NULL DEFAULT 'COMPRA',
    ADD COLUMN IF NOT EXISTS StandardCost          NUMERIC(14,4) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS SafetyStock           NUMERIC(14,4) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS ReorderPoint          NUMERIC(14,4) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS EarlyWarningThreshold NUMERIC(14,4) NOT NULL DEFAULT 0,   -- UmbralAlertaTemprana
    ADD COLUMN IF NOT EXISTS QualityHold           BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS StatusChangedAt       TIMESTAMPTZ;

UPDATE Item_Master SET LifecycleStatus = 'En Desarrollo' WHERE LifecycleStatus IS NULL;
ALTER TABLE Item_Master
    ALTER COLUMN LifecycleStatus SET NOT NULL,
    ADD CONSTRAINT ck_item_lifecycle   CHECK (LifecycleStatus IN ('Activo', 'Obsoleto', 'En Desarrollo', 'Suspendido')),
    ADD CONSTRAINT ck_item_procurement CHECK (ProcurementType IN ('COMPRA', 'FABRICACION')),
    ADD CONSTRAINT ck_item_thresholds  CHECK (SafetyStock >= 0 AND ReorderPoint >= 0 AND EarlyWarningThreshold >= 0
                                              AND StandardCost >= 0),
    -- jerarquía de umbrales: alerta temprana > punto de reorden >= stock de seguridad
    ADD CONSTRAINT ck_item_threshold_order CHECK (
        (ReorderPoint = 0 AND EarlyWarningThreshold = 0)
        OR (ReorderPoint >= SafetyStock AND EarlyWarningThreshold > ReorderPoint));

-- ---------------------------------------------------------------------
-- 2. Catálogo de almacenes (normaliza Inventory_Stock.Warehouse)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS Warehouse_Catalog (
    WarehouseCode VARCHAR(100) PRIMARY KEY,
    Name          VARCHAR(120) NOT NULL,
    IsActive      BOOLEAN NOT NULL DEFAULT TRUE
);
-- Atiende el feedback del equipo: el almacén deja de ser texto libre
ALTER TABLE Inventory_Stock
    ADD CONSTRAINT fk_stock_warehouse FOREIGN KEY (Warehouse) REFERENCES Warehouse_Catalog(WarehouseCode);
ALTER TABLE Inventory_Transaction
    ADD CONSTRAINT fk_transaction_warehouse FOREIGN KEY (WarehouseAffected) REFERENCES Warehouse_Catalog(WarehouseCode),
    ADD CONSTRAINT ck_transaction_qty CHECK (Quantity > 0);

-- ---------------------------------------------------------------------
-- 3. Proveedores aprobados y lead time (EVT-403 ApprovedSupplierLinkedEvent)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS Supplier (
    SupplierID   SERIAL PRIMARY KEY,
    SupplierCode VARCHAR(30) NOT NULL UNIQUE,
    Name         VARCHAR(120) NOT NULL,
    IsActive     BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS Item_Supplier (
    ItemID       INT NOT NULL REFERENCES Item_Master(ItemID) ON DELETE RESTRICT,
    SupplierID   INT NOT NULL REFERENCES Supplier(SupplierID) ON DELETE RESTRICT,
    LeadTimeDays INT NOT NULL CHECK (LeadTimeDays > 0),
    MinOrderQty  NUMERIC(14,4) NOT NULL DEFAULT 1 CHECK (MinOrderQty > 0),
    IsApproved   BOOLEAN NOT NULL DEFAULT FALSE,
    IsPreferred  BOOLEAN NOT NULL DEFAULT FALSE,
    LinkedAt     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (ItemID, SupplierID)
);
-- un solo proveedor preferido por artículo
CREATE UNIQUE INDEX IF NOT EXISTS ux_item_preferred_supplier ON Item_Supplier (ItemID) WHERE IsPreferred;

-- ---------------------------------------------------------------------
-- 4. Lista de materiales recursiva (EVT-301 BOMAttachedToItemEvent)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS Bill_Of_Materials (
    ParentItemID    INT NOT NULL REFERENCES Item_Master(ItemID) ON DELETE RESTRICT,
    ComponentItemID INT NOT NULL REFERENCES Item_Master(ItemID) ON DELETE RESTRICT,
    Quantity        NUMERIC(14,4) NOT NULL CHECK (Quantity > 0),
    CreatedAt       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (ParentItemID, ComponentItemID),
    CHECK (ParentItemID <> ComponentItemID)
);
CREATE INDEX IF NOT EXISTS ix_bom_component ON Bill_Of_Materials (ComponentItemID);

-- Red de seguridad en la BD: una liga que cierre un ciclo se rechaza aunque
-- se inserte sin pasar por el agente (el agente lo detecta antes con DFS).
CREATE OR REPLACE FUNCTION fn_bom_no_cycles() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        WITH RECURSIVE down(item) AS (
            SELECT NEW.ComponentItemID
            UNION
            SELECT b.ComponentItemID FROM Bill_Of_Materials b JOIN down d ON b.ParentItemID = d.item
        )
        SELECT 1 FROM down WHERE item = NEW.ParentItemID) THEN
        RAISE EXCEPTION 'BomCycle: la liga % -> % crea una dependencia circular',
              NEW.ParentItemID, NEW.ComponentItemID USING ERRCODE = 'P0001';
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS trg_bom_no_cycles ON Bill_Of_Materials;
CREATE TRIGGER trg_bom_no_cycles
    BEFORE INSERT OR UPDATE ON Bill_Of_Materials
    FOR EACH ROW EXECUTE FUNCTION fn_bom_no_cycles();

-- ---------------------------------------------------------------------
-- 5. Bitácoras del agente
-- ---------------------------------------------------------------------
-- EVT-402: cambios de estado del ciclo de vida (PLM)
CREATE TABLE IF NOT EXISTS Item_Lifecycle_Log (
    LogID      SERIAL PRIMARY KEY,
    ItemID     INT NOT NULL REFERENCES Item_Master(ItemID),
    FromStatus VARCHAR(20) NOT NULL,
    ToStatus   VARCHAR(20) NOT NULL,
    Reason     TEXT NOT NULL,
    ChangedBy  VARCHAR(60) NOT NULL DEFAULT 'guardian-185348',
    ChangedAt  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ajustes de umbrales calculados por Hill Climbing
CREATE TABLE IF NOT EXISTS Item_Policy_History (
    HistoryID     SERIAL PRIMARY KEY,
    ItemID        INT NOT NULL REFERENCES Item_Master(ItemID),
    LeadTimeDays  INT NOT NULL,
    OldReorderPoint NUMERIC(14,4) NOT NULL,
    NewReorderPoint NUMERIC(14,4) NOT NULL,
    OldEarlyWarning NUMERIC(14,4) NOT NULL,
    NewEarlyWarning NUMERIC(14,4) NOT NULL,
    CostBefore    NUMERIC(14,2) NOT NULL,
    CostAfter     NUMERIC(14,2) NOT NULL,
    FillRateBefore NUMERIC(6,4) NOT NULL,
    FillRateAfter  NUMERIC(6,4) NOT NULL,
    Iterations    INT NOT NULL,
    CreatedAt     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Alertas abiertas por el agente
CREATE TABLE IF NOT EXISTS Guardian_Alert (
    AlertID   SERIAL PRIMARY KEY,
    ItemID    INT REFERENCES Item_Master(ItemID),
    AlertType VARCHAR(30) NOT NULL,
    Severity  VARCHAR(5)  NOT NULL CHECK (Severity IN ('ALTA', 'MEDIA', 'BAJA')),
    Message   TEXT NOT NULL,
    Status    VARCHAR(10) NOT NULL DEFAULT 'ABIERTA' CHECK (Status IN ('ABIERTA', 'CERRADA')),
    CreatedAt TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_alert_open ON Guardian_Alert (ItemID, AlertType) WHERE Status = 'ABIERTA';
