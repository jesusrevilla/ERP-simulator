-- ============================================================================
-- COMPONENTE: Automatización Contable de Partida Doble y Triggers de Auditoría
-- AUTOR: Diego Alejandro Osteguin Noyola (183657)
-- ISSUE: #248
-- ============================================================================

-- 1. FUNCIÓN AUXILIAR: Obtener cuenta_id por código contable
CREATE OR REPLACE FUNCTION fn_obtener_cuenta_id(p_codigo VARCHAR)
RETURNS INT AS $$
DECLARE
    v_cuenta_id INT;
BEGIN
    SELECT cuenta_id INTO v_cuenta_id
    FROM cuentas_contables
    WHERE codigo = p_codigo AND activa = TRUE;

    IF v_cuenta_id IS NULL THEN
        RAISE EXCEPTION 'Error contable: La cuenta % no existe o está inactiva.', p_codigo;
    END IF;

    RETURN v_cuenta_id;
END;
$$ LANGUAGE plpgsql;

-- 2. FUNCIÓN TRIGGER: Auditoría automática en bitácora (JSONB)
CREATE OR REPLACE FUNCTION fn_registrar_bitacora()
RETURNS TRIGGER AS $$
DECLARE
    v_row JSONB;
    v_registro_id VARCHAR(50);
    v_usuario VARCHAR(50);
    v_operacion CHAR(1);
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_operacion := 'I';
        v_row := to_jsonb(NEW);
    ELSIF TG_OP = 'UPDATE' THEN
        v_operacion := 'U';
        v_row := to_jsonb(NEW);
    ELSIF TG_OP = 'DELETE' THEN
        v_operacion := 'D';
        v_row := to_jsonb(OLD);
    END IF;

    -- Extraer dinámicamente el ID según la llave primaria de cada tabla
    v_registro_id := COALESCE(
        v_row->>'factura_id',
        v_row->>'pago_id',
        v_row->>'cobro_id',
        v_row->>'oc_id',
        v_row->>'recepcion_id',
        v_row->>'nota_id',
        v_row->>'id_cliente',
        v_row->>'id_proveedor',
        v_row->>'asiento_id',
        'N/A'
    );

    -- Extraer usuario aplicador o usuario de sesión PostgreSQL
    v_usuario := COALESCE(
        NULLIF(v_row->>'modificado_por', ''),
        NULLIF(v_row->>'creado_por', ''),
        current_user::VARCHAR
    );

    INSERT INTO bitacora (
        tabla, operacion, registro_id, usuario, fecha, datos_anteriores, datos_nuevos
    ) VALUES (
        TG_TABLE_NAME,
        v_operacion,
        v_registro_id,
        v_usuario,
        CURRENT_TIMESTAMP,
        CASE WHEN TG_OP IN ('UPDATE', 'DELETE') THEN to_jsonb(OLD) ELSE NULL END,
        CASE WHEN TG_OP IN ('INSERT', 'UPDATE') THEN to_jsonb(NEW) ELSE NULL END
    );

    RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;

