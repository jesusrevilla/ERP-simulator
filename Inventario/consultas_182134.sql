-- Consultas del componente 182134 (kardex, reversiones, conciliacion, auditoria e integridad)
-- Ian Cruz - 182134

SET search_path = erp, public;

-- 1. Kardex de un articulo con saldo acumulado (unidades base y valor)
-- (quitar el comentario del WHERE para filtrar por un articulo en especifico)
SELECT
    d.doc_date                                                       AS fecha,
    d.doc_id                                                         AS doc_id,
    d.doc_type                                                       AS tipo_documento,
    d.status                                                         AS estado,
    w.code                                                           AS almacen,
    COALESCE(bl.code, '-')                                           AS ubicacion,
    l.item_code                                                      AS articulo,
    i.description                                                    AS descripcion,
    COALESCE(b.batch_number, '-')                                    AS lote,
    l.uom_code                                                       AS uom_capturada,
    l.qty_entered                                                    AS qty_capturada,
    CASE WHEN l.qty_base > 0 THEN l.qty_base ELSE 0 END              AS entrada_base,
    CASE WHEN l.qty_base < 0 THEN abs(l.qty_base) ELSE 0 END         AS salida_base,
    l.unit_cost                                                      AS costo_unitario,
    SUM(l.qty_base) OVER (
        PARTITION BY l.item_code, l.warehouse_id
        ORDER BY d.doc_date, d.doc_id, l.line_no
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )                                                                AS saldo_acumulado_base,
    SUM(l.qty_base * l.unit_cost) OVER (
        PARTITION BY l.item_code, l.warehouse_id
        ORDER BY d.doc_date, d.doc_id, l.line_no
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )                                                                AS saldo_valorizado,
    d.created_by                                                     AS usuario
FROM erp.inventory_doc_line l
JOIN erp.inventory_doc      d  ON d.doc_id       = l.doc_id
JOIN erp.item               i  ON i.item_code    = l.item_code
JOIN erp.warehouse          w  ON w.warehouse_id = l.warehouse_id
LEFT JOIN erp.bin_location  bl ON bl.bin_id      = l.bin_id
LEFT JOIN erp.batch         b  ON b.batch_id     = l.batch_id
-- WHERE l.item_code = 'A1'
ORDER BY l.item_code, l.warehouse_id, d.doc_date, d.doc_id, l.line_no;


-- 2. Documentos cancelados junto con su documento de reversion
SELECT
    orig.doc_id        AS doc_original_id,
    orig.doc_type      AS tipo_original,
    orig.doc_date      AS fecha_original,
    orig.je_id         AS asiento_original_id,
    rev.doc_id         AS doc_reversion_id,
    rev.doc_date       AS fecha_reversion,
    rev.je_id          AS asiento_espejo_id,
    je_rev.memo        AS motivo_reversion,
    rev.created_by     AS revertido_por,
    rev.created_at     AS timestamp_reversion
FROM erp.inventory_doc orig
LEFT JOIN erp.inventory_doc rev
       ON rev.reversal_of_doc_id = orig.doc_id
LEFT JOIN erp.journal_entry je_rev
       ON je_rev.je_id = rev.je_id
WHERE orig.status = 'CANCELADO'
ORDER BY rev.created_at DESC NULLS LAST;


-- 3. Conciliacion: valor de item_stock vs saldo de la cuenta de inventario (1150)
-- Si todo esta cuadrado, la diferencia debe dar 0
WITH valor_stock AS (
    SELECT
        COALESCE(SUM(
            CASE
                WHEN i.costing_method = 'ESTANDAR' THEN s.on_hand * i.standard_cost
                ELSE s.on_hand * i.avg_cost
            END
        ), 0)::NUMERIC(19,4) AS valor_item_stock
    FROM erp.item_stock s
    JOIN erp.item i ON i.item_code = s.item_code
),
saldo_gl AS (
    SELECT
        COALESCE(SUM(debit - credit), 0)::NUMERIC(19,4) AS saldo_cuenta_inventario
    FROM erp.journal_entry_line
    WHERE account_code = '1150'
)
SELECT
    vs.valor_item_stock,
    gl.saldo_cuenta_inventario,
    (vs.valor_item_stock - gl.saldo_cuenta_inventario) AS diferencia,
    CASE
        WHEN abs(vs.valor_item_stock - gl.saldo_cuenta_inventario) < 0.01
        THEN 'CONCILIADO'
        ELSE 'DESCUADRADO'
    END AS estado_conciliacion
FROM valor_stock vs
CROSS JOIN saldo_gl gl;


-- 4. Movimientos por usuario y dia (para que el agente de auditoria detecte anomalias)
SELECT
    DATE(a.logged_at)                                                   AS dia,
    a.db_user                                                           AS usuario,
    COUNT(*)                                                            AS total_eventos,
    COUNT(*) FILTER (WHERE a.action = 'POSTED')                         AS publicados,
    COUNT(*) FILTER (WHERE a.action = 'CANCELLED')                      AS cancelados,
    COUNT(*) FILTER (WHERE a.action = 'REVERSED')                       AS reversiones,
    COUNT(*) FILTER (WHERE (a.detail->>'out_of_hours')::BOOLEAN = TRUE) AS fuera_de_horario,
    COALESCE(SUM(tot.monto_doc), 0)::NUMERIC(19,2)                      AS monto_total,
    CASE
        WHEN COUNT(*) FILTER (WHERE a.action = 'REVERSED') >= 3
          OR COUNT(*) FILTER (WHERE (a.detail->>'out_of_hours')::BOOLEAN = TRUE) >= 1
          OR COALESCE(SUM(tot.monto_doc), 0) >= 50000
        THEN 'ANOMALIA_DETECTADA'
        ELSE 'NORMAL'
    END                                                                 AS alerta_auditoria
FROM erp.inventory_audit_log a
LEFT JOIN (
    SELECT doc_id, SUM(abs(qty_base) * unit_cost) AS monto_doc
      FROM erp.inventory_doc_line
     GROUP BY doc_id
) tot ON tot.doc_id = a.doc_id
GROUP BY DATE(a.logged_at), a.db_user
ORDER BY dia DESC, reversiones DESC, monto_total DESC;


-- 5. Verificacion de integridad: documentos sin asiento o asientos sin documento
-- Esta consulta siempre deberia regresar 0 filas
SELECT
    'DOCUMENTO_SIN_ASIENTO' AS anomalia,
    d.doc_id                AS id_registro,
    d.doc_type::text        AS detalle,
    d.doc_date              AS fecha
FROM erp.inventory_doc d
LEFT JOIN erp.journal_entry je ON je.je_id = d.je_id
WHERE je.je_id IS NULL

UNION ALL

SELECT
    'ASIENTO_SIN_DOCUMENTO' AS anomalia,
    je.je_id                AS id_registro,
    COALESCE(je.memo, '')   AS detalle,
    je.je_date              AS fecha
FROM erp.journal_entry je
LEFT JOIN erp.inventory_doc d ON d.je_id = je.je_id
WHERE d.doc_id IS NULL;
