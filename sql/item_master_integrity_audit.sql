-- Auditoría, Triggers ACID y Vistas Analíticas de Item Master
-- 184008

-- 1. Restricciones de dominio en Item_Master
ALTER TABLE Item_Master
    ADD CONSTRAINT chk_item_standard_cost CHECK (StandardCost >= 0),
    ADD CONSTRAINT chk_item_list_price CHECK (ListPrice >= 0),
    ADD CONSTRAINT chk_item_safety_stock CHECK (SafetyStock >= 0);

-- 2. Tabla de auditoría para trazabilidad de cambios en Item_Master
CREATE TABLE IF NOT EXISTS Item_Master_Audit (
    AuditID SERIAL PRIMARY KEY,
    ItemID INT NOT NULL,
    ItemCode VARCHAR(50) NOT NULL,
    OperationType VARCHAR(10) NOT NULL CHECK (OperationType IN ('INSERT', 'UPDATE', 'DELETE')),
    OldStandardCost NUMERIC(10, 2),
    NewStandardCost NUMERIC(10, 2),
    OldListPrice NUMERIC(10, 2),
    NewListPrice NUMERIC(10, 2),
    OldIsActive BOOLEAN,
    NewIsActive BOOLEAN,
    ChangedBy VARCHAR(100) DEFAULT CURRENT_USER,
    ChangedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Trigger de auditoría automática sobre Item_Master
CREATE OR REPLACE FUNCTION fn_audit_item_master()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO Item_Master_Audit (
            ItemID, ItemCode, OperationType,
            NewStandardCost, NewListPrice, NewIsActive
        )
        VALUES (
            NEW.ItemID, NEW.ItemCode, 'INSERT',
            NEW.StandardCost, NEW.ListPrice, NEW.IsActive
        );
        RETURN NEW;

    ELSIF TG_OP = 'UPDATE' THEN
        IF OLD.StandardCost IS DISTINCT FROM NEW.StandardCost
           OR OLD.ListPrice IS DISTINCT FROM NEW.ListPrice
           OR OLD.IsActive IS DISTINCT FROM NEW.IsActive THEN
            INSERT INTO Item_Master_Audit (
                ItemID, ItemCode, OperationType,
                OldStandardCost, NewStandardCost,
                OldListPrice, NewListPrice,
                OldIsActive, NewIsActive
            )
            VALUES (
                NEW.ItemID, NEW.ItemCode, 'UPDATE',
                OLD.StandardCost, NEW.StandardCost,
                OLD.ListPrice, NEW.ListPrice,
                OLD.IsActive, NEW.IsActive
            );
        END IF;
        RETURN NEW;

    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO Item_Master_Audit (
            ItemID, ItemCode, OperationType,
            OldStandardCost, OldListPrice, OldIsActive
        )
        VALUES (
            OLD.ItemID, OLD.ItemCode, 'DELETE',
            OLD.StandardCost, OLD.ListPrice, OLD.IsActive
        );
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_item_master ON Item_Master;
CREATE TRIGGER trg_audit_item_master
AFTER INSERT OR UPDATE OR DELETE ON Item_Master
FOR EACH ROW EXECUTE FUNCTION fn_audit_item_master();

-- 4. Trigger ACID: Sincronización de Stock y Regla Cero Inventario Negativo
CREATE OR REPLACE FUNCTION fn_sync_inventory_stock()
RETURNS TRIGGER AS $$
DECLARE
    v_is_active BOOLEAN;
    v_available NUMERIC(12, 2);
BEGIN
    IF NEW.Status <> 'PROCESADO' THEN
        RETURN NEW;
    END IF;

    SELECT IsActive INTO v_is_active
    FROM Item_Master
    WHERE ItemID = NEW.ItemID;

    IF v_is_active IS NOT TRUE THEN
        RAISE EXCEPTION 'Operación rechazada: el artículo % está inactivo o no existe.', NEW.ItemID;
    END IF;

    -- ENTRADA: suma inventario en DestinationWarehouseID
    IF NEW.TransactionType = 'ENTRADA' THEN
        IF NEW.DestinationWarehouseID IS NULL THEN
            RAISE EXCEPTION 'Una ENTRADA requiere DestinationWarehouseID.';
        END IF;

        UPDATE Inventory_Stock
        SET QuantityOnHand = QuantityOnHand + NEW.Quantity,
            LastUpdated = CURRENT_TIMESTAMP
        WHERE ItemID = NEW.ItemID
          AND WarehouseID = NEW.DestinationWarehouseID
          AND BatchID IS NOT DISTINCT FROM NEW.BatchID;

        IF NOT FOUND THEN
            INSERT INTO Inventory_Stock (ItemID, WarehouseID, BatchID, QuantityOnHand)
            VALUES (NEW.ItemID, NEW.DestinationWarehouseID, NEW.BatchID, NEW.Quantity);
        END IF;

    -- SALIDA: valida Cero Inventario Negativo en SourceWarehouseID
    ELSIF NEW.TransactionType = 'SALIDA' THEN
        IF NEW.SourceWarehouseID IS NULL THEN
            RAISE EXCEPTION 'Una SALIDA requiere SourceWarehouseID.';
        END IF;

        SELECT COALESCE(QuantityOnHand - QuantityReserved, 0)
        INTO v_available
        FROM Inventory_Stock
        WHERE ItemID = NEW.ItemID
          AND WarehouseID = NEW.SourceWarehouseID
          AND BatchID IS NOT DISTINCT FROM NEW.BatchID
        FOR UPDATE;

        IF v_available IS NULL OR v_available < NEW.Quantity THEN
            RAISE EXCEPTION 'Bloqueo ACID (Cero Inventario Negativo): stock disponible (%) insuficiente para salida de %.',
                COALESCE(v_available, 0), NEW.Quantity;
        END IF;

        UPDATE Inventory_Stock
        SET QuantityOnHand = QuantityOnHand - NEW.Quantity,
            LastUpdated = CURRENT_TIMESTAMP
        WHERE ItemID = NEW.ItemID
          AND WarehouseID = NEW.SourceWarehouseID
          AND BatchID IS NOT DISTINCT FROM NEW.BatchID;

    -- TRANSFERENCIA: descuenta en origen (con validación) y suma en destino
    ELSIF NEW.TransactionType = 'TRANSFERENCIA' THEN
        IF NEW.SourceWarehouseID IS NULL OR NEW.DestinationWarehouseID IS NULL THEN
            RAISE EXCEPTION 'Una TRANSFERENCIA requiere SourceWarehouseID y DestinationWarehouseID.';
        END IF;
        IF NEW.SourceWarehouseID = NEW.DestinationWarehouseID THEN
            RAISE EXCEPTION 'El almacén origen y destino no pueden ser el mismo.';
        END IF;

        SELECT COALESCE(QuantityOnHand - QuantityReserved, 0)
        INTO v_available
        FROM Inventory_Stock
        WHERE ItemID = NEW.ItemID
          AND WarehouseID = NEW.SourceWarehouseID
          AND BatchID IS NOT DISTINCT FROM NEW.BatchID
        FOR UPDATE;

        IF v_available IS NULL OR v_available < NEW.Quantity THEN
            RAISE EXCEPTION 'Bloqueo ACID en transferencia: stock disponible (%) insuficiente en almacén origen.',
                COALESCE(v_available, 0);
        END IF;

        UPDATE Inventory_Stock
        SET QuantityOnHand = QuantityOnHand - NEW.Quantity,
            LastUpdated = CURRENT_TIMESTAMP
        WHERE ItemID = NEW.ItemID
          AND WarehouseID = NEW.SourceWarehouseID
          AND BatchID IS NOT DISTINCT FROM NEW.BatchID;

        UPDATE Inventory_Stock
        SET QuantityOnHand = QuantityOnHand + NEW.Quantity,
            LastUpdated = CURRENT_TIMESTAMP
        WHERE ItemID = NEW.ItemID
          AND WarehouseID = NEW.DestinationWarehouseID
          AND BatchID IS NOT DISTINCT FROM NEW.BatchID;

        IF NOT FOUND THEN
            INSERT INTO Inventory_Stock (ItemID, WarehouseID, BatchID, QuantityOnHand)
            VALUES (NEW.ItemID, NEW.DestinationWarehouseID, NEW.BatchID, NEW.Quantity);
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_inventory_stock ON Inventory_Transaction;
CREATE TRIGGER trg_sync_inventory_stock
BEFORE INSERT ON Inventory_Transaction
FOR EACH ROW EXECUTE FUNCTION fn_sync_inventory_stock();

-- 5. Vistas analíticas para agentes inteligentes (MRP y detección de faltantes)
CREATE OR REPLACE VIEW vw_item_critical_stock AS
SELECT
    im.ItemID,
    im.ItemCode,
    im.Name,
    im.ItemType,
    im.UnitOfMeasure,
    im.SafetyStock,
    COALESCE(SUM(s.QuantityOnHand - s.QuantityReserved), 0) AS AvailableStock,
    GREATEST(im.SafetyStock - COALESCE(SUM(s.QuantityOnHand - s.QuantityReserved), 0), 0) AS ShortageQuantity
FROM Item_Master im
LEFT JOIN Inventory_Stock s ON im.ItemID = s.ItemID
WHERE im.IsActive = TRUE
GROUP BY im.ItemID, im.ItemCode, im.Name, im.ItemType, im.UnitOfMeasure, im.SafetyStock
HAVING COALESCE(SUM(s.QuantityOnHand - s.QuantityReserved), 0) <= im.SafetyStock;

CREATE OR REPLACE VIEW vw_item_valuation AS
SELECT
    im.ItemType,
    im.ItemCode,
    im.Name,
    im.StandardCost,
    COALESCE(SUM(s.QuantityOnHand), 0) AS TotalOnHand,
    COALESCE(SUM(s.QuantityReserved), 0) AS TotalReserved,
    COALESCE(SUM(s.QuantityOnHand * im.StandardCost), 0) AS TotalInventoryValue
FROM Item_Master im
LEFT JOIN Inventory_Stock s ON im.ItemID = s.ItemID
GROUP BY im.ItemType, im.ItemCode, im.Name, im.StandardCost;