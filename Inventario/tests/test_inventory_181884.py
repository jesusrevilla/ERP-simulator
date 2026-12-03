"""
Pruebas del componente 181884:
- Cascada de listas de precios (sp_recalc_price_list) respetando is_manual
- Rechazo de ciclos A -> B -> A (y ciclos mas largos) en price_list
- Validacion de fechas de vigencia en discount_group
- FIFO: 10 @ $5 + 10 @ $7, salida de 15 -> $85
- Promedio movil: 10 @ $5 + 10 @ $7 -> avg_cost = $6, salida de 15 -> $90
- Costo estandar
- Permisos de rol erp_app (RN03)

Matricula: 181884
"""

import os
from datetime import date, timedelta
from decimal import Decimal

import psycopg2
import pytest


DB_CONFIG = dict(
    host=os.getenv("PGHOST", "localhost"),
    port=int(os.getenv("PGPORT", "5432")),
    dbname=os.getenv("PGDATABASE", os.getenv("POSTGRES_DB", "erp")),
    user=os.getenv("PGUSER", os.getenv("POSTGRES_USER", "postgres")),
    password=os.getenv("PGPASSWORD", os.getenv("POSTGRES_PASSWORD", "postgres")),
)

# uso prefijo TST181884 para no chocar con seeds ni pruebas de otros integrantes
UOM_NAME = "TST181884_UOM"
WH_CODE = "TST181884_WH"
ITEM_FIFO = "TST181884-FIFO"
ITEM_PROM = "TST181884-PROM"
ITEM_STD = "TST181884-STD"
ITEM_PRICE = "TST181884-PRC"
ITEM_LOW = "TST181884-LOW"


def get_conn(autocommit: bool = False):
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = autocommit
    return conn


def _create_dummy_receipt_line(cur, item_code: str, wh_id: int, qty: Decimal, unit_cost: Decimal) -> int:
    """Crea un documento minimo de entrada (cuadrado para ID03) y regresa su line_id para cost_layer."""
    total = qty * unit_cost
    cur.execute("INSERT INTO erp.journal_entry (memo) VALUES ('Prueba 181884') RETURNING je_id;")
    je_id = cur.fetchone()[0]
    cur.execute(
        """
        INSERT INTO erp.journal_entry_line (je_id, line_no, account_code, debit, credit)
        VALUES (%s, 1, '1150', %s, 0),
               (%s, 2, '2105', 0, %s);
        """,
        (je_id, total, je_id, total),
    )
    cur.execute(
        "INSERT INTO erp.inventory_doc (doc_type, status, je_id) VALUES ('ENTRADA', 'PUBLICADO', %s) RETURNING doc_id;",
        (je_id,),
    )
    doc_id = cur.fetchone()[0]
    cur.execute(
        """
        INSERT INTO erp.inventory_doc_line
            (doc_id, line_no, item_code, warehouse_id, uom_code, qty_entered, qty_base, unit_cost)
        VALUES (%s, 1, %s, %s, 'PZA', %s, %s, %s)
        RETURNING line_id;
        """,
        (doc_id, item_code, wh_id, qty, qty, unit_cost),
    )
    return cur.fetchone()[0]


@pytest.fixture(scope="module")
def base_env():
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('erp.price_list'), to_regprocedure('erp.fn_issue_cost(character varying,integer,numeric)');")
            pl_tbl, fn_issue = cur.fetchone()
            assert pl_tbl is not None and fn_issue is not None, (
                "Falta ejecutar Inventario/pricing_181884.sql y Inventario/costing_181884.sql"
            )

            # asegurar cuentas contables minimas
            cur.execute(
                """
                INSERT INTO erp.gl_account (account_code, name)
                VALUES ('1150', 'Inventario'), ('2105', 'GR-IR'), ('5100', 'Costo Ventas')
                ON CONFLICT (account_code) DO NOTHING;
                """
            )

            cur.execute(
                """
                INSERT INTO erp.uom_group (name, base_uom)
                VALUES (%s, 'PZA')
                ON CONFLICT (name) DO UPDATE SET base_uom = EXCLUDED.base_uom
                RETURNING uom_group_id;
                """,
                (UOM_NAME,),
            )
            uom_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO erp.warehouse (code, name, type)
                VALUES (%s, 'Almacen Pruebas 181884', 'NORMAL')
                ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name
                RETURNING warehouse_id;
                """,
                (WH_CODE,),
            )
            wh_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO erp.item (item_code, description, is_inventory_item, costing_method, standard_cost, avg_cost, uom_group_id)
                VALUES (%s, 'Test FIFO 181884',     TRUE, 'FIFO',           0,    0, %s),
                       (%s, 'Test Promedio 181884', TRUE, 'PROMEDIO_MOVIL', 0,    0, %s),
                       (%s, 'Test Estandar 181884', TRUE, 'ESTANDAR',      12.5,  0, %s),
                       (%s, 'Test Cascada 181884',  TRUE, 'ESTANDAR',      50.0,  0, %s),
                       (%s, 'Test Bajo Costo',      TRUE, 'ESTANDAR',     100.0,  0, %s)
                ON CONFLICT (item_code) DO NOTHING;
                """,
                (ITEM_FIFO, uom_id, ITEM_PROM, uom_id, ITEM_STD, uom_id, ITEM_PRICE, uom_id, ITEM_LOW, uom_id),
            )
            conn.commit()
            return {"warehouse_id": wh_id, "uom_id": uom_id}
    finally:
        conn.close()


