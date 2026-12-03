"""Pruebas del componente 182843: existencias / ATP y precio final con descuento.

Corren contra la base creada con Inventario/00_run_all.sql (datos de 99_seeds.sql)
dentro de una transacción que se descarta.
"""

from decimal import Decimal

import psycopg2
import pytest


def one(conn, sql, params=()):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row and len(row) == 1 else row


def run(conn, sql, params=()):
    with conn.cursor() as cur:
        cur.execute(sql, params)


def test_atp_de_los_datos_semilla(tx):
    # ART-FIFO-01: stock 15 + OC abierta 30 - PV pendiente 0 (la línea ya se entregó) = 45
    assert one(tx, "SELECT calcular_atp('ART-FIFO-01')") == Decimal("45")
    # ART-STD-01: stock 20 + 0 - PV pendiente 4 = 16
    assert one(tx, "SELECT calcular_atp('ART-STD-01')") == Decimal("16")
    assert one(tx, "SELECT atp FROM v_atp WHERE item_code = 'ART-STD-01'") == Decimal("16")


def test_atp_por_almacen(tx):
    w2 = one(tx, "SELECT warehouse_id FROM warehouse WHERE code = 'ALM-02'")
    assert one(tx, "SELECT calcular_atp('ART-STD-01', %s)", (w2,)) == Decimal("0")


def test_stock_nunca_negativo(tx):
    with pytest.raises(psycopg2.errors.CheckViolation):
        run(tx, "UPDATE item_stock SET on_hand = -1 WHERE item_code = 'ART-STD-01'")


def test_precio_final_con_mejor_descuento_vigente(tx):
    # Lista Base 15.00; CLI-001 tiene 10 % (clientes frecuentes) y el artículo 5 % (promo ferretería);
    # la "Promo Vencida" de 25 % ya no aplica -> gana el 10 %
    assert one(tx, "SELECT fn_final_item_price('ART-FIFO-01', 'CLI-001', 'Lista Base')") == Decimal("13.5")
    # CLI-002 solo recibe la promo del artículo (5 %)
    assert one(tx, "SELECT fn_final_item_price('ART-FIFO-01', 'CLI-002', 'Lista Base')") == Decimal("14.25")
    # en una fecha en que la promo vencida sí estaba vigente
    assert one(tx, "SELECT fn_final_item_price('ART-FIFO-01', 'CLI-002', 'Lista Base', CURRENT_DATE - 50)") == Decimal("11.25")


def test_precio_final_sin_precio_en_lista(tx):
    with pytest.raises(psycopg2.Error, match="PriceNotFound"):
        one(tx, "SELECT fn_final_item_price('ART-FIFO-01', 'CLI-001', 'Lista Inexistente')")


def test_cascada_automatica_al_cambiar_precio_base(tx):
    run(tx, """UPDATE item_price SET price = 100
               WHERE item_code = 'ART-PROM-01'
                 AND price_list_id = (SELECT price_list_id FROM price_list WHERE name = 'Lista Base')""")
    with tx.cursor() as cur:
        cur.execute("""SELECT pl.name, ip.price FROM item_price ip JOIN price_list pl USING (price_list_id)
                       WHERE ip.item_code = 'ART-PROM-01'""")
        rows = dict(cur.fetchall())
    assert rows["Lista Mayoreo"] == Decimal("85")          # 100 x 0.85
    assert rows["Lista Distribuidor"] == Decimal("76.5")   # 85 x 0.90 (nieta)
    assert rows["Lista Menudeo"] == Decimal("120")         # 100 x 1.20
