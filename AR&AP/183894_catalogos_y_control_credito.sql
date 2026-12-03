-- asegurar la columna saldo_actual en clientes para control de credito 
ALTER TABLE clientes
    ADD COLUMN IF NOT EXISTS saldo_actual NUMERIC(12,2) NOT NULL DEFAULT 0.00
    CHECK (saldo_actual >= 0);

-- ningun cliente con estatus distinto a 'A' (ej. 'I' o 'X') puede generar pedidos o facturas
CREATE OR REPLACE FUNCTION fn_183894_validar_cliente_activo()
RETURNS TRIGGER AS $$
DECLARE
    v_estatus CHAR(1);
BEGIN
    SELECT estatus INTO v_estatus
    FROM clientes
    WHERE id_cliente = NEW.cliente_id;

    IF v_estatus IS DISTINCT FROM 'A' THEN
        RAISE EXCEPTION 'Regla A/R: El cliente % no está activo (estatus: %). No se puede crear el documento.',
            NEW.cliente_id, COALESCE(v_estatus, 'N/A');
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_183894_pedido_cliente_activo ON pedidos_venta;
CREATE TRIGGER trg_183894_pedido_cliente_activo
BEFORE INSERT ON pedidos_venta
FOR EACH ROW EXECUTE FUNCTION fn_183894_validar_cliente_activo();

DROP TRIGGER IF EXISTS trg_183894_factura_cliente_activo ON facturas_cliente;
CREATE TRIGGER trg_183894_factura_cliente_activo
BEFORE INSERT ON facturas_cliente
FOR EACH ROW EXECUTE FUNCTION fn_183894_validar_cliente_activo();

-- validar limite de credito al registrar factura activa y actualizar saldo_actual
CREATE OR REPLACE FUNCTION fn_183894_validar_limite_credito()
RETURNS TRIGGER AS $$
DECLARE
    v_limite NUMERIC(12,2);
    v_saldo_actual NUMERIC(12,2);
BEGIN
    IF NEW.estatus = 'A' THEN
        SELECT limite_credito, saldo_actual
        INTO v_limite, v_saldo_actual
        FROM clientes
        WHERE id_cliente = NEW.cliente_id
        FOR UPDATE;

        IF (v_saldo_actual + NEW.saldo) > v_limite THEN
            RAISE EXCEPTION 'Regla Crédito A/R: Saldo proyectado (%) excede el límite de crédito (%) del cliente %.',
                (v_saldo_actual + NEW.saldo), v_limite, NEW.cliente_id;
        END IF;

        UPDATE clientes
        SET saldo_actual = saldo_actual + NEW.saldo
        WHERE id_cliente = NEW.cliente_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_183894_factura_limite_credito ON facturas_cliente;
CREATE TRIGGER trg_183894_factura_limite_credito
BEFORE INSERT ON facturas_cliente
FOR EACH ROW EXECUTE FUNCTION fn_183894_validar_limite_credito();

-- la suma de aplicaciones de un cobro no puede exceder el monto del cobro ni el saldo de la factura
CREATE OR REPLACE FUNCTION fn_183894_validar_aplicacion_cobro()
RETURNS TRIGGER AS $$
DECLARE
    v_saldo_factura NUMERIC(12,2);
    v_monto_cobro NUMERIC(12,2);
    v_ya_aplicado NUMERIC(12,2);
    v_cliente_id INT;
BEGIN
    SELECT saldo, cliente_id
    INTO v_saldo_factura, v_cliente_id
    FROM facturas_cliente
    WHERE factura_id = NEW.factura_id
    FOR UPDATE;

    SELECT monto
    INTO v_monto_cobro
    FROM cobros
    WHERE cobro_id = NEW.cobro_id
    FOR UPDATE;

    SELECT COALESCE(SUM(monto_aplicado), 0)
    INTO v_ya_aplicado
    FROM cobro_aplicacion
    WHERE cobro_id = NEW.cobro_id;

    IF NEW.monto_aplicado > v_saldo_factura THEN
        RAISE EXCEPTION 'Regla Cobranza A/R: Monto aplicado (%) excede el saldo pendiente (%) de la factura %.',
            NEW.monto_aplicado, v_saldo_factura, NEW.factura_id;
    END IF;

    IF (v_ya_aplicado + NEW.monto_aplicado) > v_monto_cobro THEN
        RAISE EXCEPTION 'Regla Cobranza A/R: Total aplicado (%) excede el monto del cobro % (%).',
            (v_ya_aplicado + NEW.monto_aplicado), NEW.cobro_id, v_monto_cobro;
    END IF;

    UPDATE facturas_cliente
    SET saldo = saldo - NEW.monto_aplicado,
        estatus = CASE WHEN (saldo - NEW.monto_aplicado) = 0 THEN 'C' ELSE estatus END
    WHERE factura_id = NEW.factura_id;

    UPDATE clientes
    SET saldo_actual = GREATEST(saldo_actual - NEW.monto_aplicado, 0)
    WHERE id_cliente = v_cliente_id;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_183894_cobro_aplicacion ON cobro_aplicacion;
CREATE TRIGGER trg_183894_cobro_aplicacion
BEFORE INSERT ON cobro_aplicacion
FOR EACH ROW EXECUTE FUNCTION fn_183894_validar_aplicacion_cobro();