-- 3. FUNCIÓN TRIGGER: Bloquear borrado físico de documentos contabilizados
CREATE OR REPLACE FUNCTION fn_bloquear_borrado_contable()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Integridad contable: No se permite eliminar registros de %. Debe cancelarse cambiando estatus = ''X''.', TG_TABLE_NAME;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- 4. FUNCIÓN TRIGGER: Asiento y cancelación para Facturas de Proveedor (A/P)
-- Regla: Cargo Inventario (1300) + Cargo IVA acreditable (1400) / Abono Proveedores (2100)
CREATE OR REPLACE FUNCTION fn_trg_asiento_factura_proveedor()
RETURNS TRIGGER AS $$
DECLARE
    v_asiento_id INT;
    v_cta_inventario INT := fn_obtener_cuenta_id('1300');
    v_cta_iva_acred  INT := fn_obtener_cuenta_id('1400');
    v_cta_proveedores INT := fn_obtener_cuenta_id('2100');
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO asientos_contables (
            tipo_doc, folio, fecha, descripcion, estatus, creado_por
        ) VALUES (
            'FACT_PROV',
            NEW.folio,
            NEW.fecha,
            'Registro automático factura de proveedor ' || NEW.folio,
            'C',
            COALESCE(NEW.creado_por, current_user)
        ) RETURNING asiento_id INTO v_asiento_id;

        -- Cargo a Inventario por subtotal
        IF NEW.subtotal > 0 THEN
            INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
            VALUES (v_asiento_id, v_cta_inventario, NEW.subtotal, 0);
        END IF;

        -- Cargo a IVA acreditable si aplica (evita violar CHECK cargo > 0 OR abono > 0)
        IF NEW.iva > 0 THEN
            INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
            VALUES (v_asiento_id, v_cta_iva_acred, NEW.iva, 0);
        END IF;

        -- Abono a Proveedores por total
        IF NEW.total > 0 THEN
            INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
            VALUES (v_asiento_id, v_cta_proveedores, 0, NEW.total);
        END IF;

    ELSIF TG_OP = 'UPDATE' AND OLD.estatus <> 'X' AND NEW.estatus = 'X' THEN
        -- Generar asiento inverso de cancelación
        INSERT INTO asientos_contables (
            tipo_doc, folio, fecha, descripcion, estatus, creado_por
        ) VALUES (
            'CANC_FACT_PROV',
            NEW.folio,
            CURRENT_DATE,
            'Asiento inverso por cancelación de factura proveedor ' || NEW.folio,
            'C',
            COALESCE(NEW.modificado_por, NEW.creado_por, current_user)
        ) RETURNING asiento_id INTO v_asiento_id;

        INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
        SELECT v_asiento_id, d.cuenta_id, d.abono, d.cargo
        FROM detalle_asiento d
        JOIN asientos_contables a ON a.asiento_id = d.asiento_id
        WHERE a.tipo_doc = 'FACT_PROV' AND a.folio = NEW.folio;

        UPDATE asientos_contables
        SET estatus = 'X',
            modificado_por = COALESCE(NEW.modificado_por, current_user)
        WHERE tipo_doc = 'FACT_PROV' AND folio = NEW.folio;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 5. FUNCIÓN TRIGGER: Asiento para Pagos a Proveedores (A/P)
-- Regla: Cargo Proveedores (2100) / Abono Bancos (1200)
CREATE OR REPLACE FUNCTION fn_trg_asiento_pago_proveedor()
RETURNS TRIGGER AS $$
DECLARE
    v_asiento_id INT;
    v_cta_proveedores INT := fn_obtener_cuenta_id('2100');
    v_cta_bancos      INT := fn_obtener_cuenta_id('1200');
