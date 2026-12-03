"""
Pruebas de mi parte del proyecto (issue 182134):
- Entrada de 10 piezas sube item_stock
- RN03 (no dejar editar ni borrar lineas o documentos)
- ID02 (dos sesiones intentando sacar la ultima pieza al mismo tiempo)
- ID03 (si el asiento no cuadra, se hace rollback de todo)
- Reversion automatica (regresa stock y contabilidad a como estaban)
- Verificacion de integridad (0 documentos o asientos huerfanos)

Ian Cruz - 182134
"""

import json
import os
import threading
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

# uso prefijo TST182134 para no chocar con los datos semilla del resto del equipo
UOM_GROUP_NAME = "TST182134_UNIDADES"
WH_CODE = "TST182134_WH1"
ITEM_STD = "TST182134-A1"
ITEM_RACE = "TST182134-RACE"


def get_conn(autocommit: bool = False):
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = autocommit
    return conn


@pytest.fixture(scope="module")
def env_ids():
    # metemos solo un almacen y dos articulos de prueba sin borrar nada de la BD
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('erp.inventory_doc'), to_regclass('erp.inventory_audit_log');")
            doc_tbl, audit_tbl = cur.fetchone()
            assert doc_tbl is not None and audit_tbl is not None, (
                "Falta cargar las tablas del esquema erp y posting_procedures_182134.sql"
            )

            cur.execute(
                """
                INSERT INTO erp.uom_group (name, base_uom)
                VALUES (%s, 'PZA')
                ON CONFLICT (name) DO UPDATE SET base_uom = EXCLUDED.base_uom
                RETURNING uom_group_id;
                """,
                (UOM_GROUP_NAME,),
            )
            uom_group_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO erp.uom_conversion (uom_group_id, uom_code, factor_to_base)
                VALUES (%s, 'PZA', 1), (%s, 'CAJA', 10)
                ON CONFLICT (uom_group_id, uom_code) DO NOTHING;
                """,
                (uom_group_id, uom_group_id),
            )

            cur.execute(
                """
                INSERT INTO erp.warehouse (code, name, type)
                VALUES (%s, 'Almacén Pruebas 182134', 'NORMAL')
                ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name
                RETURNING warehouse_id;
                """,
                (WH_CODE,),
            )
            wh_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO erp.item (item_code, description, is_inventory_item, costing_method, uom_group_id)
                VALUES (%s, 'Artículo Pruebas Posting 182134', TRUE, 'PROMEDIO_MOVIL', %s),
                       (%s, 'Artículo Pruebas Concurrencia ID02', TRUE, 'PROMEDIO_MOVIL', %s)
                ON CONFLICT (item_code) DO NOTHING;
                """,
                (ITEM_STD, uom_group_id, ITEM_RACE, uom_group_id),
            )
            conn.commit()
            return {"warehouse_id": wh_id, "uom_group_id": uom_group_id}
    finally:
        conn.close()


