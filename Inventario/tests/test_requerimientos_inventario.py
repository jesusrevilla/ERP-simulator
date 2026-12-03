"""Pruebas de extremo a extremo del módulo de Inventario integrado.

Verifican los requerimientos de inventario_requerimientos.md sobre el esquema
completo (00_run_all.sql), usando el camino oficial para mover inventario:
erp.sp_post_inventory_movement (182134). Cada prueba corre en una transacción
que se descarta, así que no dejan datos.

    PU01 PU02 PU03 · PF01 PF02 · RN01 RN02 RN03 · ID01 ID02 ID03
"""

import json
from decimal import Decimal

import psycopg2
import pytest


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------
def one(conn, sql, params=()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row and len(row) == 1 else row


def run(conn, sql, params=()):
    with conn.cursor() as cur:
        cur.execute(sql, params)


def wh(conn, code="ALM-01"):
    return one(conn, "SELECT warehouse_id FROM warehouse WHERE code = %s", (code,))


def new_item(conn, code, *, costing="PROMEDIO_MOVIL", std=0, batch=False, serial=False, group="UNIDADES"):
    run(conn, """INSERT INTO item (item_code, description, costing_method, standard_cost,
                                   batch_managed, serial_managed, uom_group_id)
                 SELECT %s, %s, %s, %s, %s, %s, uom_group_id FROM uom_group WHERE name = %s""",
        (code, f"Prueba {code}", costing, std, batch, serial, group))


def post(conn, doc_type, lines, memo="prueba"):
    """Llama al procedimiento oficial y regresa doc_id."""
    with conn.cursor() as cur:
        cur.execute("CALL sp_post_inventory_movement(%s, %s::jsonb, %s, NULL, NULL)",
                    (doc_type, json.dumps(lines), memo))
        return cur.fetchone()[0]


def stock(conn, item, warehouse_id):
    return one(conn, """SELECT COALESCE(SUM(on_hand), 0) FROM item_stock
                        WHERE item_code = %s AND warehouse_id = %s""", (item, warehouse_id))


def expect_error(conn, fn, text):
    """Ejecuta fn dentro de un SAVEPOINT y regresa la excepción (debe contener text)."""
    run(conn, "SAVEPOINT sp_err")
    with pytest.raises(psycopg2.Error) as exc:
        fn()
    run(conn, "ROLLBACK TO SAVEPOINT sp_err")
    assert text in str(exc.value), str(exc.value)
    return exc.value


# ---------------------------------------------------------------------------
# RN01 / PU01 / PF01 - disponibilidad ATP
# ---------------------------------------------------------------------------
def test_pu01_calcular_atp_stock_10_compras_5_ventas_3_es_12(tx):
    w = wh(tx)
    new_item(tx, "T-ATP")
    post(tx, "ENTRADA", [{"item_code": "T-ATP", "warehouse_id": w, "qty": 10, "unit_cost": 4}])
    po = one(tx, "INSERT INTO purchase_order (supplier_code) VALUES ('PROV-01') RETURNING po_id")
    run(tx, "INSERT INTO purchase_order_line (po_id, line_no, item_code, warehouse_id, qty) VALUES (%s,1,'T-ATP',%s,5)", (po, w))
    so = one(tx, "INSERT INTO sales_order (customer_code) VALUES ('CLI-001') RETURNING so_id")
    run(tx, "INSERT INTO sales_order_line (so_id, line_no, item_code, warehouse_id, qty) VALUES (%s,1,'T-ATP',%s,3)", (so, w))

    assert one(tx, "SELECT calcular_atp('T-ATP')") == Decimal("12")
    assert one(tx, "SELECT atp FROM v_atp WHERE item_code = 'T-ATP'") == Decimal("12")


def test_rn01_orden_cerrada_ya_no_cuenta(tx):
    w = wh(tx)
    new_item(tx, "T-ATP2")
    po = one(tx, "INSERT INTO purchase_order (supplier_code) VALUES ('PROV-01') RETURNING po_id")
    run(tx, "INSERT INTO purchase_order_line (po_id, line_no, item_code, warehouse_id, qty) VALUES (%s,1,'T-ATP2',%s,8)", (po, w))
    assert one(tx, "SELECT calcular_atp('T-ATP2')") == Decimal("8")
    run(tx, "UPDATE purchase_order SET status = 'CANCELADA' WHERE po_id = %s", (po,))
    assert one(tx, "SELECT calcular_atp('T-ATP2')") == Decimal("0")


def test_pf01_pedido_sin_stock_con_compra_abierta_se_guarda_como_backorder(tx):
    w = wh(tx)
    new_item(tx, "T-BO")
    po = one(tx, "INSERT INTO purchase_order (supplier_code) VALUES ('PROV-01') RETURNING po_id")
    run(tx, "INSERT INTO purchase_order_line (po_id, line_no, item_code, warehouse_id, qty) VALUES (%s,1,'T-BO',%s,10)", (po, w))
    so = one(tx, "INSERT INTO sales_order (customer_code) VALUES ('CLI-001') RETURNING so_id")
    tx.notices.clear()
    run(tx, "INSERT INTO sales_order_line (so_id, line_no, item_code, warehouse_id, qty) VALUES (%s,1,'T-BO',%s,5)", (so, w))

    assert one(tx, "SELECT is_backorder FROM sales_order_line WHERE so_id = %s", (so,)) is True
    assert any("Backorder" in n for n in tx.notices)
    # más de lo que se puede prometer: se rechaza
    expect_error(tx, lambda: run(tx, """INSERT INTO sales_order_line (so_id, line_no, item_code, warehouse_id, qty)
                                        VALUES (%s,2,'T-BO',%s,6)""", (so, w)), "InsufficientATP")


def test_socio_con_rol_equivocado(tx):
    expect_error(tx, lambda: run(tx, "INSERT INTO purchase_order (supplier_code) VALUES ('CLI-001')"),
                 "InvalidPartnerRole")


# ---------------------------------------------------------------------------
# RN02 / PU02 / PF02 - trazabilidad
# ---------------------------------------------------------------------------
def test_pu02_salida_con_lote_inexistente_invalid_batch_number(tx):
    w = wh(tx)
    err = expect_error(tx, lambda: post(tx, "SALIDA", [
        {"item_code": "ART-LOTE-01", "warehouse_id": w, "qty": 1, "batch_id": 999999, "uom_code": "KG"}]),
        "InvalidBatchNumber")
    assert err.pgcode == "P0001"          # el backend lo traduce a HTTP 400 Bad Request


def test_rn02_entrada_de_articulo_por_lotes_exige_lote_y_caducidad(tx):
    w = wh(tx)
    expect_error(tx, lambda: post(tx, "ENTRADA", [
        {"item_code": "ART-LOTE-01", "warehouse_id": w, "qty": 5, "unit_cost": 100, "uom_code": "KG"}]),
        "InvalidBatchNumber")
    expect_error(tx, lambda: run(tx, """INSERT INTO batch (item_code, batch_number, expiry_date)
                                        VALUES ('ART-LOTE-01', 'SIN-CAD', NULL)"""), "expiry_date")
    lote = one(tx, "SELECT batch_id FROM batch WHERE batch_number = 'LOT-2026-01'")
    post(tx, "ENTRADA", [{"item_code": "ART-LOTE-01", "warehouse_id": w, "qty": 5, "unit_cost": 100,
                          "uom_code": "KG", "batch_id": lote}])
    assert one(tx, "SELECT qty FROM batch_stock WHERE batch_id = %s AND warehouse_id = %s", (lote, w)) == Decimal("5")


def _serials(conn, item, w, names):
    ids = []
    for n in names:
        ids.append(one(conn, """INSERT INTO serial_number (item_code, serial, status, warehouse_id)
                                VALUES (%s, %s, 'EN_STOCK', %s) RETURNING serial_id""", (item, n, w)))
    return ids


def test_pf02_entrada_seriada_sin_series_asignacion_de_serie_requerida(tx):
    w = wh(tx)
    new_item(tx, "T-SER", serial=True)
    ids = _serials(tx, "T-SER", w, ["S-1"])
    expect_error(tx, lambda: post(tx, "ENTRADA", [
        {"item_code": "T-SER", "warehouse_id": w, "qty": 2, "unit_cost": 900, "serial_ids": ids}]),
        "Asignación de serie requerida")


def test_series_entrada_salida_y_transferencia(tx):
    w1, w2 = wh(tx, "ALM-01"), wh(tx, "ALM-02")
    new_item(tx, "T-SER2", serial=True)
    a, b = _serials(tx, "T-SER2", w1, ["S-A", "S-B"])
    post(tx, "ENTRADA", [{"item_code": "T-SER2", "warehouse_id": w1, "qty": 2, "unit_cost": 900, "serial_ids": [a, b]}])
    post(tx, "TRANSFERENCIA", [{"item_code": "T-SER2", "warehouse_id": w1, "target_warehouse_id": w2,
                                "qty": 1, "serial_ids": [a]}])
    assert one(tx, "SELECT status::text, warehouse_id FROM serial_number WHERE serial_id = %s", (a,)) == ("EN_STOCK", w2)
    post(tx, "SALIDA", [{"item_code": "T-SER2", "warehouse_id": w1, "qty": 1, "serial_ids": [b]}])
    assert one(tx, "SELECT status::text FROM serial_number WHERE serial_id = %s", (b,)) == "VENDIDO"
    expect_error(tx, lambda: post(tx, "SALIDA", [
        {"item_code": "T-SER2", "warehouse_id": w2, "qty": 1, "serial_ids": [b]}]), "SerialNotAvailable")


# ---------------------------------------------------------------------------
# PU03 - unidades de medida
# ---------------------------------------------------------------------------
def test_pu03_conversion_sin_perdida_de_decimales(tx):
    new_item(tx, "T-UOM")
    assert one(tx, "SELECT fn_convert_uom('T-UOM', 2.5, 'CAJA', 'PZA')") == Decimal("25.000000")
    assert one(tx, "SELECT fn_convert_uom('T-UOM', 7, 'PZA', 'CAJA')") == Decimal("0.700000")
    expect_error(tx, lambda: one(tx, "SELECT fn_convert_uom('T-UOM', 1, 'TON', 'PZA')"), "InvalidUoM")


def test_pu03_entrada_en_cajas_se_guarda_en_piezas(tx):
    w = wh(tx)
    new_item(tx, "T-CAJA")
    doc = post(tx, "ENTRADA", [{"item_code": "T-CAJA", "warehouse_id": w, "qty": 2, "uom_code": "CAJA", "unit_cost": 3}])
    assert one(tx, "SELECT qty_entered, qty_base FROM inventory_doc_line WHERE doc_id = %s", (doc,)) == (Decimal("2"), Decimal("20"))
    assert stock(tx, "T-CAJA", w) == Decimal("20")
    expect_error(tx, lambda: post(tx, "ENTRADA", [
        {"item_code": "T-CAJA", "warehouse_id": w, "qty": 1, "uom_code": "TON", "unit_cost": 3}]), "InvalidUoM")


def test_maestro_bloquea_cambios_con_movimientos_y_borrado(tx):
    w = wh(tx)
    new_item(tx, "T-LOCK")
    post(tx, "ENTRADA", [{"item_code": "T-LOCK", "warehouse_id": w, "qty": 1, "unit_cost": 1}])
    expect_error(tx, lambda: run(tx, "UPDATE item SET serial_managed = TRUE WHERE item_code = 'T-LOCK'"),
                 "ItemLockedByMovements")
    expect_error(tx, lambda: run(tx, "DELETE FROM item WHERE item_code = 'T-LOCK'"), "ItemNotDeletable")


# ---------------------------------------------------------------------------
# Valuación (181884) a través del procedimiento oficial (182134)
# ---------------------------------------------------------------------------
def test_salida_promedio_movil_usa_costo_unitario_correcto(tx):
    w = wh(tx)
    new_item(tx, "T-PROM")
    post(tx, "ENTRADA", [{"item_code": "T-PROM", "warehouse_id": w, "qty": 10, "unit_cost": 5}])
    post(tx, "ENTRADA", [{"item_code": "T-PROM", "warehouse_id": w, "qty": 10, "unit_cost": 7}])
    assert one(tx, "SELECT avg_cost FROM item WHERE item_code = 'T-PROM'") == Decimal("6")
    doc = post(tx, "SALIDA", [{"item_code": "T-PROM", "warehouse_id": w, "qty": 15}])
    assert one(tx, "SELECT unit_cost FROM inventory_doc_line WHERE doc_id = %s", (doc,)) == Decimal("6")
    assert one(tx, """SELECT debit FROM journal_entry_line jl JOIN inventory_doc d USING (je_id)
                      WHERE d.doc_id = %s AND jl.debit > 0""", (doc,)) == Decimal("90")


def test_salida_fifo_consume_capas_mas_antiguas(tx):
    w = wh(tx)
    new_item(tx, "T-FIFO", costing="FIFO")
    post(tx, "ENTRADA", [{"item_code": "T-FIFO", "warehouse_id": w, "qty": 10, "unit_cost": 5}])
    post(tx, "ENTRADA", [{"item_code": "T-FIFO", "warehouse_id": w, "qty": 10, "unit_cost": 7}])
    doc = post(tx, "SALIDA", [{"item_code": "T-FIFO", "warehouse_id": w, "qty": 15}])
    total = one(tx, """SELECT debit FROM journal_entry_line jl JOIN inventory_doc d USING (je_id)
                       WHERE d.doc_id = %s AND jl.debit > 0""", (doc,))
    assert abs(total - Decimal("85")) < Decimal("0.001")          # 10 x 5 + 5 x 7
    assert one(tx, "SELECT SUM(qty_remaining) FROM cost_layer WHERE item_code = 'T-FIFO'") == Decimal("5")


def test_salida_estandar(tx):
    w = wh(tx)
    new_item(tx, "T-STD", costing="ESTANDAR", std=12.5)
    post(tx, "ENTRADA", [{"item_code": "T-STD", "warehouse_id": w, "qty": 4}])
    doc = post(tx, "SALIDA", [{"item_code": "T-STD", "warehouse_id": w, "qty": 2}])
    assert one(tx, "SELECT unit_cost FROM inventory_doc_line WHERE doc_id = %s", (doc,)) == Decimal("12.5")


# ---------------------------------------------------------------------------
# RN03 / ID01 / ID02 / ID03
# ---------------------------------------------------------------------------
def test_rn03_documentos_inmutables_y_reversion(tx):
    w = wh(tx)
    new_item(tx, "T-RN03")
    doc = post(tx, "ENTRADA", [{"item_code": "T-RN03", "warehouse_id": w, "qty": 8, "unit_cost": 2}])
    expect_error(tx, lambda: run(tx, "UPDATE inventory_doc_line SET qty_base = 1 WHERE doc_id = %s", (doc,)),
                 "ImmutableDocument")
    expect_error(tx, lambda: run(tx, "DELETE FROM inventory_doc WHERE doc_id = %s", (doc,)), "ImmutableDocument")
    run(tx, "CALL sp_reverse_inventory_doc(%s, NULL, NULL, NULL)", (doc,))
    assert one(tx, "SELECT status::text FROM inventory_doc WHERE doc_id = %s", (doc,)) == "CANCELADO"
    assert stock(tx, "T-RN03", w) == Decimal("0")


def test_id01_movimiento_con_articulo_inexistente(tx):
    w = wh(tx)
    expect_error(tx, lambda: post(tx, "ENTRADA", [{"item_code": "NO-EXISTE", "warehouse_id": w, "qty": 1,
                                                   "unit_cost": 1}]), "ItemNotFound")
    # toda tabla transaccional con item_code tiene llave foránea hacia item
    tables = one(tx, """
        SELECT array_agg(DISTINCT c.relname::text ORDER BY c.relname::text)
        FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'erp' AND c.relkind = 'r' AND a.attname = 'item_code' AND c.relname <> 'item'""")
    missing = [t for t in tables if not one(tx, """
        SELECT EXISTS (SELECT 1 FROM pg_constraint
                       WHERE conrelid = %s::regclass AND contype = 'f' AND confrelid = 'erp.item'::regclass)""",
        (f"erp.{t}",))]
    assert "inventory_doc_line" in tables and missing == []


def test_id02_no_se_puede_sacar_mas_de_lo_que_hay(tx):
    w = wh(tx)
    new_item(tx, "T-ID02")
    post(tx, "ENTRADA", [{"item_code": "T-ID02", "warehouse_id": w, "qty": 1, "unit_cost": 1}])
    post(tx, "SALIDA", [{"item_code": "T-ID02", "warehouse_id": w, "qty": 1}])
    expect_error(tx, lambda: post(tx, "SALIDA", [{"item_code": "T-ID02", "warehouse_id": w, "qty": 1}]),
                 "InsufficientStock")
    assert stock(tx, "T-ID02", w) == Decimal("0")


def test_id03_cada_movimiento_tiene_asiento_cuadrado(tx):
    w = wh(tx)
    new_item(tx, "T-ID03")
    doc = post(tx, "ENTRADA", [{"item_code": "T-ID03", "warehouse_id": w, "qty": 3, "unit_cost": 10}])
    d, c = one(tx, """SELECT SUM(debit), SUM(credit) FROM journal_entry_line jl
                      JOIN inventory_doc x USING (je_id) WHERE x.doc_id = %s""", (doc,))
    assert d == c == Decimal("30")
    assert one(tx, """SELECT COUNT(*) FROM inventory_doc x
                      WHERE NOT EXISTS (SELECT 1 FROM journal_entry_line jl WHERE jl.je_id = x.je_id)""") == 0