BEGIN
    INSERT INTO asientos_contables (
        tipo_doc, folio, fecha, descripcion, estatus, creado_por
    ) VALUES (
        'PAGO_PROV',
        NEW.folio,
        NEW.fecha,
        'Registro automático pago a proveedor ' || NEW.folio,
        'C',
        COALESCE(NEW.creado_por, current_user)
    ) RETURNING asiento_id INTO v_asiento_id;

    INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
    VALUES
        (v_asiento_id, v_cta_proveedores, NEW.monto, 0),
        (v_asiento_id, v_cta_bancos, 0, NEW.monto);

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 6. FUNCIÓN TRIGGER: Asiento y cancelación para Facturas de Cliente (A/R)
-- Regla: Cargo Clientes (1100) / Abono Ventas (4100) + Abono IVA trasladado (2200)
CREATE OR REPLACE FUNCTION fn_trg_asiento_factura_cliente()
RETURNS TRIGGER AS $$
DECLARE
    v_asiento_id INT;
    v_cta_clientes  INT := fn_obtener_cuenta_id('1100');
    v_cta_ventas    INT := fn_obtener_cuenta_id('4100');
    v_cta_iva_trasl INT := fn_obtener_cuenta_id('2200');
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO asientos_contables (
            tipo_doc, folio, fecha, descripcion, estatus, creado_por
        ) VALUES (
            'FACT_CLI',
            NEW.folio,
            NEW.fecha,
            'Registro automático factura de cliente ' || NEW.folio,
            'C',
            COALESCE(NEW.creado_por, current_user)
        ) RETURNING asiento_id INTO v_asiento_id;

        IF NEW.total > 0 THEN
            INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
            VALUES (v_asiento_id, v_cta_clientes, NEW.total, 0);
        END IF;

        IF NEW.subtotal > 0 THEN
            INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
            VALUES (v_asiento_id, v_cta_ventas, 0, NEW.subtotal);
        END IF;

        IF NEW.iva > 0 THEN
            INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
            VALUES (v_asiento_id, v_cta_iva_trasl, 0, NEW.iva);
        END IF;

    ELSIF TG_OP = 'UPDATE' AND OLD.estatus <> 'X' AND NEW.estatus = 'X' THEN
        INSERT INTO asientos_contables (
            tipo_doc, folio, fecha, descripcion, estatus, creado_por
        ) VALUES (
            'CANC_FACT_CLI',
            NEW.folio,
            CURRENT_DATE,
            'Asiento inverso por cancelación de factura cliente ' || NEW.folio,
            'C',
            COALESCE(NEW.modificado_por, NEW.creado_por, current_user)
        ) RETURNING asiento_id INTO v_asiento_id;

        INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
        SELECT v_asiento_id, d.cuenta_id, d.abono, d.cargo
        FROM detalle_asiento d
        JOIN asientos_contables a ON a.asiento_id = d.asiento_id
        WHERE a.tipo_doc = 'FACT_CLI' AND a.folio = NEW.folio;

        UPDATE asientos_contables
        SET estatus = 'X',
            modificado_por = COALESCE(NEW.modificado_por, current_user)
        WHERE tipo_doc = 'FACT_CLI' AND folio = NEW.folio;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 7. FUNCIÓN TRIGGER: Asiento para Cobros de Clientes (A/R)
-- Regla: Cargo Bancos (1200) / Abono Clientes (1100)
CREATE OR REPLACE FUNCTION fn_trg_asiento_cobro()
RETURNS TRIGGER AS $$
DECLARE
    v_asiento_id INT;
    v_cta_bancos   INT := fn_obtener_cuenta_id('1200');
    v_cta_clientes INT := fn_obtener_cuenta_id('1100');
BEGIN
    INSERT INTO asientos_contables (
        tipo_doc, folio, fecha, descripcion, estatus, creado_por
    ) VALUES (
        'COBRO',
        NEW.folio,
        NEW.fecha,
        'Registro automático cobro de cliente ' || NEW.folio,
        'C',
        COALESCE(NEW.creado_por, current_user)
    ) RETURNING asiento_id INTO v_asiento_id;

    INSERT INTO detalle_asiento (asiento_id, cuenta_id, cargo, abono)
    VALUES
        (v_asiento_id, v_cta_bancos, NEW.monto, 0),
        (v_asiento_id, v_cta_clientes, 0, NEW.monto);

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ASIGNACIÓN DE TRIGGERS EN TABLAS DE A/P Y CATÁLOGOS

DROP TRIGGER IF EXISTS trg_asiento_factura_proveedor ON facturas_proveedor;
CREATE TRIGGER trg_asiento_factura_proveedor
AFTER INSERT OR UPDATE OF estatus ON facturas_proveedor
FOR EACH ROW EXECUTE FUNCTION fn_trg_asiento_factura_proveedor();

DROP TRIGGER IF EXISTS trg_no_delete_factura_proveedor ON facturas_proveedor;
CREATE TRIGGER trg_no_delete_factura_proveedor
BEFORE DELETE ON facturas_proveedor
FOR EACH ROW EXECUTE FUNCTION fn_bloquear_borrado_contable();

DROP TRIGGER IF EXISTS trg_asiento_pago_proveedor ON pagos;
CREATE TRIGGER trg_asiento_pago_proveedor
AFTER INSERT ON pagos
FOR EACH ROW EXECUTE FUNCTION fn_trg_asiento_pago_proveedor();

DROP TRIGGER IF EXISTS trg_no_delete_pagos ON pagos;
CREATE TRIGGER trg_no_delete_pagos
BEFORE DELETE ON pagos
FOR EACH ROW EXECUTE FUNCTION fn_bloquear_borrado_contable();