def test_01_entrada_10_piezas_actualiza_item_stock(env_ids):
    # entrada de 10 piezas debe subir on_hand en 10, cuadrar asiento y llenar bitacora
    wh_id = env_ids["warehouse_id"]
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(on_hand, 0)
                  FROM erp.item_stock
                 WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;
                """,
                (ITEM_STD, wh_id),
            )
            row = cur.fetchone()
            stock_before = row[0] if row else Decimal("0")

            lines = json.dumps([
                {
                    "item_code": ITEM_STD,
                    "warehouse_id": wh_id,
                    "uom_code": "PZA",
                    "qty": 10,
                    "unit_cost": 50.00,
                }
            ])
            cur.execute(
                "CALL erp.sp_post_inventory_movement('ENTRADA'::erp.inv_doc_type, %s::jsonb, %s, NULL, NULL);",
                (lines, "Entrada de prueba 10 piezas"),
            )
            doc_id, je_id = cur.fetchone()
            conn.commit()

            assert doc_id is not None and je_id is not None

            cur.execute(
                """
                SELECT on_hand
                  FROM erp.item_stock
                 WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;
                """,
                (ITEM_STD, wh_id),
            )
            assert cur.fetchone()[0] == stock_before + Decimal("10")

            # checar que el asiento cuadre por 500
            cur.execute(
                "SELECT SUM(debit), SUM(credit) FROM erp.journal_entry_line WHERE je_id = %s;",
                (je_id,),
            )
            debit, credit = cur.fetchone()
            assert debit == Decimal("500") and credit == Decimal("500")

            # checar que se guardo en auditoria
            cur.execute(
                "SELECT action FROM erp.inventory_audit_log WHERE doc_id = %s;",
                (doc_id,),
            )
            assert cur.fetchone()[0] == "POSTED"
    finally:
        conn.close()


def test_02_rn03_update_delete_linea_lanza_immutable_document(env_ids):
    # RN03: intentar editar o borrar una linea o cancelar sin reversion debe lanzar ImmutableDocument
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT line_id, doc_id FROM erp.inventory_doc_line WHERE item_code = %s ORDER BY line_id DESC LIMIT 1;",
                (ITEM_STD,),
            )
            line_id, doc_id = cur.fetchone()

            with pytest.raises(psycopg2.Error) as exc_upd:
                cur.execute("UPDATE erp.inventory_doc_line SET qty_base = 999 WHERE line_id = %s;", (line_id,))
            assert "ImmutableDocument" in str(exc_upd.value)
            conn.rollback()

            with pytest.raises(psycopg2.Error) as exc_del:
                cur.execute("DELETE FROM erp.inventory_doc_line WHERE line_id = %s;", (line_id,))
            assert "ImmutableDocument" in str(exc_del.value)
            conn.rollback()

            with pytest.raises(psycopg2.Error) as exc_cancel:
                cur.execute("UPDATE erp.inventory_doc SET status = 'CANCELADO' WHERE doc_id = %s;", (doc_id,))
            assert "ImmutableDocument" in str(exc_cancel.value)
            conn.rollback()
    finally:
        conn.close()


def test_03_id02_dos_sesiones_compiten_por_ultima_pieza(env_ids):
    # ID02: dejamos 1 sola pieza y lanzamos dos hilos a la vez para sacarla; solo 1 debe pasar
    wh_id = env_ids["warehouse_id"]

    conn_prep = get_conn()
    try:
        with conn_prep.cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(on_hand, 0)
                  FROM erp.item_stock
                 WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;
                """,
                (ITEM_RACE, wh_id),
            )
            row = cur.fetchone()
            cur_qty = row[0] if row else Decimal("0")

            # si ya habia stock de una corrida anterior lo dejamos en 0 primero
            if cur_qty > 0:
                lines_clear = json.dumps([
                    {"item_code": ITEM_RACE, "warehouse_id": wh_id, "qty": float(cur_qty)}
                ])
                cur.execute(
                    "CALL erp.sp_post_inventory_movement('SALIDA'::erp.inv_doc_type, %s::jsonb, 'Limpieza previa ID02', NULL, NULL);",
                    (lines_clear,),
                )

            lines_one = json.dumps([
                {"item_code": ITEM_RACE, "warehouse_id": wh_id, "qty": 1, "unit_cost": 100.00}
            ])
            cur.execute(
                "CALL erp.sp_post_inventory_movement('ENTRADA'::erp.inv_doc_type, %s::jsonb, 'Ultima pieza ID02', NULL, NULL);",
                (lines_one,),
            )
            conn_prep.commit()
    finally:
        conn_prep.close()

    barrier = threading.Barrier(2)
    outcomes = []
    guard = threading.Lock()

    def run_issue(session_label: str):
        c = get_conn()
        try:
            with c.cursor() as cur:
                lines_out = json.dumps([
                    {"item_code": ITEM_RACE, "warehouse_id": wh_id, "qty": 1}
                ])
                barrier.wait()  # esperamos a que ambos hilos arranquen juntos
                cur.execute(
                    "CALL erp.sp_post_inventory_movement('SALIDA'::erp.inv_doc_type, %s::jsonb, %s, NULL, NULL);",
                    (lines_out, f"Salida concurrente {session_label}"),
                )
                c.commit()
                with guard:
                    outcomes.append((session_label, "COMMIT", None))
        except psycopg2.Error as err:
            c.rollback()
            with guard:
                outcomes.append((session_label, "ROLLBACK", str(err)))
        finally:
            c.close()

    t1 = threading.Thread(target=run_issue, args=("S1",))
    t2 = threading.Thread(target=run_issue, args=("S2",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    commits = [o for o in outcomes if o[1] == "COMMIT"]
    rollbacks = [o for o in outcomes if o[1] == "ROLLBACK"]

    assert len(commits) == 1, f"Solo debio pasar 1 sesion: {outcomes}"
    assert len(rollbacks) == 1, f"Debio fallar la otra sesion: {outcomes}"
    assert "InsufficientStock" in rollbacks[0][2]

    conn_chk = get_conn()
    try:
        with conn_chk.cursor() as cur:
            cur.execute(
                "SELECT on_hand FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;",
                (ITEM_RACE, wh_id),
            )
            assert cur.fetchone()[0] == Decimal("0")
    finally:
        conn_chk.close()


def test_04_id03_asiento_descuadrado_hace_rollback_total(env_ids):
    # ID03: metemos un asiento descuadrado con su doc y cambio de stock; al commit todo debe revertirse
    wh_id = env_ids["warehouse_id"]
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM erp.inventory_doc;")
            docs_before = cur.fetchone()[0]
            cur.execute(
                "SELECT on_hand FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;",
                (ITEM_STD, wh_id),
            )
            stock_before = cur.fetchone()[0]

            with pytest.raises(psycopg2.Error) as exc_id03:
                cur.execute("INSERT INTO erp.journal_entry (memo) VALUES ('Asiento descuadrado ID03') RETURNING je_id;")
                bad_je = cur.fetchone()[0]
                cur.execute(
                    """
                    INSERT INTO erp.journal_entry_line (je_id, line_no, account_code, debit, credit)
                    VALUES (%s, 1, '1150', 250, 0),
                           (%s, 2, '2105', 0, 200);
                    """,
                    (bad_je, bad_je),
                )
                cur.execute(
                    """
                    INSERT INTO erp.inventory_doc (doc_type, status, je_id)
                    VALUES ('ENTRADA', 'PUBLICADO', %s) RETURNING doc_id;
                    """,
                    (bad_je,),
                )
                bad_doc = cur.fetchone()[0]
                cur.execute(
                    """
                    INSERT INTO erp.inventory_doc_line
                        (doc_id, line_no, item_code, warehouse_id, uom_code, qty_entered, qty_base, unit_cost)
                    VALUES (%s, 1, %s, %s, 'PZA', 5, 5, 50);
                    """,
                    (bad_doc, ITEM_STD, wh_id),
                )
                cur.execute(
                    """
                    UPDATE erp.item_stock SET on_hand = on_hand + 5
                     WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;
                    """,
                    (ITEM_STD, wh_id),
                )
                conn.commit()  # aqui truena el trigger diferido trg_je_balanced

            assert "JournalEntryUnbalanced" in str(exc_id03.value)
            conn.rollback()

            cur.execute("SELECT COUNT(*) FROM erp.inventory_doc;")
            assert cur.fetchone()[0] == docs_before
            cur.execute(
                "SELECT on_hand FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;",
                (ITEM_STD, wh_id),
            )
            assert cur.fetchone()[0] == stock_before
    finally:
        conn.close()


def test_05_reversion_restablece_stock_y_contabilidad(env_ids):
    # hacemos una salida de 4 piezas y luego la revertimos; stock y cuenta 1150 deben regresar igual
    wh_id = env_ids["warehouse_id"]
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT on_hand FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;",
                (ITEM_STD, wh_id),
            )
            stock_before = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(SUM(debit - credit), 0) FROM erp.journal_entry_line WHERE account_code = '1150';")
            gl_before = cur.fetchone()[0]

            lines_out = json.dumps([
                {"item_code": ITEM_STD, "warehouse_id": wh_id, "qty": 4}
            ])
            cur.execute(
                "CALL erp.sp_post_inventory_movement('SALIDA'::erp.inv_doc_type, %s::jsonb, 'Salida a revertir', NULL, NULL);",
                (lines_out,),
            )
            orig_doc_id, _ = cur.fetchone()
            conn.commit()

            cur.execute(
                "SELECT on_hand FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;",
                (ITEM_STD, wh_id),
            )
            assert cur.fetchone()[0] == stock_before - Decimal("4")

            # revertimos el documento
            cur.execute(
                "CALL erp.sp_reverse_inventory_doc(%s, %s, NULL, NULL);",
                (orig_doc_id, "Prueba de reversion 182134"),
            )
            rev_doc_id, rev_je_id = cur.fetchone()
            conn.commit()

            assert rev_doc_id is not None and rev_je_id is not None

            cur.execute("SELECT status FROM erp.inventory_doc WHERE doc_id = %s;", (orig_doc_id,))
            assert cur.fetchone()[0] == "CANCELADO"

            cur.execute(
                "SELECT doc_type, reversal_of_doc_id FROM erp.inventory_doc WHERE doc_id = %s;",
                (rev_doc_id,),
            )
            assert cur.fetchone() == ("REVERSION", orig_doc_id)

            # comprobar que todo volvio al estado anterior
            cur.execute(
                "SELECT on_hand FROM erp.item_stock WHERE item_code = %s AND warehouse_id = %s AND bin_id IS NULL;",
                (ITEM_STD, wh_id),
            )
            assert cur.fetchone()[0] == stock_before

            cur.execute("SELECT COALESCE(SUM(debit - credit), 0) FROM erp.journal_entry_line WHERE account_code = '1150';")
            assert cur.fetchone()[0] == gl_before

            # si intentamos revertir otra vez debe rechazarlo
            with pytest.raises(psycopg2.Error) as exc_dup:
                cur.execute("CALL erp.sp_reverse_inventory_doc(%s, 'Segundo intento', NULL, NULL);", (orig_doc_id,))
            assert "AlreadyCancelled" in str(exc_dup.value)
            conn.rollback()
    finally:
        conn.close()


def test_06_verificacion_integridad_cero_huerfanos(env_ids):
    # no debe haber documentos sin asiento ni asientos sin documento
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.doc_id FROM erp.inventory_doc d
                LEFT JOIN erp.journal_entry je ON je.je_id = d.je_id
                WHERE je.je_id IS NULL
                UNION ALL
                SELECT je.je_id FROM erp.journal_entry je
                LEFT JOIN erp.inventory_doc d ON d.je_id = je.je_id
                WHERE d.doc_id IS NULL;
                """
            )
            assert cur.fetchall() == []
    finally:
        conn.close()