def test_01_cascada_precios_y_respeto_is_manual(base_env):
    # cambiar la lista base debe recalcular hija y nieta con su factor, sin tocar precios manuales
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO erp.price_list (name, base_list_id, factor) VALUES ('TST181884_BASE', NULL, 1.0) ON CONFLICT (name) DO UPDATE SET factor = 1.0 RETURNING price_list_id;"
            )
            base_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO erp.price_list (name, base_list_id, factor) VALUES ('TST181884_HIJA', %s, 0.80) ON CONFLICT (name) DO UPDATE SET base_list_id = %s, factor = 0.80 RETURNING price_list_id;",
                (base_id, base_id),
            )
            hija_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO erp.price_list (name, base_list_id, factor) VALUES ('TST181884_NIETA', %s, 0.90) ON CONFLICT (name) DO UPDATE SET base_list_id = %s, factor = 0.90 RETURNING price_list_id;",
                (hija_id, hija_id),
            )
            nieta_id = cur.fetchone()[0]

            # precio base de ITEM_PRICE = 100 y de ITEM_LOW = 90
            cur.execute(
                """
                INSERT INTO erp.item_price (price_list_id, item_code, price, is_manual)
                VALUES (%s, %s, 100.00, FALSE),
                       (%s, %s,  90.00, FALSE)
                ON CONFLICT (price_list_id, item_code) DO UPDATE SET price = EXCLUDED.price, is_manual = FALSE;
                """,
                (base_id, ITEM_PRICE, base_id, ITEM_LOW),
            )

            # en la hija fijamos un precio manual para ITEM_LOW = 77 (no debe cambiar)
            cur.execute(
                """
                INSERT INTO erp.item_price (price_list_id, item_code, price, is_manual)
                VALUES (%s, %s, 77.00, TRUE)
                ON CONFLICT (price_list_id, item_code) DO UPDATE SET price = 77.00, is_manual = TRUE;
                """,
                (hija_id, ITEM_LOW),
            )

            # primera cascada
            cur.execute("CALL erp.sp_recalc_price_list(%s);", (base_id,))
            conn.commit()

            cur.execute("SELECT price FROM erp.item_price WHERE price_list_id = %s AND item_code = %s;", (hija_id, ITEM_PRICE))
            assert cur.fetchone()[0] == Decimal("80.000000")

            cur.execute("SELECT price FROM erp.item_price WHERE price_list_id = %s AND item_code = %s;", (nieta_id, ITEM_PRICE))
            assert cur.fetchone()[0] == Decimal("72.000000")  # 100 * 0.80 * 0.90

            # el precio manual debe seguir en 77
            cur.execute("SELECT price, is_manual FROM erp.item_price WHERE price_list_id = %s AND item_code = %s;", (hija_id, ITEM_LOW))
            assert cur.fetchone() == (Decimal("77.000000"), True)

            # ahora subimos la lista base a 200 y volvemos a correr cascada
            cur.execute(
                "UPDATE erp.item_price SET price = 200.00 WHERE price_list_id = %s AND item_code = %s;",
                (base_id, ITEM_PRICE),
            )
            cur.execute(
                "UPDATE erp.item_price SET price = 150.00 WHERE price_list_id = %s AND item_code = %s;",
                (base_id, ITEM_LOW),
            )
            cur.execute("CALL erp.sp_recalc_price_list(%s);", (base_id,))
            conn.commit()

            cur.execute("SELECT price FROM erp.item_price WHERE price_list_id = %s AND item_code = %s;", (hija_id, ITEM_PRICE))
            assert cur.fetchone()[0] == Decimal("160.000000")
            cur.execute("SELECT price FROM erp.item_price WHERE price_list_id = %s AND item_code = %s;", (nieta_id, ITEM_PRICE))
            assert cur.fetchone()[0] == Decimal("144.000000")

            # el manual sigue intacto en 77
            cur.execute("SELECT price FROM erp.item_price WHERE price_list_id = %s AND item_code = %s;", (hija_id, ITEM_LOW))
            assert cur.fetchone()[0] == Decimal("77.000000")
    finally:
        conn.close()