-- Triggers de bitácora en tablas existentes
DROP TRIGGER IF EXISTS trg_auditoria_facturas_proveedor ON facturas_proveedor;
CREATE TRIGGER trg_auditoria_facturas_proveedor
AFTER INSERT OR UPDATE OR DELETE ON facturas_proveedor
FOR EACH ROW EXECUTE FUNCTION fn_registrar_bitacora();

DROP TRIGGER IF EXISTS trg_auditoria_pagos ON pagos;
CREATE TRIGGER trg_auditoria_pagos
AFTER INSERT OR UPDATE OR DELETE ON pagos
FOR EACH ROW EXECUTE FUNCTION fn_registrar_bitacora();

DROP TRIGGER IF EXISTS trg_auditoria_ordenes_compra ON ordenes_compra;
CREATE TRIGGER trg_auditoria_ordenes_compra
AFTER INSERT OR UPDATE OR DELETE ON ordenes_compra
FOR EACH ROW EXECUTE FUNCTION fn_registrar_bitacora();

DROP TRIGGER IF EXISTS trg_auditoria_clientes ON clientes;
CREATE TRIGGER trg_auditoria_clientes
AFTER INSERT OR UPDATE OR DELETE ON clientes
FOR EACH ROW EXECUTE FUNCTION fn_registrar_bitacora();

DROP TRIGGER IF EXISTS trg_auditoria_proveedores ON proveedores;
CREATE TRIGGER trg_auditoria_proveedores
AFTER INSERT OR UPDATE OR DELETE ON proveedores
FOR EACH ROW EXECUTE FUNCTION fn_registrar_bitacora();

-- Enlace automático a tablas A/R en cuanto existan en la base de datos
DO $$
BEGIN
    IF to_regclass('public.facturas_cliente') IS NOT NULL THEN
        EXECUTE 'DROP TRIGGER IF EXISTS trg_asiento_factura_cliente ON facturas_cliente';
        EXECUTE 'CREATE TRIGGER trg_asiento_factura_cliente AFTER INSERT OR UPDATE OF estatus ON facturas_cliente FOR EACH ROW EXECUTE FUNCTION fn_trg_asiento_factura_cliente()';
        EXECUTE 'DROP TRIGGER IF EXISTS trg_no_delete_factura_cliente ON facturas_cliente';
        EXECUTE 'CREATE TRIGGER trg_no_delete_factura_cliente BEFORE DELETE ON facturas_cliente FOR EACH ROW EXECUTE FUNCTION fn_bloquear_borrado_contable()';
        EXECUTE 'DROP TRIGGER IF EXISTS trg_auditoria_facturas_cliente ON facturas_cliente';
        EXECUTE 'CREATE TRIGGER trg_auditoria_facturas_cliente AFTER INSERT OR UPDATE OR DELETE ON facturas_cliente FOR EACH ROW EXECUTE FUNCTION fn_registrar_bitacora()';
    END IF;

    IF to_regclass('public.cobros') IS NOT NULL THEN
        EXECUTE 'DROP TRIGGER IF EXISTS trg_asiento_cobro ON cobros';
        EXECUTE 'CREATE TRIGGER trg_asiento_cobro AFTER INSERT ON cobros FOR EACH ROW EXECUTE FUNCTION fn_trg_asiento_cobro()';
        EXECUTE 'DROP TRIGGER IF EXISTS trg_no_delete_cobros ON cobros';
        EXECUTE 'CREATE TRIGGER trg_no_delete_cobros BEFORE DELETE ON cobros FOR EACH ROW EXECUTE FUNCTION fn_bloquear_borrado_contable()';
        EXECUTE 'DROP TRIGGER IF EXISTS trg_auditoria_cobros ON cobros';
        EXECUTE 'CREATE TRIGGER trg_auditoria_cobros AFTER INSERT OR UPDATE OR DELETE ON cobros FOR EACH ROW EXECUTE FUNCTION fn_registrar_bitacora()';
    END IF;
END $$;