def test_02_bloqueo_ciclos_en_price_list(base_env):
    # intentar cerrar A -> B -> A o A -> B -> C -> A debe lanzar PriceListCycle
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT price_list_id FROM erp.price_list WHERE name = 'TST181884_BASE';")
            base_id = cur.fetchone()[0]
            cur.execute("SELECT price_list_id FROM erp.price_list WHERE name = 'TST181884_HIJA';")
            hija_id = cur.fetchone()[0]
            cur.execute("SELECT price_list_id FROM erp.price_list WHERE name = 'TST181884_NIETA';")
            nieta_id = cur.fetchone()[0]

            # ciclo directo A -> B -> A
            with pytest.raises(psycopg2.Error) as exc_2:
                cur.execute("UPDATE erp.price_list SET base_list_id = %s WHERE price_list_id = %s;", (hija_id, base_id))
            assert "PriceListCycle" in str(exc_2.value)
            conn.rollback()

            # ciclo de 3 nodos A -> B -> C -> A
            with pytest.raises(psycopg2.Error) as exc_3:
                cur.execute("UPDATE erp.price_list SET base_list_id = %s WHERE price_list_id = %s;", (nieta_id, base_id))
            assert "PriceListCycle" in str(exc_3.value)
            conn.rollback()
    finally:
        conn.close()


def test_03_validacion_fechas_discount_group(base_env):
    # valid_to menor a valid_from debe fallar por el CHECK
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            hoy = date.today()
            with pytest.raises(psycopg2.Error):
                cur.execute(
                    """
                    INSERT INTO erp.discount_group (name, discount_pct, valid_from, valid_to)
                    VALUES ('TST181884_FECHAS_MAL', 10, %s, %s);
                    """,
                    (hoy, hoy - timedelta(days=5)),
                )
            conn.rollback()
    finally:
        conn.close()


def test_04_fifo_entradas_10x5_y_10x7_salida_15_es_85(base_env):
    # caso del issue: 10 @ $5 y 10 @ $7 -> salida de 15 debe costar $85
    wh_id = base_env["warehouse_id"]
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            # limpiar capas y stock previos del articulo de prueba si se re-ejecuta pytest
            cur.execute("DELETE FROM erp.cost_layer WHERE item_code = %s AND warehouse_id = %s;", (ITEM_FIFO, wh_id))
            cur.execute("DELETE FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s;", (ITEM_FIFO, wh_id))
            cur.execute("UPDATE erp.item SET avg_cost = 0 WHERE item_code = %s;", (ITEM_FIFO,))

            line1 = _create_dummy_receipt_line(cur, ITEM_FIFO, wh_id, Decimal("10"), Decimal("5"))
            cur.execute(
                """
                INSERT INTO erp.item_stock (item_code, warehouse_id, bin_id, on_hand)
                VALUES (%s, %s, NULL, 10)
                ON CONFLICT (item_code, warehouse_id, COALESCE(bin_id, 0))
                DO UPDATE SET on_hand = erp.item_stock.on_hand + 10;
                """,
                (ITEM_FIFO, wh_id),
            )
            cur.execute("SELECT erp.fn_receipt_cost(%s, %s, %s, 10, 5);", (ITEM_FIFO, wh_id, line1))

            line2 = _create_dummy_receipt_line(cur, ITEM_FIFO, wh_id, Decimal("10"), Decimal("7"))
            cur.execute(
                """
                UPDATE erp.item_stock SET on_hand = on_hand + 10
                 WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;
                """,
                (ITEM_FIFO, wh_id),
            )
            cur.execute("SELECT erp.fn_receipt_cost(%s, %s, %s, 10, 7);", (ITEM_FIFO, wh_id, line2))

            # salida de 15: consume 10*@5 (=50) + 5*@7 (=35) => 85
            cur.execute("SELECT erp.fn_issue_cost(%s, %s, 15);", (ITEM_FIFO, wh_id))
            issue_cost = cur.fetchone()[0]
            conn.commit()

            assert issue_cost == Decimal("85.000000"), f"FIFO esperado 85, obtenido {issue_cost}"

            # verificar que solo quedan 5 unidades en la capa de $7
            cur.execute(
                "SELECT qty_remaining, unit_cost FROM erp.cost_layer WHERE item_code = %s AND warehouse_id = %s AND qty_remaining > 0;",
                (ITEM_FIFO, wh_id),
            )
            rem_rows = cur.fetchall()
            assert rem_rows == [(Decimal("5.000000"), Decimal("7.000000"))]
    finally:
        conn.close()


def test_05_promedio_movil_avg_6_y_salida_15_es_90(base_env):
    # caso del issue: 10 @ $5 y 10 @ $7 -> avg_cost = $6; salida de 15 -> $90
    wh_id = base_env["warehouse_id"]
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM erp.cost_layer WHERE item_code = %s AND warehouse_id = %s;", (ITEM_PROM, wh_id))
            cur.execute("DELETE FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s;", (ITEM_PROM, wh_id))
            cur.execute("UPDATE erp.item SET avg_cost = 0 WHERE item_code = %s;", (ITEM_PROM,))

            line1 = _create_dummy_receipt_line(cur, ITEM_PROM, wh_id, Decimal("10"), Decimal("5"))
            cur.execute(
                "INSERT INTO erp.item_stock (item_code, warehouse_id, bin_id, on_hand) VALUES (%s, %s, NULL, 10);",
                (ITEM_PROM, wh_id),
            )
            cur.execute("SELECT erp.fn_receipt_cost(%s, %s, %s, 10, 5);", (ITEM_PROM, wh_id, line1))
            assert cur.fetchone()[0] == Decimal("5.000000")

            line2 = _create_dummy_receipt_line(cur, ITEM_PROM, wh_id, Decimal("10"), Decimal("7"))
            cur.execute(
                "UPDATE erp.item_stock SET on_hand = on_hand + 10 WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;",
                (ITEM_PROM, wh_id),
            )
            cur.execute("SELECT erp.fn_receipt_cost(%s, %s, %s, 10, 7);", (ITEM_PROM, wh_id, line2))
            avg_after = cur.fetchone()[0]
            assert avg_after == Decimal("6.000000")

            cur.execute("SELECT avg_cost FROM erp.item WHERE item_code = %s;", (ITEM_PROM,))
            assert cur.fetchone()[0] == Decimal("6.000000")

            # salida de 15 a costo promedio $6 => $90
            cur.execute("SELECT erp.fn_issue_cost(%s, %s, 15);", (ITEM_PROM, wh_id))
            issue_cost = cur.fetchone()[0]
            conn.commit()

            assert issue_cost == Decimal("90.000000"), f"Promedio movil esperado 90, obtenido {issue_cost}"
    finally:
        conn.close()


def test_06_costo_estandar(base_env):
    # estandar = 12.50 -> salida de 10 = 125.00
    wh_id = base_env["warehouse_id"]
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT erp.fn_issue_cost(%s, %s, 10);", (ITEM_STD, wh_id))
            assert cur.fetchone()[0] == Decimal("125.000000")
    finally:
        conn.close()


def test_07_permisos_rol_erp_app_rn03(base_env):
    # comprobar que erp_app no tiene UPDATE ni DELETE en tablas inmutables y solo UPDATE(status) en inventory_doc
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'erp_app';")
            if cur.fetchone() is None:
                pytest.skip("roles_181884.sql no ejecutado en esta instancia")

            for tbl in [
                "erp.inventory_doc_line",
                "erp.inventory_doc_line_serial",
                "erp.journal_entry",
                "erp.journal_entry_line",
            ]:
                cur.execute("SELECT has_table_privilege('erp_app', %s, 'UPDATE'), has_table_privilege('erp_app', %s, 'DELETE');", (tbl, tbl))
                can_upd, can_del = cur.fetchone()
                assert not can_upd and not can_del, f"erp_app no debe poder modificar ni borrar {tbl}"

            cur.execute("SELECT has_table_privilege('erp_app', 'erp.inventory_doc', 'DELETE');")
            assert cur.fetchone()[0] is False

            cur.execute("SELECT has_column_privilege('erp_app', 'erp.inventory_doc', 'status', 'UPDATE');")
            assert cur.fetchone()[0] is True

            cur.execute("SELECT has_column_privilege('erp_app', 'erp.inventory_doc', 'doc_type', 'UPDATE');")
            assert cur.fetchone()[0] is False
    finally:
        conn.close()
